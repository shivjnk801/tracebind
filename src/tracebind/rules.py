"""The validation rules of spec section 7 and the coverage of section 8."""

import re
from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, Iterator, List, Set, Tuple

from .parsing import Artifact, Config, Tag

# Rule id -> default severity, in report order.
RULES = {
    "schema": "error",
    "unique-id": "error",
    "id-prefix": "warn",
    "dangling-link": "error",
    "require-verification": "error",
    "require-implementation": "warn",
    "ai-review-gate": "error",
    "stale-link": "warn",
    "supersede-consistency": "warn",
}
PREFIXES = {
    "goal": "GOAL",
    "requirement": "REQ",
    "decision": "ADR",
    "design": "DES",
    "risk": "RISK",
}
AI_ORIGINS = ("ai-assisted", "ai-generated")


@dataclass
class Finding:
    severity: str
    rule: str
    subject: str
    message: str


@dataclass
class Coverage:
    requirements: int
    approved: int
    verified: int
    implemented: int
    ai_artifacts: int
    ai_reviewed: int


def check(
    artifacts: List[Artifact], tags: List[Tag], config: Config
) -> Tuple[List[Finding], Coverage]:
    verified = {t.to for t in tags if t.rel == "verifies"}
    implemented = {t.to for t in tags if t.rel == "implements"} | {
        link.to
        for a in artifacts
        if a.kind in ("decision", "design")
        for link in a.links
        if link.rel == "satisfies"
    }

    severities = {**RULES, **config.rules}
    findings = [
        Finding(severities[rule], rule, subject, message)
        for rule, subject, message in _problems(
            artifacts, tags, {**PREFIXES, **config.prefixes}, verified, implemented
        )
        if severities[rule] != "off"
    ]
    order = list(RULES)
    findings.sort(
        key=lambda f: (
            f.severity != "error",
            order.index(f.rule),
            _natural(f.subject),
            f.message,
        )
    )

    requirements = [a for a in artifacts if a.kind == "requirement"]
    approved = [a for a in requirements if a.status == "approved"]
    ai = [a for a in artifacts if a.origin in AI_ORIGINS]
    return findings, Coverage(
        requirements=len(requirements),
        approved=len(approved),
        verified=sum(a.id in verified for a in approved),
        implemented=sum(a.id in implemented for a in approved),
        ai_artifacts=len(ai),
        ai_reviewed=sum(a.reviewed for a in ai),
    )


def _problems(
    artifacts: List[Artifact],
    tags: List[Tag],
    prefixes: Dict[str, str],
    verified: Set[str],
    implemented: Set[str],
) -> Iterator[Tuple[str, str, str]]:
    """Yield (rule, subject, message) for every problem, ignoring severity."""
    by_id: Dict[str, List[Artifact]] = defaultdict(list)
    for a in artifacts:
        if a.id:
            by_id[a.id].append(a)
    superseded = {
        link.to for a in artifacts for link in a.links if link.rel == "supersedes"
    }

    for id_, group in by_id.items():
        if len(group) > 1:
            paths = ", ".join(a.path for a in group)
            yield "unique-id", id_, f"id is used by {len(group)} artifacts: {paths}"

    for a in artifacts:
        for error in a.schema_errors:
            yield "schema", a.path, error

        prefix = prefixes.get(a.kind or "")
        if a.id and prefix and a.id.rsplit("-", 1)[0] != prefix:
            yield "id-prefix", a.id, f"{a.kind} id should start with {prefix}-"

        if a.status == "approved":
            if a.kind == "requirement":
                if a.id not in verified:
                    yield (
                        "require-verification",
                        a.label,
                        "approved requirement has no test that verifies it",
                    )
                if a.id not in implemented:
                    yield (
                        "require-implementation",
                        a.label,
                        "approved requirement is not satisfied or implemented",
                    )
            if a.origin in AI_ORIGINS and not a.reviewed:
                yield (
                    "ai-review-gate",
                    a.label,
                    f"{a.origin} artifact is approved without "
                    "reviewed_by / reviewed_at",
                )

        if a.status == "superseded" and a.id not in superseded:
            yield (
                "supersede-consistency",
                a.label,
                "superseded artifact is not the target of any supersedes link",
            )

    links = [(a.label, link.rel, link.to) for a in artifacts for link in a.links]
    links += [(f"{t.path}:{t.line}", t.rel, t.to) for t in tags]
    for source, rel, to in links:
        if to not in by_id:
            yield "dangling-link", source, f"{rel} {to}, which does not exist"
        elif rel != "supersedes":  # its target is meant to be superseded
            for status in ("deprecated", "superseded"):
                if any(a.status == status for a in by_id[to]):
                    yield "stale-link", source, f"{rel} {to}, which is {status}"


def _natural(text: str) -> list:
    """Sort key that puts REQ-2 before REQ-10.

    Numbers compare by length, then digits: int() raises on very long ones.
    """
    key = []
    for i, part in enumerate(re.split(r"([0-9]+)", text)):
        if i % 2:  # odd parts are the captured numbers
            digits = part.lstrip("0")
            key.append((0, len(digits), digits))
        else:
            key.append((1, 0, part))
    return key
