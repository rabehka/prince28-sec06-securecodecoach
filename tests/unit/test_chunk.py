import pytest

from securecodecoach.ingest.chunk import (
    Block,
    chunk_fixed,
    chunk_pages,
    chunk_structure,
    merge_tiny,
    split_blocks,
    split_long,
    split_rows,
    tokens,
)


def test_tokens_estimate() -> None:
    assert tokens("") == 1
    assert tokens("a" * 400) == 100


def test_unknown_strategy_raises() -> None:
    with pytest.raises(ValueError, match="unknown strategy"):
        chunk_pages([(1, "hello", [])], strategy="semantic")


def test_fixed_overlap_validation() -> None:
    with pytest.raises(ValueError, match="overlap must be smaller"):
        chunk_fixed([(1, "hello world", [])], max_tokens=50, overlap=50)


def test_fixed_windows_and_overlap() -> None:
    text = "word " * 200  # 1000 chars = 250 tokens
    pieces = chunk_fixed([(1, text, ["Intro"])], max_tokens=100, overlap=20)
    assert len(pieces) >= 3
    assert all(p.kind == "text" for p in pieces)
    assert all(p.headings == ["Intro"] for p in pieces)
    # Overlap means end of first piece shares words with start of second
    assert pieces[0].text.split()[-3:] == pieces[1].text.split()[:3]


def test_fixed_tracks_pages_and_headings() -> None:
    pages = [
        (1, "Intro text here.", ["Overview"]),
        (2, "## Details\n\nMore text on page two.", ["Overview"]),
    ]
    pieces = chunk_fixed(pages, max_tokens=200, overlap=20)
    assert len(pieces) == 1
    assert pieces[0].page_no == 1
    assert pieces[0].page_end == 2


def test_fixed_ignores_hash_inside_code_fence() -> None:
    md = "```python\n# not a heading\nx = 1\n```\nAfter code."
    pieces = chunk_fixed([(1, md, ["Start"])], max_tokens=200, overlap=10)
    assert pieces[0].headings == ["Start"]


def test_split_blocks_identifies_all_kinds() -> None:
    md = (
        "# Title\n\n"
        "Paragraph one.\n\n"
        "- item one\n  wrapped line\n- item two\n\n"
        "| col1 | col2 |\n| --- | --- |\n| a | b |\n\n"
        "```python\n# comment\nprint(1)\n```"
    )
    blocks, in_code = split_blocks(md)
    assert not in_code
    kinds = [k for k, _ in blocks]
    assert kinds == ["heading", "text", "list", "table", "code"]


def test_split_blocks_unclosed_fence_carries_across_pages() -> None:
    b1, in_code = split_blocks("```python\nx = 1")
    assert in_code is True
    assert b1 == [("code", "```python\nx = 1")]
    b2, in_code2 = split_blocks("y = 2\n```", in_code=in_code)
    assert in_code2 is False
    assert b2 == [("code", "y = 2\n```")]


def test_structure_keeps_code_block_whole_over_limit() -> None:
    code = "```python\n" + ("x = 1234567890\n" * 40) + "```"  # > 150 tokens, < 450 tokens
    pieces = chunk_structure([(1, code, ["Auth"])], max_tokens=150)
    code_pieces = [p for p in pieces if p.kind == "code"]
    assert len(code_pieces) == 1
    assert code_pieces[0].text == code
    assert code_pieces[0].headings == ["Auth"]


def test_structure_keeps_table_whole_over_limit() -> None:
    rows = "\n".join(f"| user_{i} | role_{i} | permission_{i} |" for i in range(25))
    table = f"| User | Role | Perm |\n| --- | --- | --- |\n{rows}"
    pieces = chunk_structure([(1, table, ["RBAC"])], max_tokens=150)
    table_pieces = [p for p in pieces if p.kind == "table"]
    assert len(table_pieces) == 1
    assert table_pieces[0].text == table


def test_split_rows_preserves_table_header() -> None:
    rows = "\n".join(f"| row_{i} | value_{i} |" for i in range(30))
    table = f"| ColA | ColB |\n| --- | --- |\n{rows}"
    blk = Block("table", table, 1, [])
    parts = split_rows(blk, max_tokens=80)
    assert len(parts) > 1
    assert all(p.startswith("| ColA | ColB |\n| --- | --- |") for p in parts)


def test_split_long_paragraph_by_sentences() -> None:
    para = " ".join(f"Sentence number {i} is here." for i in range(40))
    parts = split_long(para, max_tokens=60)
    assert len(parts) > 1
    assert all(p.endswith(".") for p in parts)


def test_merge_tiny_joins_small_neighbour() -> None:
    units = [("text", "Short.", 1, 1), ("text", "A much longer explanatory paragraph.", 1, 1)]
    merged = merge_tiny(units, max_tokens=200)
    assert len(merged) == 1
    assert "Short." in merged[0][1]


def test_structure_creates_parent_for_multi_chunk_section() -> None:
    p1 = "First paragraph. " * 30
    p2 = "Second paragraph. " * 30
    md = f"## Password Hashing\n\n{p1}\n\n{p2}"
    pieces = chunk_structure([(1, md, [])], max_tokens=100)
    parents = [p for p in pieces if p.kind == "parent"]
    children = [p for p in pieces if p.kind != "parent"]
    assert len(parents) == 1
    assert len(children) >= 2
    assert all(c.parent == parents[0].ordinal for c in children)
    assert all(c.headings == ["Password Hashing"] for c in children)


def test_structure_no_parent_for_single_chunk_section() -> None:
    md = "## Single\n\nJust one short paragraph."
    pieces = chunk_structure([(1, md, [])], max_tokens=200)
    assert len(pieces) == 1
    assert pieces[0].kind == "text"
    assert pieces[0].parent is None


def test_piece_sha256_deterministic() -> None:
    p1 = chunk_structure([(1, "Hello world", [])], max_tokens=200)[0]
    p2 = chunk_structure([(1, "Hello world", [])], max_tokens=200)[0]
    assert p1.sha256 == p2.sha256
    assert len(p1.sha256) == 64
