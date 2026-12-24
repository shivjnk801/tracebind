"""Read artifacts, trace tags and configuration. All input is untrusted."""

import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml
from jsonschema import Draft202012Validator, FormatChecker

ID_PATTERN = re.compile(r"[A-Z][A-Z0-9]*-[0-9]+")
TAG_PATTERN = re.compile(
    r"@trace\s+(implements|verifies)\s+"
    r"([A-Z][A-Z0-9]*-[0-9]+(?:\s*,\s*[A-Z][A-Z0-9]*-[0-9]+)*)"
)


class ConfigError(Exception):
    """tracebind.yaml cannot be used."""


@dataclass
class Link:
    rel: str
    to: str


@dataclass
class Artifact:
    path: str
    id: Optional[str] = None
    kind: Optional[str] = None
    status: Optional[str] = None
    links: List[Link] = field(default_factory=list)
    origin: str = "human"
    reviewed: bool = False  # has both a reviewer and a valid review date
    schema_errors: List[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        return self.id or self.path


@dataclass
class Tag:
    path: str
    line: int
    rel: str
    to: str


@dataclass
class Config:
    artifacts: List[str] = field(default_factory=lambda: ["trace/**/*.md"])
    code: List[str] = field(default_factory=lambda: ["src/**", "tests/**"])
    exclude: List[str] = field(default_factory=list)
    prefixes: Dict[str, str] = field(default_factory=dict)
    rules: Dict[str, str] = field(default_factory=dict)


# --- YAML -------------------------------------------------------------------


class _StringLoader(yaml.BaseLoader):
    """Builds only str, list and dict, as spec section 2.1 requires.

    Aliases are refused because nested ones expand exponentially, and duplicate
    keys because the last would silently win.
    """

    def compose_node(self, parent, index):
        if self.check_event(yaml.events.AliasEvent):
            mark = self.peek_event().start_mark
            raise yaml.constructor.ConstructorError(
                None, None, "YAML aliases are not supported", mark
            )
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        mapping = super().construct_mapping(node, deep=deep)
        if len(mapping) != len(node.value):
            raise yaml.constructor.ConstructorError(
                None, None, "duplicate key in mapping", node.start_mark
            )
        return mapping


def _load_yaml(text: str, first_line: int = 1) -> Any:
    """Parse YAML, raising ValueError with a one-line message on failure."""
    try:
        return yaml.load(text, Loader=_StringLoader)  # noqa: S506 - strings only
    except yaml.MarkedYAMLError as exc:
        mark = exc.problem_mark
        where = f" (line {mark.line + first_line})" if mark else ""
        raise ValueError(f"invalid YAML: {exc.problem}{where}") from exc
    except yaml.YAMLError as exc:
        raise ValueError(f"invalid YAML: {str(exc).splitlines()[0]}") from exc
    except RecursionError as exc:
        raise ValueError("invalid YAML: nested too deeply") from exc


# --- Schemas ----------------------------------------------------------------

_formats = FormatChecker(formats=())


@_formats.checks("date")
def _is_date(value: Any) -> bool:
    if not isinstance(value, str):
        return True
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _validator(name: str) -> Draft202012Validator:
    here = Path(__file__).resolve()
    directory = here.parent / "schema"  # installed wheel
    if not directory.is_dir():
        directory = here.parents[2] / "schema"  # source checkout
    schema = json.loads((directory / name).read_text(encoding="utf-8"))
    return Draft202012Validator(schema, format_checker=_formats)


def _schema_errors(validator: Draft202012Validator, data: Any) -> List[str]:
    messages = []
    for error in validator.iter_errors(data):
        where = "".join(
            f"[{p}]" if isinstance(p, int) else f".{p}" for p in error.absolute_path
        ).lstrip(".")
        messages.append(f"{where}: {error.message}" if where else error.message)
    return sorted(messages)


# --- Artifacts --------------------------------------------------------------


def _front_matter(text: str) -> str:
    lines = [line.rstrip() for line in text.split("\n")]
    if lines[0] != "---":
        raise ValueError("file does not start with a '---' front matter block")
    try:
        end = lines.index("---", 1)
    except ValueError:
        raise ValueError("front matter block has no closing '---'") from None
    return "\n".join(lines[1:end])


def load_artifacts(root: Path, paths: List[str]) -> List[Artifact]:
    validator = _validator("artifact.schema.json")
    return [_load_artifact(root, path, validator) for path in paths]


def _load_artifact(
    root: Path, path: str, validator: Draft202012Validator
) -> Artifact:
    artifact = Artifact(path)
    try:
        text = (root / path).read_bytes().decode("utf-8-sig")
        data = _load_yaml(_front_matter(text), first_line=2)
    except UnicodeDecodeError:
        artifact.schema_errors = ["file is not valid UTF-8"]
        return artifact
    except ValueError as exc:
        artifact.schema_errors = [str(exc)]
        return artifact

    artifact.schema_errors = _schema_errors(validator, data)
    if not isinstance(data, dict):
        return artifact

    # Keep every usable field even when the schema check fails, so one mistake
    # neither hides other problems nor cascades into false dangling links.
    artifact.id = _id(data.get("id"))
    artifact.kind = _string(data.get("kind"))
    artifact.status = _string(data.get("status"))
    links = data.get("links")
    for link in links if isinstance(links, list) else []:
        if isinstance(link, dict):
            rel, to = _string(link.get("rel")), _id(link.get("to"))
            if rel and to:
                artifact.links.append(Link(rel, to))
    provenance = data.get("provenance")
    if isinstance(provenance, dict):
        artifact.origin = _string(provenance.get("origin")) or "human"
        reviewer = _string(provenance.get("reviewed_by"))
        reviewed_at = _string(provenance.get("reviewed_at"))
        artifact.reviewed = bool(
            reviewer and reviewer.strip() and reviewed_at and _is_date(reviewed_at)
        )
    return artifact


def _string(value: Any) -> Optional[str]:
    return value if isinstance(value, str) else None


def _id(value: Any) -> Optional[str]:
    return value if isinstance(value, str) and ID_PATTERN.fullmatch(value) else None


# --- Trace tags -------------------------------------------------------------


def load_tags(root: Path, paths: List[str]) -> List[Tag]:
    tags = []
    for path in paths:
        content = (root / path).read_bytes()
        if b"\0" in content[:8192]:
            continue  # binary, such as a stale .pyc that still holds a docstring
        for number, line in enumerate(
            content.decode("utf-8", errors="replace").split("\n"), start=1
        ):
            for match in TAG_PATTERN.finditer(line):
                for target in ID_PATTERN.findall(match.group(2)):
                    tags.append(Tag(path, number, match.group(1), target))
    return tags


# --- Configuration ----------------------------------------------------------


def load_config(root: Path) -> Config:
    path = root / "tracebind.yaml"
    if path.is_symlink():
        raise ConfigError("tracebind.yaml must not be a symbolic link")
    if not path.exists():
        return Config()
    try:
        data = _load_yaml(path.read_bytes().decode("utf-8-sig"))
    except UnicodeDecodeError:
        raise ConfigError("tracebind.yaml is not valid UTF-8") from None
    except ValueError as exc:
        raise ConfigError(f"tracebind.yaml: {exc}") from exc
    errors = _schema_errors(_validator("config.schema.json"), data)
    if errors:
        raise ConfigError("tracebind.yaml: " + "; ".join(errors))
    return Config(**{key: value for key, value in data.items() if key != "version"})
