"""资料模块：上传 / 列表 / 详情 / 删除。

上传流程：存文件 → 插库(parse_status=pending) → 立即返回 → 后台线程解析全文落库。
删除流程：删磁盘文件 + 删数据库记录。
"""

import os
import threading
import uuid
import sqlite3
from datetime import datetime

from flask import Blueprint, current_app, jsonify, request

from db import get_db
from parsers import extract_text, ext_to_type
from retrieval import index_chunks, save_embeddings

documents_bp = Blueprint('documents', __name__, url_prefix='/api/documents')


def _embed_worker(db_path, document_id, chunks):
    """后台算 embedding 写回（失败不影响关键词检索）。"""
    if not chunks:
        return
    conn = sqlite3.connect(db_path)
    try:
        save_embeddings(conn, document_id, chunks)
    except Exception:
        pass
    finally:
        conn.close()


def _parse_worker(db_path, document_id, filepath, file_type):
    """后台线程：提取全文 + 分块入库（秒级完成即标记 success），embedding 异步补。"""
    conn = sqlite3.connect(db_path)
    chunks = []
    try:
        conn.execute(
            "UPDATE documents SET parse_status='parsing' WHERE id=?", (document_id,))
        conn.commit()
        text = extract_text(filepath, file_type)
        conn.execute(
            "UPDATE documents SET content=?, parse_status='success' WHERE id=?",
            (text, document_id))
        conn.commit()
        # 分块入库（embedding 留空，秒级完成，关键词检索立即可用）
        chunks = index_chunks(conn, document_id, text)
    except Exception:
        conn.execute(
            "UPDATE documents SET parse_status='failed' WHERE id=?", (document_id,))
        conn.commit()
    finally:
        conn.close()

    # embedding 异步补（不阻塞「完成」状态，算完向量检索自动增强）
    threading.Thread(
        target=_embed_worker, args=(db_path, document_id, chunks), daemon=True).start()


@documents_bp.route('/upload', methods=['POST'])
def upload():
    if 'file' not in request.files:
        return jsonify({'message': '未收到文件'}), 400
    f = request.files['file']
    if not f.filename:
        return jsonify({'message': '文件名为空'}), 400

    ext = os.path.splitext(f.filename)[1].lower()
    # 老格式给可操作提示（另存为新格式）
    if ext in ('.doc', '.ppt'):
        return jsonify({
            'message': '暂不支持 %s 老格式，请用 Office 另存为 %s 后再上传' % (ext, ext + 'x')
        }), 400

    file_type = ext_to_type(f.filename)
    if file_type is None:
        return jsonify({'message': '不支持的格式，仅支持 PDF/PPTX/DOCX/Markdown/TXT'}), 400

    filename = uuid.uuid4().hex + ext
    filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
    f.save(filepath)
    size = os.path.getsize(filepath)

    db = get_db()
    cur = db.execute(
        "INSERT INTO documents (file_name, file_type, file_path, size, parse_status, upload_time) "
        "VALUES (?, ?, ?, ?, 'pending', ?)",
        (f.filename, file_type, filepath, size, datetime.now().isoformat()),
    )
    db.commit()
    document_id = cur.lastrowid

    t = threading.Thread(
        target=_parse_worker,
        args=(current_app.config['DATABASE'], document_id, filepath, file_type),
        daemon=True,
    )
    t.start()

    return jsonify({'documentId': document_id, 'fileName': f.filename, 'parseStatus': 'pending'})


@documents_bp.route('', methods=['GET'])
def list_documents():
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('pageSize', 20, type=int)
    db = get_db()
    total = db.execute('SELECT COUNT(*) FROM documents').fetchone()[0]
    rows = db.execute(
        'SELECT id, file_name, file_type, size, parse_status, upload_time '
        'FROM documents ORDER BY id DESC LIMIT ? OFFSET ?',
        (page_size, (page - 1) * page_size),
    ).fetchall()
    lst = [{
        'id': r['id'],
        'fileName': r['file_name'],
        'fileType': r['file_type'],
        'size': r['size'],
        'parseStatus': r['parse_status'],
        'uploadTime': r['upload_time'],
    } for r in rows]
    return jsonify({'list': lst, 'total': total})


@documents_bp.route('/<int:document_id>', methods=['GET'])
def get_document(document_id):
    db = get_db()
    r = db.execute('SELECT * FROM documents WHERE id=?', (document_id,)).fetchone()
    if r is None:
        return jsonify({'message': '文档不存在'}), 404
    return jsonify({
        'id': r['id'],
        'fileName': r['file_name'],
        'parseStatus': r['parse_status'],
        'content': r['content'],
        'uploadTime': r['upload_time'],
    })


@documents_bp.route('/<int:document_id>', methods=['DELETE'])
def delete_document(document_id):
    db = get_db()
    r = db.execute('SELECT * FROM documents WHERE id=?', (document_id,)).fetchone()
    if r is None:
        return jsonify({'message': '文档不存在'}), 404

    # 删磁盘文件
    if r['file_path'] and os.path.exists(r['file_path']):
        os.remove(r['file_path'])

    # 删数据库记录（含分块）
    db.execute('DELETE FROM document_chunks WHERE document_id=?', (document_id,))
    db.execute('DELETE FROM documents WHERE id=?', (document_id,))
    db.commit()
    return jsonify({'success': True})


@documents_bp.route('/<int:document_id>/reparse', methods=['POST'])
def reparse_document(document_id):
    db = get_db()
    r = db.execute('SELECT * FROM documents WHERE id=?', (document_id,)).fetchone()
    if r is None:
        return jsonify({'message': '文档不存在'}), 404
    if not r['file_path'] or not os.path.exists(r['file_path']):
        return jsonify({'message': '源文件不存在，无法重新解析'}), 400

    t = threading.Thread(
        target=_parse_worker,
        args=(current_app.config['DATABASE'], document_id, r['file_path'], r['file_type']),
        daemon=True,
    )
    t.start()
    return jsonify({'documentId': document_id, 'parseStatus': 'pending'})


@documents_bp.route('/<int:document_id>/note', methods=['GET'])
def get_note(document_id):
    db = get_db()
    r = db.execute(
        'SELECT content FROM document_notes WHERE document_id=?', (document_id,)).fetchone()
    return jsonify({'documentId': document_id, 'content': r['content'] if r else ''})


@documents_bp.route('/<int:document_id>/note', methods=['PUT'])
def save_note(document_id):
    data = request.get_json(silent=True) or {}
    content = data.get('content') or ''
    db = get_db()
    doc = db.execute('SELECT id FROM documents WHERE id=?', (document_id,)).fetchone()
    if doc is None:
        return jsonify({'message': '文档不存在'}), 404
    r = db.execute(
        'SELECT id FROM document_notes WHERE document_id=?', (document_id,)).fetchone()
    now = datetime.now().isoformat()
    if r:
        db.execute(
            'UPDATE document_notes SET content=?, updated_at=? WHERE document_id=?',
            (content, now, document_id))
    else:
        db.execute(
            'INSERT INTO document_notes (document_id, content, updated_at) VALUES (?, ?, ?)',
            (document_id, content, now))
    db.commit()
    return jsonify({'documentId': document_id, 'content': content})
