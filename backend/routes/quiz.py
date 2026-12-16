"""测评模块：出题（命题官）+ 改卷（阅卷官）。"""

import json
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request

from db import get_db
from llm import chat_json
from prompts import SYSTEM_EXAMINER, SYSTEM_GRADER
from routes.common import load_documents_text

quiz_bp = Blueprint('quiz', __name__, url_prefix='/api/quizzes')


def _split_counts(total_count):
    """按配比拆分：判断 1/4、选择 1/2、简答 1/4。"""
    total = max(1, int(total_count))
    n_judgment = round(total * 0.25)
    n_choice = round(total * 0.5)
    n_short = total - n_judgment - n_choice
    if n_short < 0:
        n_choice += n_short
        n_short = 0
    return n_judgment, n_choice, n_short


def _get_or_create_knowledge_point(name, source_document_id):
    """按名称查知识点，没有则创建，返回其 id。"""
    if not name:
        return None
    name = name.strip()
    db = get_db()
    r = db.execute('SELECT id FROM knowledge_points WHERE name=?', (name,)).fetchone()
    if r:
        return r['id']
    cur = db.execute(
        "INSERT INTO knowledge_points (name, source_document_id) VALUES (?, ?)",
        (name, source_document_id),
    )
    db.commit()
    return cur.lastrowid


# 掌握度模型参数（经验值，待真实数据校准）
DECAY = 0.9             # 遗忘衰减系数：每过 1 天掌握分 × 0.9
WINDOW = 5              # 连续分基于最近 5 次作答
MASTER_THRESHOLD = 80   # 掌握阈值：≥80 视为「已掌握」


def _days_since(iso_str):
    """距今天数（用于遗忘衰减）。"""
    if not iso_str:
        return 0
    try:
        dt = datetime.fromisoformat(iso_str)
        return max(0, (datetime.now() - dt).days)
    except (ValueError, TypeError):
        return 0


def _update_mastery(question_id, score):
    """按该题所属知识点的最近 N 次作答，更新连续掌握分（0-100）与三态。

    连续分 = 最近 WINDOW 次作答平均得分 × 100，再按遗忘曲线衰减（× 0.9^天数）。
    三态：mastered（≥80）/ learning（<80）；「未测 unseen」由 progress 层在无记录时判定。
    """
    db = get_db()
    q = db.execute(
        'SELECT knowledge_point_id FROM questions WHERE id=?', (question_id,)).fetchone()
    if q is None or not q['knowledge_point_id']:
        return
    kp_id = q['knowledge_point_id']

    rows = db.execute(
        "SELECT a.score, z.created_at FROM answers a "
        "JOIN quizzes z ON a.quiz_id = z.id "
        "JOIN questions qu ON a.question_id = qu.id "
        "WHERE qu.knowledge_point_id=? ORDER BY a.id DESC LIMIT ?",
        (kp_id, WINDOW),
    ).fetchall()

    if not rows:
        return

    avg = sum(r['score'] for r in rows) / len(rows)
    score_pct = avg * 100.0
    # 可信度：作答次数不足 3 次时打折，避免「做对 1 题就 100 分」的假象
    score_pct *= min(1.0, len(rows) / 3.0)
    score_pct *= DECAY ** _days_since(rows[0]['created_at'])
    score_pct = round(score_pct, 1)

    status = 'mastered' if score_pct >= MASTER_THRESHOLD else 'learning'

    now = datetime.now().isoformat()
    r = db.execute(
        'SELECT id FROM user_knowledge_mastery WHERE user_id=1 AND knowledge_point_id=?',
        (kp_id,)).fetchone()
    if r:
        db.execute(
            "UPDATE user_knowledge_mastery SET status=?, score=?, updated_at=? WHERE id=?",
            (status, score_pct, now, r['id']))
    else:
        db.execute(
            "INSERT INTO user_knowledge_mastery (user_id, knowledge_point_id, status, score, updated_at) "
            "VALUES (1, ?, ?, ?, ?)",
            (kp_id, status, score_pct, now))
    db.execute(
        "INSERT INTO mastery_history (knowledge_point_id, score, status, created_at) "
        "VALUES (?, ?, ?, ?)",
        (kp_id, score_pct, status, now))
    db.commit()


