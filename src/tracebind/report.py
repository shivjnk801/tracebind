"""Render findings and coverage as text."""

from typing import List

from .rules import RULES, Coverage, Finding

_LABELS = {"error": "ERROR", "warn": "WARN"}
_RULE_WIDTH = max(map(len, RULES))
_MAX_MESSAGE = 300


def render(findings: List[Finding], coverage: Coverage) -> str:
    subjects = [printable(f.subject) for f in findings]
    width = max(map(len, subjects), default=0)
    lines = [
        f"{_LABELS[f.severity]:<5}  {f.rule:<{_RULE_WIDTH}}  "
        f"{subject:<{width}}  {_shorten(printable(f.message))}"
        for f, subject in zip(findings, subjects)
    ]
    if lines:
        lines.append("")
    c = coverage
    lines.append(
        f"Coverage: {_count(c.requirements, 'requirement')} ({c.approved} approved)"
        f" | verified {_ratio(c.verified, c.approved)}"
        f" | implemented {_ratio(c.implemented, c.approved)}"
        f" | AI artifacts reviewed {_ratio(c.ai_reviewed, c.ai_artifacts)}"
    )
    errors = sum(f.severity == "error" for f in findings)
    lines.append(
        f"{_count(errors, 'error')}, {_count(len(findings) - errors, 'warning')}"
    )
    return "\n".join(lines)


def printable(text: str) -> str:
    """Escape control characters, so repository content cannot forge output."""
    return "".join(
        ch if ch.isprintable() else ch.encode("unicode_escape", "replace").decode()
        for ch in text
    )


def _shorten(text: str) -> str:
    return text if len(text) <= _MAX_MESSAGE else text[: _MAX_MESSAGE - 3] + "..."


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def _ratio(part: int, whole: int) -> str:
    if not whole:
        return "0/0 (n/a)"
    percent = round(100 * part / whole)
    if 0 < part < whole:
        percent = min(max(percent, 1), 99)  # never round a gap away
    return f"{part}/{whole} ({percent}%)"
