"""聊天模块：基于选中资料全文 + LLM 作答，存对话记录。"""

import json
from datetime import datetime

from flask import Blueprint, Response, jsonify, request, stream_with_context

from db import get_db
from llm import chat, chat_stream
from prompts import SYSTEM_TUTOR
from routes.common import load_documents_text

chat_bp = Blueprint('chat', __name__, url_prefix='/api')


def _prepare_chat(question, document_ids, conversation_id):
    """召回上下文、校验/新建会话、拼 messages、存用户消息。

    返回 (conversation_id, llm_messages, sources)。
    """
    context, sources = load_documents_text(document_ids, question)
    db = get_db()

    if conversation_id:
        exists = db.execute(
            'SELECT id FROM conversations WHERE id=?', (conversation_id,)).fetchone()
        if exists is None:
            conversation_id = None
    if not conversation_id:
        cur = db.execute(
            "INSERT INTO conversations (title, created_at) VALUES (?, ?)",
            (question[:30], datetime.now().isoformat()),
        )
        db.commit()
        conversation_id = cur.lastrowid

    history = db.execute(
        'SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id ASC',
        (conversation_id,),
    ).fetchall()

    llm_messages = [{'role': 'system', 'content': SYSTEM_TUTOR}]
    for h in history[-8:]:
        llm_messages.append({'role': h['role'], 'content': h['content']})

    user_content = question
    if context:
        user_content = '以下是资料内容：\n\n%s\n\n我的问题：%s' % (context, question)
    llm_messages.append({'role': 'user', 'content': user_content})

    db.execute(
        "INSERT INTO messages (conversation_id, role, content, sources, created_at) "
        "VALUES (?, 'user', ?, '[]', ?)",
        (conversation_id, question, datetime.now().isoformat()),
    )
    db.commit()

    return conversation_id, llm_messages, sources


@chat_bp.route('/chat', methods=['POST'])
def handle_chat():
    data = request.get_json(silent=True) or {}
    question = (data.get('question') or '').strip()
    if not question:
        return jsonify({'message': '问题不能为空'}), 400
    document_ids = data.get('documentIds') or []
    conversation_id = data.get('conversationId')

    conversation_id, llm_messages, sources = _prepare_chat(question, document_ids, conversation_id)

    answer = chat(llm_messages)

    db = get_db()
    db.execute(
        "INSERT INTO messages (conversation_id, role, content, sources, created_at) "
        "VALUES (?, 'assistant', ?, ?, ?)",
        (conversation_id, answer, json.dumps(sources, ensure_ascii=False), datetime.now().isoformat()),
    )
    db.commit()

    return jsonify({'conversationId': conversation_id, 'answer': answer, 'sources': sources})


@chat_bp.route('/chat/stream', methods=['POST'])
def handle_chat_stream():
    data = request.get_json(silent=True) or {}
    question = (data.get('question') or '').strip()
    if not question:
        return jsonify({'message': '问题不能为空'}), 400
    document_ids = data.get('documentIds') or []
    conversation_id = data.get('conversationId')

    conversation_id, llm_messages, sources = _prepare_chat(question, document_ids, conversation_id)

    def generate():
        # 先发 sources，前端可提前拿到引用来源
        yield 'data: ' + json.dumps({'sources': sources}, ensure_ascii=False) + '\n\n'
        full = ''
        try:
            for delta in chat_stream(llm_messages):
                full += delta
                yield 'data: ' + json.dumps({'delta': delta}, ensure_ascii=False) + '\n\n'
        except Exception as e:
            yield 'data: ' + json.dumps({'error': str(e)}, ensure_ascii=False) + '\n\n'
        else:
            db = get_db()
            db.execute(
                "INSERT INTO messages (conversation_id, role, content, sources, created_at) "
                "VALUES (?, 'assistant', ?, ?, ?)",
                (conversation_id, full, json.dumps(sources, ensure_ascii=False), datetime.now().isoformat()),
            )
            db.commit()
        finally:
            yield 'data: ' + json.dumps({'done': True}, ensure_ascii=False) + '\n\n'

    return Response(
        stream_with_context(generate()),
        mimetype='text/event-stream',
        headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'},
    )


@chat_bp.route('/conversations', methods=['POST'])
def create_conversation():
    data = request.get_json(silent=True) or {}
    title = (data.get('title') or '').strip() or '新对话'
    db = get_db()
    cur = db.execute(
        "INSERT INTO conversations (title, created_at) VALUES (?, ?)",
        (title, datetime.now().isoformat()),
    )
    db.commit()
    return jsonify({'id': cur.lastrowid, 'title': title, 'createdAt': datetime.now().isoformat()})


@chat_bp.route('/conversations', methods=['GET'])
def list_conversations():
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('pageSize', 20, type=int)
    db = get_db()
    total = db.execute('SELECT COUNT(*) FROM conversations').fetchone()[0]
    rows = db.execute(
        'SELECT id, title, created_at FROM conversations ORDER BY id DESC LIMIT ? OFFSET ?',
        (page_size, (page - 1) * page_size),
    ).fetchall()
    lst = [{'id': r['id'], 'title': r['title'], 'createdAt': r['created_at']} for r in rows]
    return jsonify({'list': lst, 'total': total})


@chat_bp.route('/conversations/<int:conversation_id>', methods=['DELETE'])
def delete_conversation(conversation_id):
    db = get_db()
    r = db.execute('SELECT id FROM conversations WHERE id=?', (conversation_id,)).fetchone()
    if r is None:
        return jsonify({'message': '对话不存在'}), 404
    db.execute('DELETE FROM messages WHERE conversation_id=?', (conversation_id,))
    db.execute('DELETE FROM conversations WHERE id=?', (conversation_id,))
    db.commit()
    return jsonify({'success': True})


@chat_bp.route('/conversations/<int:conversation_id>/messages', methods=['GET'])
def list_messages(conversation_id):
    db = get_db()
    rows = db.execute(
        'SELECT role, content, sources, created_at FROM messages '
        'WHERE conversation_id=? ORDER BY id ASC',
        (conversation_id,),
    ).fetchall()
    lst = []
    for r in rows:
        try:
            sources = json.loads(r['sources']) if r['sources'] else []
        except (TypeError, ValueError):
            sources = []
        lst.append({
            'role': r['role'],
            'content': r['content'],
            'sources': sources,
            'createdAt': r['created_at'],
        })
    return jsonify({'list': lst})
