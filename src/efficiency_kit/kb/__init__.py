"""Incremental codebase knowledge base with hybrid BM25 + hashing-vector retrieval."""

from __future__ import annotations

from efficiency_kit.kb.indexer import KnowledgeBase
from efficiency_kit.kb.retrieve import hybrid_search

__all__ = ["KnowledgeBase", "hybrid_search"]
