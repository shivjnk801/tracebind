"""Find files by glob pattern without ever following a symbolic link."""

import os
from fnmatch import fnmatchcase
from pathlib import Path
from typing import FrozenSet, Iterator, List, Sequence, Tuple


class PatternError(ValueError):
    """A glob pattern that could reach outside the repository."""


class _Glob:
    """A glob matched one path segment at a time.

    ``*`` stays within a segment and ``**`` spans any number of them. A state is
    the set of pattern positions reached so far, so a directory walk can stop as
    soon as nothing below a directory can match.
    """

    def __init__(self, pattern: str):
        if pattern.startswith("/") or ".." in pattern.split("/"):
            raise PatternError(f"pattern {pattern!r} must stay inside the repository")
        self.parts = [p for p in pattern.split("/") if p not in ("", ".")]
        self.start = self._close({0})

    def _close(self, positions) -> FrozenSet[int]:
        closed = set()
        for i in positions:
            closed.add(i)
            while i < len(self.parts) and self.parts[i] == "**":
                i += 1
                closed.add(i)
        return frozenset(closed)

    def step(self, state: FrozenSet[int], name: str) -> FrozenSet[int]:
        reached = set()
        for i in state:
            if i == len(self.parts):
                continue
            if self.parts[i] == "**":
                reached.add(i)
            elif fnmatchcase(name, self.parts[i]):
                reached.add(i + 1)
        return self._close(reached)

    def accepts(self, state: FrozenSet[int]) -> bool:
        return len(self.parts) in state


def find_files(
    root: Path, include: Sequence[str], exclude: Sequence[str] = ()
) -> List[str]:
    """Return sorted root-relative POSIX paths of regular files that match.

    An exclude pattern that matches a directory skips everything below it.
    """
    inc = [_Glob(p) for p in include]
    exc = [_Glob(p) for p in exclude]
    stack: List[Tuple[Path, str, list, list]] = [
        (root, "", [g.start for g in inc], [g.start for g in exc])
    ]
    found = []
    while stack:
        directory, prefix, inc_states, exc_states = stack.pop()
        for entry in _entries(directory):
            next_exc = [g.step(s, entry.name) for g, s in zip(exc, exc_states)]
            if any(g.accepts(s) for g, s in zip(exc, next_exc)):
                continue
            next_inc = [g.step(s, entry.name) for g, s in zip(inc, inc_states)]
            relative = prefix + entry.name
            if entry.is_dir(follow_symlinks=False):
                if entry.name != ".git" and any(next_inc):
                    stack.append((Path(entry.path), relative + "/", next_inc, next_exc))
            elif entry.is_file(follow_symlinks=False):
                if any(g.accepts(s) for g, s in zip(inc, next_inc)):
                    found.append(relative)
    return sorted(found)


def _entries(directory: Path) -> Iterator[os.DirEntry]:
    with os.scandir(directory) as entries:
        yield from entries
