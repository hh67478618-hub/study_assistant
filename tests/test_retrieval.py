"""检索模块测试：分块 + 关键词召回。"""

import sqlite3

from retrieval import chunk_text, extract_keywords, index_document, retrieve_chunks


def _make_conn():
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.execute(
        'CREATE TABLE document_chunks (id INTEGER PRIMARY KEY, document_id INTEGER, '
        'chunk_index INTEGER, content TEXT, location TEXT, embedding BLOB)')
    return conn


def test_chunk_text_empty():
    assert chunk_text('') == []


def test_chunk_text_splits_long_text():
    text = '这是一段测试内容。\n' * 200  # 约 1800 字，应切成多块
    chunks = chunk_text(text, chunk_size=500, overlap=50)
    assert len(chunks) >= 2
    assert all(len(c) <= 500 for c in chunks)


def test_chunk_text_short_text_single_chunk():
    chunks = chunk_text('短文本', chunk_size=500, overlap=50)
    assert len(chunks) == 1


def test_extract_keywords_chinese():
    kws = extract_keywords('位置编码的作用是什么')
    assert any(k in kws for k in ('位置', '编码', '作用'))


def test_retrieve_chunks_finds_tail():
    """答案在文档末尾的块能被关键词召回。"""
    conn = _make_conn()
    text = '开头内容。\n' * 50 + '中间内容。\n' * 500 + '位置编码采用正弦余弦函数生成。\n'
    index_document(conn, 1, text)
    result = retrieve_chunks(conn, [1], '位置编码用什么函数')
    assert len(result) > 0
    assert any('正弦' in r['content'] for r in result)
    # location 应为具体段落，而非「全文」
    assert result[0]['location'].startswith('第')


def test_retrieve_chunks_no_hit_returns_empty():
    conn = _make_conn()
    index_document(conn, 1, '完全没有关系的普通内容。\n' * 20)
    result = retrieve_chunks(conn, [1], '量子纠缠的贝尔不等式')
    assert result == []


def test_index_document_is_idempotent():
    """重解析时先删旧块再写，不会累积重复块。"""
    conn = _make_conn()
    index_document(conn, 1, '第一版内容。\n' * 30)
    index_document(conn, 1, '第二版内容。\n' * 30)
    n = conn.execute('SELECT COUNT(*) FROM document_chunks WHERE document_id=1').fetchone()[0]
    # 两版长度相同，块数应一致，而非翻倍
    assert n == len(chunk_text('第二版内容。\n' * 30))
