"""每日一练：返回今日练习题目（到期错题）+ 到期错题数。"""

import json
from datetime import datetime

from flask import Blueprint, jsonify

from db import get_db

daily_bp = Blueprint('daily', __name__, url_prefix='/api')


@daily_bp.route('/daily', methods=['GET'])
def daily():
    db = get_db()
    now = datetime.now().isoformat()

    # 到期错题作为今日练习（最多 5 道）
    rows = db.execute(
        "SELECT rs.question_id, q.type, q.stem, q.options, q.source "
        "FROM review_schedule rs JOIN questions q ON q.id = rs.question_id "
        "WHERE rs.mastered = 0 AND rs.next_review_at <= ? "
        "ORDER BY rs.next_review_at ASC LIMIT 5",
        (now,),
    ).fetchall()

    today_questions = []
    for r in rows:
        options = json.loads(r['options']) if r['options'] else None
        today_questions.append({
            'questionId': r['question_id'],
            'type': r['type'],
            'stem': r['stem'],
            'options': options,
            'source': r['source'],
        })

    due_count = db.execute(
        "SELECT COUNT(*) FROM review_schedule WHERE mastered=0 AND next_review_at <= ?",
        (now,),
    ).fetchone()[0]

    return jsonify({'dueCount': due_count, 'todayQuestions': today_questions})
