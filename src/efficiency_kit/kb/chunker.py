"""Markdown-section and Python-symbol chunkers with file:line spans."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Chunk:
    path: str
    start_line: int
    end_line: int
    text: str
    kind: str
    symbol: str | None = None


def chunk_file(path: Path, text: str, *, root: Path | None = None) -> list[Chunk]:
    rel = str(path.relative_to(root)) if root else str(path)
    suffix = path.suffix.lower()
    if suffix == ".py":
        return chunk_python(rel, text)
    if suffix in {".md", ".mdx", ".rst"}:
        return chunk_markdown(rel, text)
    return chunk_plain(rel, text)


def chunk_python(path: str, source: str) -> list[Chunk]:
    lines = source.splitlines()
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return chunk_plain(path, source, kind="python-fallback")
    chunks: list[Chunk] = []
    module_doc = ast.get_docstring(tree)
    if module_doc:
        chunks.append(Chunk(path, 1, min(12, len(lines) or 1), module_doc, "python-module", path))
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            start = getattr(node, "lineno", 1)
            end = getattr(node, "end_lineno", start)
            text = "\n".join(lines[start - 1 : end])
            kind = "python-class" if isinstance(node, ast.ClassDef) else "python-function"
            chunks.append(Chunk(path, start, end, text, kind, node.name))
            if isinstance(node, ast.ClassDef):
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        c_start = getattr(child, "lineno", start)
                        c_end = getattr(child, "end_lineno", c_start)
                        c_text = "\n".join(lines[c_start - 1 : c_end])
                        chunks.append(
                            Chunk(
                                path,
                                c_start,
                                c_end,
                                c_text,
                                "python-method",
                                f"{node.name}.{child.name}",
                            )
                        )
    if not chunks:
        return chunk_plain(path, source, kind="python-file")
    return chunks


HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")


def chunk_markdown(path: str, source: str) -> list[Chunk]:
    lines = source.splitlines()
    starts: list[tuple[int, str]] = []
    for idx, line in enumerate(lines, start=1):
        match = HEADING_RE.match(line)
        if match:
            starts.append((idx, match.group(2).strip()))
    if not starts:
        return chunk_plain(path, source, kind="markdown")
    chunks: list[Chunk] = []
    if starts[0][0] > 1:
        preamble = "\n".join(lines[: starts[0][0] - 1]).strip()
        if preamble:
            chunks.append(Chunk(path, 1, starts[0][0] - 1, preamble, "markdown", "preamble"))
    for i, (start, title) in enumerate(starts):
        end = (starts[i + 1][0] - 1) if i + 1 < len(starts) else len(lines)
        text = "\n".join(lines[start - 1 : end]).strip()
        chunks.append(Chunk(path, start, end, text, "markdown", title))
    return chunks


def chunk_plain(path: str, source: str, *, kind: str = "text", size: int = 80) -> list[Chunk]:
    lines = source.splitlines() or [""]
    chunks: list[Chunk] = []
    for start in range(0, len(lines), size):
        end = min(len(lines), start + size)
        text = "\n".join(lines[start:end])
        chunks.append(Chunk(path, start + 1, end, text, kind, None))
    return chunks
