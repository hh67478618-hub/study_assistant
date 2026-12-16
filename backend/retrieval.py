"""检索：分块 + 召回。

Phase 1：关键词召回（零依赖，立竿见影）。
Phase 2：本地向量召回（见 embedding 相关函数，模型可选加载）。

分块策略：段落优先，段落内部超长再按固定长度硬切，相邻块重叠 overlap 字，
避免切断语义导致漏召回。
"""

import re

CHUNK_SIZE = 500   # 每块约 500 字
OVERLAP = 50       # 相邻块重叠 50 字
TOP_N = 8          # 召回块数

# 停用字（虚词/疑问词用字，2-gram 过滤时排除含这些字的组合）
_STOP_CHARS = set(
    '的了是在和就有不人都一上也很到说要去你我会他对没我们这那什么哪些如何为什么'
    '怎么请问告诉解释说明介绍一下能否或者还是以及因为所以但是为而'
)


def chunk_text(text, chunk_size=CHUNK_SIZE, overlap=OVERLAP):
    """把长文本切成若干块，返回 list[str]。"""
    if not text:
        return []
    paragraphs = [p.strip() for p in re.split(r'\n+', text) if p.strip()]

    # 第一步：段落优先合并到接近 chunk_size
    merged = []
    buf = ''
    for para in paragraphs:
        if not buf:
            buf = para
        elif len(buf) + len(para) + 1 <= chunk_size:
            buf += '\n' + para
        else:
            merged.append(buf)
            # 重叠：新块从上一块末尾 overlap 字开始
            buf = (buf[-overlap:] + '\n' + para) if overlap and len(buf) > overlap else para
    if buf:
        merged.append(buf)

    # 第二步：超长单块按固定长度硬切 + 重叠
    result = []
    step = max(1, chunk_size - overlap)
    for c in merged:
        if len(c) <= chunk_size:
            result.append(c)
        else:
            for i in range(0, len(c), step):
                seg = c[i:i + chunk_size].strip()
                if seg:
                    result.append(seg)
    return result


def _embed_chunks(chunks):
    """批量向量化，失败返回空列表（退化：无 embedding，关键词召回兜底）。"""
    if not chunks:
        return []
    try:
        from embedding import embed_texts
        return embed_texts(chunks)
    except Exception:
        return []


def index_chunks(conn, document_id, text):
    """分块写入 document_chunks（embedding 先留空），返回块列表。

    解析后立即调用，秒级完成，让关键词检索马上可用；向量化由 save_embeddings 异步补。
    """
    conn.execute('DELETE FROM document_chunks WHERE document_id=?', (document_id,))
    chunks = chunk_text(text)
    for i, chunk in enumerate(chunks):
        conn.execute(
            'INSERT INTO document_chunks (document_id, chunk_index, content, location, embedding) '
            'VALUES (?, ?, ?, ?, NULL)',
            (document_id, i, chunk, '第 %d 段' % (i + 1)),
        )
    conn.commit()
    return chunks


def save_embeddings(conn, document_id, chunks):
    """批量算 embedding 并写回 document_chunks（失败则跳过，关键词检索兜底）。"""
    vectors = _embed_chunks(chunks)
    if not vectors:
        return
    for i, chunk in enumerate(chunks):
        emb = vectors[i].tobytes() if i < len(vectors) else None
        conn.execute(
            'UPDATE document_chunks SET embedding=? WHERE document_id=? AND chunk_index=?',
            (emb, document_id, i),
        )
    conn.commit()


def index_document(conn, document_id, text):
    """分块 + 同步算 embedding（供测试/小文档使用），幂等。"""
    chunks = index_chunks(conn, document_id, text)
    save_embeddings(conn, document_id, chunks)


def extract_keywords(query):
    """提取关键词：英文/数字词 + 中文 2-gram（去掉含停用字的组合）。

    中文无空格分词，用 2-gram 做轻量切词，不引分词依赖。
    """
    keywords = re.findall(r'[a-zA-Z0-9]{2,}', query)
    zh = re.sub(r'[^\u4e00-\u9fff]', '', query)
    for i in range(len(zh) - 1):
        bigram = zh[i:i + 2]
        if not any(ch in _STOP_CHARS for ch in bigram):
            keywords.append(bigram)
    return keywords


def keyword_score(query, text):
    """关键词在文本中的命中数（去重计数），作为相关性分数。"""
    keywords = extract_keywords(query)
    if not keywords:
        return 0
    return sum(1 for kw in keywords if kw in text)


def retrieve_chunks(conn, document_ids, query, top_n=TOP_N):
    """按关键词召回 Top-N 个相关块。

    返回 [{document_id, location, content}]，按相关性降序。
    """
    if not document_ids:
        return []
    placeholders = ','.join('?' * len(document_ids))
    rows = conn.execute(
        'SELECT document_id, chunk_index, content, location FROM document_chunks '
        'WHERE document_id IN (%s)' % placeholders,
        list(document_ids),
    ).fetchall()

    scored = [(keyword_score(query, r['content']), r) for r in rows]
    scored = [(s, r) for s, r in scored if s > 0]
    scored.sort(key=lambda x: x[0], reverse=True)

    return [
        {'document_id': r['document_id'], 'location': r['location'], 'content': r['content']}
        for _, r in scored[:top_n]
    ]


def retrieve_chunks_vector(conn, document_ids, query, top_n=TOP_N):
    """向量语义召回 Top-N 块（需块已算 embedding，否则返回空）。"""
    if not document_ids:
        return []
    placeholders = ','.join('?' * len(document_ids))
    rows = conn.execute(
        'SELECT document_id, chunk_index, content, location, embedding FROM document_chunks '
        'WHERE document_id IN (%s)' % placeholders,
        list(document_ids),
    ).fetchall()
    valid = [r for r in rows if r['embedding'] is not None]
    if not valid:
        return []
    try:
        import numpy as np
        from embedding import cosine, embed_one
        q_vec = embed_one(query)
    except Exception:
        return []
    scored = []
    for r in valid:
        vec = np.frombuffer(r['embedding'], dtype=np.float32)
        scored.append((cosine(q_vec, vec), r))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {'document_id': r['document_id'], 'location': r['location'], 'content': r['content']}
        for _, r in scored[:top_n]
    ]


def all_chunks(conn, document_ids):
    """取多份资料的全部分块（用于出题等无 query 场景），按资料、块序排列。"""
    if not document_ids:
        return []
    placeholders = ','.join('?' * len(document_ids))
    rows = conn.execute(
        'SELECT document_id, chunk_index, content, location FROM document_chunks '
        'WHERE document_id IN (%s) ORDER BY document_id, chunk_index' % placeholders,
        list(document_ids),
    ).fetchall()
    return [
        {'document_id': r['document_id'], 'location': r['location'], 'content': r['content']}
        for r in rows
    ]