def _add_to_review(question_id):
    """答错的题加入错题本（若尚未收录），首次复习间隔 1 天。"""
    db = get_db()
    exists = db.execute(
        'SELECT id FROM review_schedule WHERE question_id=?', (question_id,)).fetchone()
    if exists:
        return
    db.execute(
        "INSERT INTO review_schedule (question_id, next_review_at, interval_days, review_count, mastered) "
        "VALUES (?, ?, 1, 0, 0)",
        (question_id, (datetime.now() + timedelta(days=1)).isoformat()),
    )
    db.commit()


@quiz_bp.route('/generate', methods=['POST'])
def generate_quiz():
    data = request.get_json(silent=True) or {}
    document_ids = data.get('documentIds') or []
    counts = data.get('counts')
    total_count = data.get('totalCount') or 10
    difficulty = data.get('difficulty') or 'mixed'

    context, _ = load_documents_text(document_ids)
    if not context:
        return jsonify({'message': '请先上传并选择资料'}), 400

    # 题型数量：优先显式 counts，否则用 totalCount 按配比拆分（向后兼容）
    if counts:
        n_choice = int(counts.get('choice') or 0)
        n_judgment = int(counts.get('judgment') or 0)
        n_short = int(counts.get('shortAnswer') or 0)
        if n_choice + n_judgment + n_short <= 0:
            return jsonify({'message': '题目数量不能为 0'}), 400
    else:
        n_judgment, n_choice, n_short = _split_counts(total_count)

    # 难度指令
    if difficulty == 'mixed':
        diff_instruction = '难度在「简单 / 中等 / 较难」之间均匀搭配'
    else:
        diff_label = {'easy': '简单', 'medium': '中等', 'hard': '较难'}.get(difficulty)
        if diff_label is None:
            return jsonify({'message': '难度参数不合法，仅支持 easy/medium/hard/mixed'}), 400
        diff_instruction = '所有题目难度均为「%s」' % diff_label

    user_prompt = (
        '请根据以下资料内容出题：\n\n'
        '【资料内容】\n%s\n\n'
        '【出题要求】\n'
        '- 判断题 %d 道\n'
        '- 选择题 %d 道\n'
        '- 简答题 %d 道\n'
        '- %s\n'
        '- 每道题必须能在资料中找到依据\n\n'
        '【输出格式】只输出一个 JSON 数组，不要任何其他文字。每题字段：\n'
        '{"type": "choice|judgment|short_answer", "stem": "题干", '
        '"options": ["A. ...", "B. ...", "C. ...", "D. ..."], "answer": "正确答案", '
        '"keyPoints": ["要点1", "要点2"], "difficulty": "easy|medium|hard", '
        '"source": "出处", "knowledgePoint": "这题考察的知识点名称"}\n'
        '说明：choice 用 type=choice 且必填 options 与 answer；judgment 用 type=judgment，'
        'answer 只能是「正确」或「错误」，无 options；short_answer 用 type=short_answer，'
        '必填 answer 与 keyPoints，无 options。knowledgePoint 是每题考察的知识点（简短名称）。'
    ) % (context, n_judgment, n_choice, n_short, diff_instruction)

    try:
        questions = chat_json([
            {'role': 'system', 'content': SYSTEM_EXAMINER},
            {'role': 'user', 'content': user_prompt},
        ])
    except Exception as e:
        return jsonify({'message': '出题失败：%s' % e}), 500

    if not isinstance(questions, list) or not questions:
        return jsonify({'message': '出题结果为空或格式异常'}), 500

    db = get_db()
    cur = db.execute(
        "INSERT INTO quizzes (document_ids, created_at) VALUES (?, ?)",
        (json.dumps(document_ids), datetime.now().isoformat()),
    )
    db.commit()
    quiz_id = cur.lastrowid

    saved = []
    src_doc = document_ids[0] if document_ids else None
    for q in questions:
        qtype = q.get('type')
        options = json.dumps(q.get('options'), ensure_ascii=False) if q.get('options') else None
        key_points = json.dumps(q.get('keyPoints'), ensure_ascii=False) if q.get('keyPoints') else None
        kp_id = _get_or_create_knowledge_point(q.get('knowledgePoint'), src_doc)
        cur2 = db.execute(
            "INSERT INTO questions (quiz_id, type, stem, options, correct_answer, key_points, source, knowledge_point_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (quiz_id, qtype, q.get('stem'), options, q.get('answer'), key_points, q.get('source'), kp_id),
        )
        db.commit()
        saved.append({
            'id': cur2.lastrowid,
            'type': qtype,
            'stem': q.get('stem'),
            'options': q.get('options'),
            'difficulty': q.get('difficulty'),
            'source': q.get('source'),
        })

    return jsonify({'quizId': quiz_id, 'questions': saved})


