"""Incremental SHA-256 indexer: skip unchanged, update changed, drop deleted."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from efficiency_kit.config import Settings, get_settings
from efficiency_kit.kb.chunker import Chunk, chunk_file
from efficiency_kit.kb.retrieve import hybrid_search
from efficiency_kit.kb.store import ChunkStore, StoredChunk
from efficiency_kit.kb.vectors import hash_vector, tokenize
from efficiency_kit.models import SearchHit
from efficiency_kit.telemetry.otel import start_span
from efficiency_kit.telemetry.recorder import bump

DEFAULT_GLOBS = ("**/*.py", "**/*.md", "**/*.mdx", "**/*.rst", "**/*.txt")
SKIP_PARTS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".efficiency_kit",
    "node_modules",
    ".mypy_cache",
    ".ruff_cache",
    ".pytest_cache",
}


@dataclass
class IndexStats:
    scanned: int = 0
    skipped: int = 0
    updated: int = 0
    deleted: int = 0
    chunks: int = 0
    indexed_paths: list[str] = field(default_factory=list)


class KnowledgeBase:
    def __init__(self, db_path: Path | None = None, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        path = db_path or self.settings.kb_db
        self.store = ChunkStore(Path(path))
        self.dim = self.settings.embedding_dim

    def close(self) -> None:
        self.store.close()

    def index_path(
        self,
        root: Path,
        *,
        globs: tuple[str, ...] = DEFAULT_GLOBS,
    ) -> IndexStats:
        root = root.resolve()
        with start_span("kb.index", {"root": str(root)}):
            current: dict[str, Path] = {}
            for pattern in globs:
                for file_path in root.glob(pattern):
                    if not file_path.is_file():
                        continue
                    if any(part in SKIP_PARTS for part in file_path.parts):
                        continue
                    rel = str(file_path.relative_to(root)).replace("\\", "/")
                    current[rel] = file_path

            stats = IndexStats(scanned=len(current))
            known = self.store.known_paths()
            for rel, file_path in sorted(current.items()):
                digest = _sha256(file_path)
                previous = self.store.file_hash(rel)
                if previous == digest:
                    stats.skipped += 1
                    continue
                text = file_path.read_text(encoding="utf-8", errors="replace")
                chunks = chunk_file(file_path, text, root=root)
                stored = [_to_stored(chunk, digest, self.dim) for chunk in chunks]
                self.store.upsert_file(rel, digest, datetime.now(UTC).isoformat())
                self.store.replace_chunks(rel, stored)
                stats.updated += 1
                stats.indexed_paths.append(rel)
            for stale in known - set(current):
                self.store.delete_file(stale)
                stats.deleted += 1
            self.store.commit()
            stats.chunks = len(self.store.all_chunks())
            return stats

    def search(self, query: str, *, limit: int = 5) -> list[SearchHit]:
        with start_span("kb.search"):
            bump("kb_queries")
            return hybrid_search(
                self.store.all_chunks(),
                query,
                dim=self.dim,
                rrf_k=self.settings.rrf_k,
                limit=limit,
            )


def _sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    hasher.update(path.read_bytes())
    return hasher.hexdigest()


def _to_stored(chunk: Chunk, file_hash: str, dim: int) -> StoredChunk:
    tokens = tokenize(chunk.text)
    vector = hash_vector(tokens, dim)
    chunk_id = hashlib.sha256(
        f"{chunk.path}:{chunk.start_line}:{chunk.end_line}:{file_hash}".encode()
    ).hexdigest()[:16]
    return StoredChunk(
        chunk_id=chunk_id,
        path=chunk.path,
        start_line=chunk.start_line,
        end_line=chunk.end_line,
        kind=chunk.kind,
        symbol=chunk.symbol,
        text=chunk.text,
        tokens=tokens,
        vector=vector,
    )
