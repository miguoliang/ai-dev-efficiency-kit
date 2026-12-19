"""Unified git-diff parser with file/line tracking for added hunks."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
GIT_HEADER_RE = re.compile(r"^diff --git a/(.+) b/(.+)$")


@dataclass
class DiffLine:
    kind: str  # add | del | ctx
    old_line: int | None
    new_line: int | None
    text: str


@dataclass
class FileDiff:
    path: str
    old_path: str
    is_new: bool = False
    is_deleted: bool = False
    lines: list[DiffLine] = field(default_factory=list)

    @property
    def added_count(self) -> int:
        return sum(1 for item in self.lines if item.kind == "add")

    @property
    def removed_count(self) -> int:
        return sum(1 for item in self.lines if item.kind == "del")

    def added_text(self) -> str:
        return "\n".join(item.text for item in self.lines if item.kind == "add")


@dataclass
class ParsedDiff:
    files: list[FileDiff] = field(default_factory=list)

    @property
    def files_changed(self) -> int:
        return len(self.files)

    @property
    def lines_added(self) -> int:
        return sum(item.added_count for item in self.files)

    @property
    def lines_removed(self) -> int:
        return sum(item.removed_count for item in self.files)

    def tests_touched(self) -> bool:
        return any(_is_test_path(item.path) for item in self.files)

    def production_code_touched(self) -> bool:
        return any(not _is_test_path(item.path) and _is_code_path(item.path) for item in self.files)


def parse_unified_diff(patch: str) -> ParsedDiff:
    files: list[FileDiff] = []
    current: FileDiff | None = None
    old_line = 0
    new_line = 0

    for raw in patch.splitlines():
        git_header = GIT_HEADER_RE.match(raw)
        if git_header:
            current = FileDiff(path=git_header.group(2), old_path=git_header.group(1))
            files.append(current)
            continue
        if raw.startswith("+++ b/"):
            if current is None:
                current = FileDiff(path=raw[6:], old_path=raw[6:])
                files.append(current)
            else:
                current.path = raw[6:]
            continue
        if raw.startswith("--- a/"):
            if current is not None:
                current.old_path = raw[6:]
            continue
        if raw.startswith("new file mode"):
            if current is not None:
                current.is_new = True
            continue
        if raw.startswith("deleted file mode"):
            if current is not None:
                current.is_deleted = True
            continue
        hunk = HUNK_RE.match(raw)
        if hunk:
            old_line = int(hunk.group(1))
            new_line = int(hunk.group(3))
            continue
        if current is None:
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            current.lines.append(DiffLine("add", None, new_line, raw[1:]))
            new_line += 1
        elif raw.startswith("-") and not raw.startswith("---"):
            current.lines.append(DiffLine("del", old_line, None, raw[1:]))
            old_line += 1
        elif raw.startswith("\\"):
            continue
        elif raw.startswith(" "):
            current.lines.append(DiffLine("ctx", old_line, new_line, raw[1:]))
            old_line += 1
            new_line += 1

    return ParsedDiff(files=files)


def _is_test_path(path: str) -> bool:
    normalized = path.replace("\\", "/")
    name = normalized.rsplit("/", 1)[-1]
    return (
        "/tests/" in f"/{normalized}"
        or normalized.startswith("tests/")
        or name.startswith("test_")
        or name.endswith("_test.py")
        or name.endswith("_spec.ts")
        or name.endswith(".test.ts")
        or name.endswith(".spec.ts")
    )


def _is_code_path(path: str) -> bool:
    return path.endswith((".py", ".ts", ".tsx", ".js", ".go", ".rs", ".java"))
