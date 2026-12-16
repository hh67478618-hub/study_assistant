"""复习模块：错题本 + 间隔重复。

- 错题收录：改卷后 is_correct=0 的题自动进 review_schedule（见 quiz.py）。
- 间隔序列 [1, 3, 7, 15] 天：重做对 → 进入下一间隔；连续对 3 次 → 攻克移出。
- 重做错 → 间隔重置为 1 天。
"""

import json
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request

from db import get_db

review_bp = Blueprint('review', __name__, url_prefix='/api/review')

INTERVALS = [1, 3, 7, 15]  # 间隔序列（天）
MASTER_AT = 3              # 连续答对次数达到该值即「已攻克」


def _now():
    return datetime.now()


@review_bp.route('/queue', methods=['GET'])
def review_queue():
    """到期（next_review_at <= 现在）且未攻克的错题。"""
    db = get_db()
    now = _now().isoformat()
    rows = db.execute(
        "SELECT rs.id, rs.question_id, q.type, q.stem, q.options, q.correct_answer, q.source "
        "FROM review_schedule rs "
        "JOIN questions q ON q.id = rs.question_id "
        "WHERE rs.mastered = 0 AND rs.next_review_at <= ? "
        "ORDER BY rs.next_review_at ASC",
        (now,),
    ).fetchall()
    lst = []
    for r in rows:
        options = json.loads(r['options']) if r['options'] else None
        lst.append({
            'reviewId': r['id'],
            'questionId': r['question_id'],
            'type': r['type'],
            'stem': r['stem'],
            'options': options,
            'correctAnswer': r['correct_answer'],
            'source': r['source'],
        })
    return jsonify({'list': lst, 'total': len(lst)})


@review_bp.route('/<int:question_id>/submit', methods=['POST'])
def review_submit(question_id):
    """提交重做结果。correct=true 进入下一间隔，连续对 MASTER_AT 次攻克。"""
    data = request.get_json(silent=True) or {}
    raw = data.get('correct')
    # 只接受显式的布尔 True / 数字 1 为「答对」，拒绝字符串（防 bool("false")==True 的坑）
    correct = raw is True or raw == 1
    db = get_db()
    r = db.execute(
        'SELECT * FROM review_schedule WHERE question_id=?', (question_id,)).fetchone()
    if r is None:
        return jsonify({'message': '该题不在错题本中'}), 404

    mastered = False
    if correct:
        count = (r['review_count'] or 0) + 1
        mastered = count >= MASTER_AT
        if mastered:
            db.execute(
                "UPDATE review_schedule SET review_count=?, mastered=1, "
                "interval_days=NULL, next_review_at=NULL WHERE id=?",
                (count, r['id']))
        else:
            interval = INTERVALS[min(count - 1, len(INTERVALS) - 1)]
            db.execute(
                "UPDATE review_schedule SET review_count=?, mastered=0, "
                "interval_days=?, next_review_at=? WHERE id=?",
                (count, interval, (_now() + timedelta(days=interval)).isoformat(), r['id']))
    else:
        db.execute(
            "UPDATE review_schedule SET review_count=0, mastered=0, interval_days=1, "
            "next_review_at=? WHERE id=?",
            ((_now() + timedelta(days=1)).isoformat(), r['id']))
    db.commit()
    return jsonify({'success': True, 'mastered': mastered})


@review_bp.route('/wrong', methods=['GET'])
def review_wrong():
    """错题本列表（所有未攻克的错题）。"""
    db = get_db()
    rows = db.execute(
        "SELECT rs.id, rs.question_id, rs.next_review_at, rs.interval_days, q.type, q.stem "
        "FROM review_schedule rs "
        "JOIN questions q ON q.id = rs.question_id "
        "WHERE rs.mastered = 0 ORDER BY rs.next_review_at ASC").fetchall()
    lst = [{
        'reviewId': r['id'],
        'questionId': r['question_id'],
        'type': r['type'],
        'stem': r['stem'],
        'nextReviewAt': r['next_review_at'],
        'intervalDays': r['interval_days'],
    } for r in rows]
    return jsonify({'list': lst, 'total': len(lst)})