@quiz_bp.route('/<int:quiz_id>/submit', methods=['POST'])
def submit_quiz(quiz_id):
    data = request.get_json(silent=True) or {}
    answers = data.get('answers') or []

    db = get_db()
    qrows = db.execute(
        'SELECT * FROM questions WHERE quiz_id=? ORDER BY id ASC', (quiz_id,)).fetchall()
    if not qrows:
        return jsonify({'message': '测评不存在'}), 404

    answer_map = {a.get('questionId'): a.get('answer') for a in answers}

    payload = []
    for q in qrows:
        payload.append({
            'id': q['id'],
            'type': q['type'],
            'stem': q['stem'],
            'options': json.loads(q['options']) if q['options'] else None,
            'correctAnswer': q['correct_answer'],
            'keyPoints': json.loads(q['key_points']) if q['key_points'] else None,
            'userAnswer': answer_map.get(q['id'], '') or '',
        })

    user_prompt = (
        '以下是题目和学生的作答（JSON），请逐题批改：\n\n%s\n\n'
        '【评分规则】选择题、判断题：答对 1 分，答错 0 分；简答题：0 / 0.5 / 1 三档。\n'
        '【输出】只输出一个 JSON 数组，不要任何其他文字。每题字段：'
        '{"questionId": 题目id, "correctAnswer": "标准答案", "userAnswer": "学生答案", '
        '"score": 得分, "isCorrect": true/false, "reason": "简短点评"}'
    ) % json.dumps(payload, ensure_ascii=False)

    try:
        results = chat_json([
            {'role': 'system', 'content': SYSTEM_GRADER},
            {'role': 'user', 'content': user_prompt},
        ])
    except Exception as e:
        return jsonify({'message': '批改失败：%s' % e}), 500

    if not isinstance(results, list):
        return jsonify({'message': '批改结果格式异常'}), 500

    total = 0.0
    results_out = []
    for r in results:
        qid = r.get('questionId')
        score = float(r.get('score', 0) or 0)
        is_correct = 1 if r.get('isCorrect') else 0
        total += score
        db.execute(
            "INSERT INTO answers (quiz_id, question_id, user_answer, score, is_correct, reason) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (quiz_id, qid, r.get('userAnswer'), score, is_correct, r.get('reason')),
        )
        _update_mastery(qid, score)
        if is_correct == 0:
            _add_to_review(qid)
        results_out.append({
            'questionId': qid,
            'correctAnswer': r.get('correctAnswer'),
            'userAnswer': r.get('userAnswer'),
            'score': score,
            'isCorrect': bool(is_correct),
            'reason': r.get('reason'),
        })
    db.commit()

    db.execute('UPDATE quizzes SET total_score=? WHERE id=?', (total, quiz_id))
    db.commit()

    return jsonify({'quizId': quiz_id, 'totalScore': total, 'results': results_out})


@quiz_bp.route('', methods=['GET'])
def list_quizzes():
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('pageSize', 20, type=int)
    db = get_db()
    total = db.execute('SELECT COUNT(*) FROM quizzes').fetchone()[0]
    rows = db.execute(
        'SELECT id, total_score, created_at FROM quizzes ORDER BY id DESC LIMIT ? OFFSET ?',
        (page_size, (page - 1) * page_size),
    ).fetchall()
    lst = [{'id': r['id'], 'createdAt': r['created_at'], 'totalScore': r['total_score']} for r in rows]
    return jsonify({'list': lst, 'total': total})


@quiz_bp.route('/<int:quiz_id>', methods=['GET'])
def get_quiz(quiz_id):
    db = get_db()
    quiz = db.execute('SELECT * FROM quizzes WHERE id=?', (quiz_id,)).fetchone()
    if quiz is None:
        return jsonify({'message': '测评不存在'}), 404
    qrows = db.execute(
        'SELECT * FROM questions WHERE quiz_id=? ORDER BY id ASC', (quiz_id,)).fetchall()
    questions = []
    for q in qrows:
        questions.append({
            'id': q['id'],
            'type': q['type'],
            'stem': q['stem'],
            'options': json.loads(q['options']) if q['options'] else None,
        })
    return jsonify({'quizId': quiz_id, 'questions': questions, 'totalScore': quiz['total_score']})
