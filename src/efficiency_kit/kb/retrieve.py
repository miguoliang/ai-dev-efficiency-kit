"""Hybrid BM25 + hashing-vector retrieval with Reciprocal Rank Fusion."""

from __future__ import annotations

from efficiency_kit.kb.store import StoredChunk
from efficiency_kit.kb.vectors import BM25Index, cosine, hash_vector, tokenize
from efficiency_kit.models import Citation, SearchHit


def hybrid_search(
    chunks: list[StoredChunk],
    query: str,
    *,
    dim: int,
    rrf_k: int = 60,
    limit: int = 5,
) -> list[SearchHit]:
    if not chunks:
        return []
    q_tokens = tokenize(query)
    q_vec = hash_vector(q_tokens, dim)
    bm25 = BM25Index([item.tokens for item in chunks])
    bm25_scores = bm25.scores(q_tokens)
    vec_scores = [cosine(q_vec, item.vector) for item in chunks]
    bm25_rank = _ranks(bm25_scores)
    vec_rank = _ranks(vec_scores)
    fused: list[SearchHit] = []
    for idx, chunk in enumerate(chunks):
        rrf = 1.0 / (rrf_k + bm25_rank[idx]) + 1.0 / (rrf_k + vec_rank[idx])
        fused.append(
            SearchHit(
                chunk_id=chunk.chunk_id,
                citation=Citation(
                    path=chunk.path,
                    start_line=chunk.start_line,
                    end_line=chunk.end_line,
                    score=rrf,
                    snippet=_snippet(chunk.text),
                    kind=chunk.kind,
                ),
                bm25=bm25_scores[idx],
                vector=vec_scores[idx],
                rrf=rrf,
            )
        )
    fused.sort(key=lambda hit: hit.rrf, reverse=True)
    return fused[:limit]


def _ranks(scores: list[float]) -> list[int]:
    order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    ranks = [0] * len(scores)
    for rank, idx in enumerate(order, start=1):
        ranks[idx] = rank
    return ranks


def _snippet(text: str, width: int = 240) -> str:
    compact = " ".join(text.split())
    return compact if len(compact) <= width else compact[: width - 1] + "…"
