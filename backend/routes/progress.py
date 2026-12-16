"""进度模块：总览统计 / 知识点掌握度 / 成绩趋势。"""

from flask import Blueprint, jsonify, request

from db import get_db

progress_bp = Blueprint('progress', __name__, url_prefix='/api/progress')


@progress_bp.route('/overview', methods=['GET'])
def overview():
    db = get_db()
    document_count = db.execute('SELECT COUNT(*) FROM documents').fetchone()[0]
    quiz_count = db.execute('SELECT COUNT(*) FROM quizzes').fetchone()[0]
    avg_row = db.execute(
        'SELECT AVG(total_score) FROM quizzes WHERE total_score IS NOT NULL').fetchone()
    average_score = round(avg_row[0], 1) if avg_row[0] is not None else 0
    mastered_count = db.execute(
        "SELECT COUNT(DISTINCT knowledge_point_id) FROM user_knowledge_mastery "
        "WHERE status='mastered'").fetchone()[0]
    learning_count = db.execute(
        "SELECT COUNT(DISTINCT knowledge_point_id) FROM user_knowledge_mastery "
        "WHERE status='learning'").fetchone()[0]
    return jsonify({
        'documentCount': document_count,
        'quizCount': quiz_count,
        'averageScore': average_score,
        'masteredCount': mastered_count,
        'unmasteredCount': learning_count,  # 薄弱点 = 学习中（未掌握）态
    })


@progress_bp.route('/knowledge-points', methods=['GET'])
def knowledge_points():
    status = request.args.get('status')
    db = get_db()
    rows = db.execute(
        "SELECT kp.id, kp.name, kp.source_document_id, m.status, m.score "
        "FROM knowledge_points kp "
        "LEFT JOIN user_knowledge_mastery m "
        "ON m.knowledge_point_id = kp.id AND m.user_id = 1").fetchall()
    lst = []
    for r in rows:
        if r['status'] is None:
            st = 'unseen'  # 未测 ≠ 不会
            score = None
        else:
            st = r['status']
            score = r['score']
        if status and st != status:
            continue
        lst.append({
            'id': r['id'],
            'name': r['name'],
            'status': st,
            'score': score,
            'sourceDocumentId': r['source_document_id'],
        })
    return jsonify({'list': lst})


@progress_bp.route('/trend', methods=['GET'])
def trend():
    db = get_db()
    rows = db.execute(
        "SELECT created_at, total_score FROM quizzes "
        "WHERE total_score IS NOT NULL ORDER BY created_at ASC").fetchall()
    lst = [{'date': r['created_at'][:10], 'score': r['total_score']} for r in rows]
    return jsonify({'list': lst})
