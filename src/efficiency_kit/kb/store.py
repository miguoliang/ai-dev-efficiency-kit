"""SQLite persistence for file hashes and chunks."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
    path TEXT PRIMARY KEY,
    sha256 TEXT NOT NULL,
    indexed_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    path TEXT NOT NULL,
    start_line INTEGER NOT NULL,
    end_line INTEGER NOT NULL,
    kind TEXT NOT NULL,
    symbol TEXT,
    text TEXT NOT NULL,
    tokens TEXT NOT NULL,
    vector TEXT NOT NULL,
    FOREIGN KEY(path) REFERENCES files(path) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS chunks_path_idx ON chunks(path);
"""


@dataclass
class StoredChunk:
    chunk_id: str
    path: str
    start_line: int
    end_line: int
    kind: str
    symbol: str | None
    text: str
    tokens: list[str]
    vector: list[float]


class ChunkStore:
    def __init__(self, db_path: Path) -> None:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(db_path))
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def file_hash(self, path: str) -> str | None:
        row = self._conn.execute("SELECT sha256 FROM files WHERE path = ?", (path,)).fetchone()
        return None if row is None else str(row["sha256"])

    def known_paths(self) -> set[str]:
        rows = self._conn.execute("SELECT path FROM files").fetchall()
        return {str(row["path"]) for row in rows}

    def upsert_file(self, path: str, sha256: str, indexed_at: str) -> None:
        self._conn.execute(
            "INSERT INTO files(path, sha256, indexed_at) VALUES(?,?,?) "
            "ON CONFLICT(path) DO UPDATE SET sha256=excluded.sha256, "
            "indexed_at=excluded.indexed_at",
            (path, sha256, indexed_at),
        )

    def replace_chunks(self, path: str, chunks: Iterable[StoredChunk]) -> None:
        self._conn.execute("DELETE FROM chunks WHERE path = ?", (path,))
        self._conn.executemany(
            "INSERT INTO chunks(id, path, start_line, end_line, kind, symbol, "
            "text, tokens, vector) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            [
                (
                    item.chunk_id,
                    item.path,
                    item.start_line,
                    item.end_line,
                    item.kind,
                    item.symbol,
                    item.text,
                    json.dumps(item.tokens),
                    json.dumps(item.vector),
                )
                for item in chunks
            ],
        )

    def delete_file(self, path: str) -> None:
        self._conn.execute("DELETE FROM chunks WHERE path = ?", (path,))
        self._conn.execute("DELETE FROM files WHERE path = ?", (path,))

    def all_chunks(self) -> list[StoredChunk]:
        rows = self._conn.execute("SELECT * FROM chunks").fetchall()
        return [_row_to_chunk(row) for row in rows]

    def commit(self) -> None:
        self._conn.commit()


def _row_to_chunk(row: sqlite3.Row) -> StoredChunk:
    return StoredChunk(
        chunk_id=str(row["id"]),
        path=str(row["path"]),
        start_line=int(row["start_line"]),
        end_line=int(row["end_line"]),
        kind=str(row["kind"]),
        symbol=row["symbol"],
        text=str(row["text"]),
        tokens=json.loads(row["tokens"]),
        vector=json.loads(row["vector"]),
    )
