"""路由共享工具：召回选中资料的相关分块，拼成给 LLM 的上下文。

- 有 query（聊天）：关键词召回 Top-N 相关块
- 无 query（出题）：均匀采样覆盖全文
"""

from db import get_db
from retrieval import all_chunks, retrieve_chunks, retrieve_chunks_vector

MAX_CONTEXT_CHARS = 12000
_CHUNK_SIZE = 500


def _doc_name_map(db, document_ids):
    placeholders = ','.join('?' * len(document_ids))
    rows = db.execute(
        'SELECT id, file_name FROM documents WHERE id IN (%s)' % placeholders,
        list(document_ids),
    ).fetchall()
    return {r['id']: r['file_name'] for r in rows}


def _sample_chunks(chunks, max_chars=MAX_CONTEXT_CHARS):
    """均匀采样，让总长不超 max_chars，同时尽量覆盖全文。"""
    if not chunks:
        return chunks
    total = sum(len(c['content']) for c in chunks)
    if total <= max_chars:
        return chunks
    keep = max(1, max_chars // _CHUNK_SIZE)
    step = max(1, len(chunks) // keep)
    return chunks[::step]


def load_documents_text(document_ids, query=''):
    """召回相关分块，返回 (context, sources)。

    - context: 拼好的上下文（标注资料名 + 段落位置）
    - sources: [{documentId, documentName, location}]，location 为具体段落
    """
    if not document_ids:
        return '', []

    db = get_db()
    name_map = _doc_name_map(db, document_ids)

    if query:
        # 优先向量召回（语义），失败/无结果退化为关键词召回，再退化为取前几块
        chunks = retrieve_chunks_vector(db, document_ids, query)
        if not chunks:
            chunks = retrieve_chunks(db, document_ids, query)
        if not chunks:
            chunks = all_chunks(db, document_ids)[:4]
    else:
        chunks = _sample_chunks(all_chunks(db, document_ids))

    texts = []
    sources = []
    total = 0
    for c in chunks:
        name = name_map.get(c['document_id'], '')
        texts.append('【资料：%s · %s】\n%s' % (name, c['location'], c['content']))
        sources.append({
            'documentId': c['document_id'],
            'documentName': name,
            'location': c['location'],
        })
        total += len(c['content'])
        if total >= MAX_CONTEXT_CHARS:
            break

    return '\n\n'.join(texts), sources
