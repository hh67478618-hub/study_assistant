"""周报模块：汇总本周学习数据 → LLM 写报告。"""

from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request

from db import get_db
from llm import chat
from prompts import SYSTEM_REPORT_WRITER

reports_bp = Blueprint('reports', __name__, url_prefix='/api/reports/weekly')


def _default_week():
    """本周一 ~ 本周日（字符串）。"""
    today = datetime.now().date()
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    return monday.isoformat(), sunday.isoformat()


@reports_bp.route('/generate', methods=['POST'])
def generate_report():
    data = request.get_json(silent=True) or {}
    week_start = data.get('weekStart')
    week_end = data.get('weekEnd')

    if not week_start or not week_end:
        week_start, week_end = _default_week()

    db = get_db()

    # 本周上传的资料
    docs = db.execute(
        "SELECT file_name FROM documents "
        "WHERE upload_time >= ? AND upload_time <= ? ORDER BY upload_time",
        (week_start, week_end + 'T23:59:59'),
    ).fetchall()
    doc_names = [d['file_name'] for d in docs]

    # 本周测评
    quizzes = db.execute(
        "SELECT id, total_score FROM quizzes "
        "WHERE created_at >= ? AND created_at <= ?",
        (week_start, week_end + 'T23:59:59'),
    ).fetchall()
    scores = [q['total_score'] for q in quizzes if q['total_score'] is not None]
    avg = round(sum(scores) / len(scores), 1) if scores else 0

    # 薄弱点线索：本周答错的题
    wrong = db.execute(
        "SELECT q.stem FROM answers a "
        "JOIN questions q ON a.question_id = q.id "
        "JOIN quizzes z ON a.quiz_id = z.id "
        "WHERE a.is_correct = 0 AND z.created_at >= ? AND z.created_at <= ?",
        (week_start, week_end + 'T23:59:59'),
    ).fetchall()
    weak = [w['stem'] for w in wrong]

    # 结构化统计（供前端渲染图表）
    trend_rows = db.execute(
        "SELECT created_at, total_score FROM quizzes "
        "WHERE total_score IS NOT NULL ORDER BY created_at ASC").fetchall()
    trend = [{'date': r['created_at'][:10], 'score': r['total_score']} for r in trend_rows]
    mastered = db.execute(
        "SELECT COUNT(DISTINCT knowledge_point_id) FROM user_knowledge_mastery "
        "WHERE status='mastered'").fetchone()[0]
    learning = db.execute(
        "SELECT COUNT(DISTINCT knowledge_point_id) FROM user_knowledge_mastery "
        "WHERE status='learning'").fetchone()[0]
    total_kp = db.execute('SELECT COUNT(*) FROM knowledge_points').fetchone()[0]
    unseen = max(0, total_kp - mastered - learning)
    stats = {
        'quizCount': len(quizzes),
        'averageScore': avg,
        'trend': trend,
        'mastery': {'mastered': mastered, 'learning': learning, 'unseen': unseen},
    }

    data_text = (
        '本周学习数据如下：\n'
        '- 上传的资料：%s\n'
        '- 测评次数：%d，平均分：%s\n'
        '- 答错的题目（薄弱点线索）：%s\n\n'
        '请据此生成学习周报。'
    ) % (
        '、'.join(doc_names) if doc_names else '无',
        len(quizzes),
        avg,
        '、'.join(weak) if weak else '无',
    )

    try:
        content = chat([
            {'role': 'system', 'content': SYSTEM_REPORT_WRITER},
            {'role': 'user', 'content': data_text},
        ])
    except Exception as e:
        return jsonify({'message': '生成周报失败：%s' % e}), 500

    cur = db.execute(
        "INSERT INTO weekly_reports (week_start, week_end, content, created_at) "
        "VALUES (?, ?, ?, ?)",
        (week_start, week_end, content, datetime.now().isoformat()),
    )
    db.commit()

    return jsonify({'reportId': cur.lastrowid, 'content': content, 'stats': stats})


@reports_bp.route('', methods=['GET'])
def list_reports():
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('pageSize', 20, type=int)
    db = get_db()
    total = db.execute('SELECT COUNT(*) FROM weekly_reports').fetchone()[0]
    rows = db.execute(
        'SELECT id, week_start, week_end, created_at FROM weekly_reports '
        'ORDER BY id DESC LIMIT ? OFFSET ?',
        (page_size, (page - 1) * page_size),
    ).fetchall()
    lst = [{
        'id': r['id'],
        'weekStart': r['week_start'],
        'weekEnd': r['week_end'],
        'createdAt': r['created_at'],
    } for r in rows]
    return jsonify({'list': lst, 'total': total})


@reports_bp.route('/<int:report_id>', methods=['GET'])
def get_report(report_id):
    db = get_db()
    r = db.execute('SELECT * FROM weekly_reports WHERE id=?', (report_id,)).fetchone()
    if r is None:
        return jsonify({'message': '报告不存在'}), 404
    return jsonify({
        'id': r['id'],
        'weekStart': r['week_start'],
        'weekEnd': r['week_end'],
        'content': r['content'],
        'createdAt': r['created_at'],
    })
