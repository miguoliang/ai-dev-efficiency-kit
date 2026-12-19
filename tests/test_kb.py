from __future__ import annotations

from efficiency_kit.kb import KnowledgeBase
from efficiency_kit.kb.chunker import chunk_markdown, chunk_python
from efficiency_kit.paths import samples_dir


def test_python_and_markdown_chunkers_keep_line_spans():
    source = (
        "'''doc'''\n\n"
        "def alpha():\n    return 1\n\n"
        "class Box:\n    def meth(self):\n        return 2\n"
    )
    py = chunk_python("mod.py", source)
    names = {item.symbol for item in py}
    assert "alpha" in names
    assert "Box.meth" in names
    md = chunk_markdown("doc.md", "# Title\nhello\n\n## Next\nworld\n")
    assert md[0].start_line == 1
    assert any(item.symbol == "Next" for item in md)


def test_incremental_index_skip_update_delete(settings, tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    (root / "a.md").write_text("# A\nredis timeout runbook\n", encoding="utf-8")
    (root / "b.py").write_text("def charge():\n    return 1\n", encoding="utf-8")
    kb = KnowledgeBase(db_path=settings.kb_db, settings=settings)

    first = kb.index_path(root)
    assert first.updated == 2
    assert first.skipped == 0
    assert first.deleted == 0

    second = kb.index_path(root)
    assert second.updated == 0
    assert second.skipped == 2

    (root / "a.md").write_text("# A\nredis timeout runbook updated\n", encoding="utf-8")
    third = kb.index_path(root)
    assert third.updated == 1
    assert third.skipped == 1

    (root / "b.py").unlink()
    fourth = kb.index_path(root)
    assert fourth.deleted == 1
    paths = {chunk.path for chunk in kb.store.all_chunks()}
    assert "b.py" not in paths
    assert "a.md" in paths
    kb.close()


def test_hybrid_search_returns_file_line_citations(settings):
    kb = KnowledgeBase(db_path=settings.kb_db, settings=settings)
    kb.index_path(samples_dir() / "kb")
    hits = kb.search("Redis timeout payment-svc session", limit=3)
    assert hits
    top = hits[0]
    assert top.citation.path.endswith((".md", ".py"))
    assert top.citation.start_line >= 1
    assert ":" in top.citation.ref()
    assert top.citation.ref() == f"{top.citation.path}:{top.citation.start_line}"
    kb.close()
