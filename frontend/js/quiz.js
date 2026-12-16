/* 测评页：三态流程（开始 → 答题 → 结果） */

(function () {
  const STORAGE_KEY = 'study-assistant-quiz-history';
  const RING_CIRCUMFERENCE = 439.8; // 2 * PI * 70

  const quizSetup = document.getElementById('quizSetup');
  const quizScope = document.getElementById('quizScope');
  const quizCountOptions = document.getElementById('quizCountOptions');
  const startQuizBtn = document.getElementById('startQuizBtn');
  const quizTaking = document.getElementById('quizTaking');
  const quizProgressText = document.getElementById('quizProgressText');
  const quizTimer = document.getElementById('quizTimer');
  const quizQuestions = document.getElementById('quizQuestions');
  const abandonQuizBtn = document.getElementById('abandonQuizBtn');
  const submitQuizBtn = document.getElementById('submitQuizBtn');
  const quizResult = document.getElementById('quizResult');
  const scoreRingFg = document.getElementById('scoreRingFg');
  const scoreText = document.getElementById('scoreText');
  const statCorrect = document.getElementById('statCorrect');
  const statWrong = document.getElementById('statWrong');
  const statDuration = document.getElementById('statDuration');
  const quizReview = document.getElementById('quizReview');
  const quizHistoryList = document.getElementById('quizHistoryList');

  let selectedCount = 5;
  let questions = [];
  let timerInterval = null;
  let secondsElapsed = 0;
  let currentQuiz = null;

  const TYPE_LABEL = { choice: '选择', judgment: '判断', short_answer: '简答' };
  const DIFFICULTY_LABEL = { easy: '简单', medium: '中等', hard: '困难' };

  /* ---------- 工具 ---------- */
  function escapeHTML(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  function formatDuration(sec) {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
  }

  function fmtTime(str) {
    if (!str) return '—';
    const d = new Date(str);
    if (isNaN(d.getTime())) return str;
    const p = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
  }

  function show(el) { el.hidden = false; }
  function hide(el) { el.hidden = true; }

  function loadHistory() {
    try { return JSON.parse(localStorage.getItem(STORAGE_KEY)) || []; }
    catch (_) { return []; }
  }
  function saveHistory(list) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(list));
  }

  /* ---------- 第一步：设置 ---------- */
  quizCountOptions.addEventListener('click', (e) => {
    const chip = e.target.closest('.count-chip');
    if (!chip) return;
    quizCountOptions.querySelectorAll('.count-chip').forEach((c) => c.classList.remove('is-active'));
    chip.classList.add('is-active');
    selectedCount = Number(chip.dataset.count);
  });

  quizSetup.addEventListener('submit', async (e) => {
    e.preventDefault();
    startQuizBtn.disabled = true;
    startQuizBtn.textContent = '正在生成测试题…';

    const documentIds = quizScope.value ? [quizScope.value] : [];

    // 收集题型勾选
    const types = [];
    document.querySelectorAll('#quizTypeOptions input:checked').forEach((cb) => types.push(cb.value));
    if (types.length === 0) {
      alert('请至少选择一种题型');
      startQuizBtn.disabled = false;
      startQuizBtn.textContent = '开始测试';
      return;
    }
    // 总题数均匀分配到勾选的题型（余数归第一个题型）
    const perType = Math.floor(selectedCount / types.length);
    const counts = { choice: 0, judgment: 0, shortAnswer: 0 };
    types.forEach((t) => { counts[t] = perType; });
    counts[types[0]] += selectedCount - perType * types.length;
    const difficulty = document.getElementById('quizDifficulty').value;

    try {
      const res = await api.generateQuiz(documentIds, counts, difficulty);
      questions = res.questions || [];
      currentQuiz = { quizId: res.quizId, questions };
      beginTaking();
    } catch (err) {
      alert('生成测试题失败：' + (err.message || '请确认后端已启动'));
      console.error(err);
    } finally {
      startQuizBtn.disabled = false;
      startQuizBtn.textContent = '开始测试';
    }
  });

  /* ---------- 第二步：答题 ---------- */
  function beginTaking() {
    hide(quizSetup);
    show(quizTaking);
    hide(quizResult);
    secondsElapsed = 0;
    quizTimer.textContent = '用时 00:00';
    timerInterval = setInterval(() => {
      secondsElapsed++;
      quizTimer.textContent = '用时 ' + formatDuration(secondsElapsed);
    }, 1000);
    renderQuestions();
  }

  function renderQuestions() {
    quizQuestions.innerHTML = '';
    quizProgressText.textContent = `第 1 / ${questions.length} 题`;
    questions.forEach((q, i) => {
      quizQuestions.appendChild(buildQuestion(q, i));
    });
  }

  function buildQuestion(q, index) {
    const card = document.createElement('div');
    card.className = 'question-card';

    const tags = document.createElement('div');
    tags.className = 'question-card__tags';
    tags.innerHTML =
      `<span class="qtag qtag--type">${TYPE_LABEL[q.type] || q.type}</span>` +
      `<span class="qtag qtag--difficulty">${DIFFICULTY_LABEL[q.difficulty] || '中等'}</span>` +
      `<span class="qtag">第 ${index + 1} 题</span>`;
    card.appendChild(tags);

    const stem = document.createElement('div');
    stem.className = 'question-card__stem';
    stem.textContent = q.stem;
    card.appendChild(stem);

    if (q.type === 'choice' || q.type === 'judgment') {
      card.appendChild(buildChoice(q));
    } else {
      const ta = document.createElement('textarea');
      ta.className = 'input question-card__short';
      ta.placeholder = '在此输入你的答案…';
      ta.dataset.questionIndex = index;
      card.appendChild(ta);
    }

    if (q.source) {
      const src = document.createElement('div');
      src.className = 'question-card__source';
      src.textContent = '出处：' + q.source;
      card.appendChild(src);
    }
    return card;
  }

  function normalizeOptions(q) {
    // 判断题固定选项
    if (q.type === 'judgment') {
      return { A: '正确', B: '错误' };
    }
    let opts = q.options;
    // 字符串 → 尝试 JSON 解析，否则按行切
    if (typeof opts === 'string') {
      const s = opts.trim();
      if (s.startsWith('[') || s.startsWith('{')) {
        try { opts = JSON.parse(s); } catch (_) { opts = splitOptions(s); }
      } else {
        opts = splitOptions(s);
      }
    }
    // 已是对象（非数组）直接返回
    if (opts && typeof opts === 'object' && !Array.isArray(opts)) {
      return opts;
    }
    // 数组 → 对象 {A:.., B:..}
    if (Array.isArray(opts)) {
      const keys = ['A', 'B', 'C', 'D', 'E', 'F'];
      const obj = {};
      opts.forEach((v, i) => {
        let text = String(v == null ? '' : v).trim();
        text = text.replace(/^[A-F][.、:：)）]\s*/, '');  // 去掉 "A." 前缀
        obj[keys[i]] = text;
      });
      return obj;
    }
    return {};
  }

  function splitOptions(s) {
    return s.split(/[\n\r]+/).map((x) => x.trim()).filter(Boolean);
  }

  function buildChoice(q) {
    const wrap = document.createElement('div');
    wrap.className = 'question-card__options';
    const opts = normalizeOptions(q);
    Object.keys(opts).forEach((key) => {
      const el = document.createElement('div');
      el.className = 'option';
      el.dataset.value = opts[key];
      el.innerHTML = `<span class="option__key">${escapeHTML(key)}</span>${escapeHTML(opts[key])}`;
      el.addEventListener('click', () => {
        wrap.querySelectorAll('.option').forEach((o) => o.classList.remove('is-selected'));
        el.classList.add('is-selected');
      });
      wrap.appendChild(el);
    });
    return wrap;
  }

  function collectAnswers() {
    const cards = Array.from(quizQuestions.querySelectorAll('.question-card'));
    return cards.map((card, i) => {
      const q = questions[i];
      let answer;
      if (q.type === 'choice' || q.type === 'judgment') {
        const sel = card.querySelector('.option.is-selected');
        answer = sel ? (sel.dataset.value || sel.textContent.trim()) : '';
      } else {
        const ta = card.querySelector('textarea');
        answer = ta ? ta.value.trim() : '';
      }
      return { questionId: q.id, answer };
    });
  }

  abandonQuizBtn.addEventListener('click', () => {
    if (!confirm('确定放弃本次测评？进度将不会保存。')) return;
    stopTimer();
    resetToSetup();
  });

  submitQuizBtn.addEventListener('click', async () => {
    submitQuizBtn.disabled = true;
    submitQuizBtn.textContent = '正在出结果…';
    const answers = collectAnswers();
    try {
      const res = await api.submitQuiz(currentQuiz.quizId, answers);
      stopTimer();
      showResult(res);
    } catch (err) {
      alert('提交失败：' + (err.message || '请确认后端已启动'));
      console.error(err);
      submitQuizBtn.disabled = false;
      submitQuizBtn.textContent = '提交';
    }
  });

  function stopTimer() {
    if (timerInterval) { clearInterval(timerInterval); timerInterval = null; }
  }

  function resetToSetup() {
    hide(quizTaking);
    hide(quizResult);
    show(quizSetup);
    submitQuizBtn.disabled = false;
    submitQuizBtn.textContent = '提交';
  }

  /* ---------- 第三步：结果 ---------- */
  function showResult(res) {
    hide(quizTaking);
    show(quizResult);
    hide(quizSetup);

    const results = res.results || [];
    const total = results.length || 1;
    let correct = 0, wrong = 0;
    let sumScore = 0, fullScore = 0;
    results.forEach((r) => {
      const score = Number(r.score) || 0;
      sumScore += score;
      if (score >= 1) { correct++; fullScore++; }
      else if (score === 0) { wrong++; }
      else { fullScore += 0.5; }
    });

    const pct = fullScore > 0 ? Math.round((sumScore / fullScore) * 100) : 0;
    renderScoreRing(pct);
    statCorrect.textContent = correct;
    statWrong.textContent = wrong;
    statDuration.textContent = formatDuration(secondsElapsed);

    renderReview(results);
    appendHistory({ score: pct, correct, wrong, duration: secondsElapsed, time: new Date().toISOString() });
    renderHistory();
  }

  function renderScoreRing(pct) {
    scoreRingFg.style.strokeDashoffset = RING_CIRCUMFERENCE * (1 - pct / 100);
    // 数字滚动动画
    const target = pct;
    let cur = 0;
    const step = Math.max(1, Math.round(target / 40));
    const anim = setInterval(() => {
      cur += step;
      if (cur >= target) { cur = target; clearInterval(anim); }
      scoreText.textContent = cur;
    }, 25);
  }

  function renderReview(results) {
    quizReview.innerHTML = '';
    results.forEach((r, i) => {
      const q = questions[i] || {};
      const score = Number(r.score) || 0;
      const scoreLabel = q.type === 'short_answer' ? r.score : (score >= 1 ? '1' : '0');
      const verdictClass = score >= 1 ? 'review-card__row--correct' : 'review-card__row--wrong';

      const card = document.createElement('div');
      card.className = 'review-card';

      const head = document.createElement('div');
      head.className = 'review-card__head';
      head.innerHTML =
        `<span class="qtag qtag--type">${TYPE_LABEL[q.type] || ''}</span>` +
        `<span>第 ${i + 1} 题</span>` +
        `<span class="review-card__score">${scoreLabel} 分</span>`;
      card.appendChild(head);

      const body = document.createElement('div');
      body.className = 'review-card__body';
      body.hidden = true;
      body.innerHTML =
        `<div class="review-card__row"><b>题目：</b>${escapeHTML(q.stem || '')}</div>` +
        `<div class="review-card__row ${verdictClass}"><b>正确答案：</b>${escapeHTML(r.correctAnswer || '')}</div>` +
        `<div class="review-card__row"><b>你的答案：</b>${escapeHTML(r.userAnswer || '（未作答）')}</div>` +
        `<div class="review-card__row"><b>AI 点评：</b>${escapeHTML(r.reason || '')}</div>`;
      card.appendChild(body);

      head.addEventListener('click', () => { body.hidden = !body.hidden; });
      quizReview.appendChild(card);
    });
  }

  /* ---------- 历史记录 ---------- */
  function appendHistory(entry) {
    const list = loadHistory();
    list.unshift(entry);
    saveHistory(list);
  }

  function renderHistory() {
    const list = loadHistory();
    quizHistoryList.innerHTML = '';
    if (list.length === 0) {
      quizHistoryList.innerHTML = '<p class="quiz-history-item__meta">暂无历史测评</p>';
      return;
    }
    list.forEach((h) => {
      const item = document.createElement('div');
      item.className = 'quiz-history-item';
      item.innerHTML =
        `<span class="quiz-history-item__meta">${fmtTime(h.time)} · 对 ${h.correct} 错 ${h.wrong} · ${formatDuration(h.duration)}</span>` +
        `<span class="quiz-history-item__score">${h.score} 分</span>`;
      quizHistoryList.appendChild(item);
    });
  }

  /* ---------- 初始化：加载资料下拉 ---------- */
  async function loadScopeOptions() {
    try {
      const data = await api.listDocuments();
      const docs = (data && data.list) || [];
      // 清空旧的资料选项（保留第一个「全部资料」默认项）
      while (quizScope.options.length > 1) {
        quizScope.remove(1);
      }
      docs.forEach((doc) => {
        const opt = document.createElement('option');
        opt.value = doc.id;
        opt.textContent = doc.fileName;
        quizScope.appendChild(opt);
      });
    } catch (_) { /* 后端未连接：仅保留「全部资料」 */ }
  }

  document.addEventListener('documents-changed', loadScopeOptions);

  renderHistory();
  loadScopeOptions();
})();
