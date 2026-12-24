"""Command-line entry point."""

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__
from .discovery import PatternError, find_files
from .parsing import ConfigError, load_artifacts, load_config, load_tags
from .report import printable, render
from .rules import check


def main(argv: Optional[List[str]] = None) -> int:
    """Return 0 when clean, 1 when an error is reported, 2 when unable to run."""
    parser = argparse.ArgumentParser(
        prog="tracebind", description="Check the trace recorded in a repository."
    )
    parser.add_argument(
        "--version", action="version", version=f"tracebind {__version__}"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    check_parser = commands.add_parser(
        "check",
        help="validate artifacts, trace tags and review records",
        epilog="Exit status: 0 no errors, 1 errors reported, 2 could not run.",
    )
    check_parser.add_argument(
        "path", nargs="?", default=".", help="repository root (default: .)"
    )
    args = parser.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    try:
        return _check(Path(args.path))
    except (ConfigError, PatternError, OSError) as exc:
        print(f"tracebind: {printable(str(exc))}", file=sys.stderr)
        return 2


def _check(root: Path) -> int:
    config = load_config(root)
    paths = find_files(root, config.artifacts, config.exclude)
    if not paths:
        print("tracebind: note: no artifact files matched", file=sys.stderr)
    artifacts = load_artifacts(root, paths)
    tags = load_tags(root, find_files(root, config.code, config.exclude))
    findings, coverage = check(artifacts, tags, config)
    print(render(findings, coverage))
    return int(any(f.severity == "error" for f in findings))
