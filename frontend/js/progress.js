/* 进度页：学习情况总览（统计卡片 + 雷达图 + 知识点列表 + 笔记 + 薄弱点） */

(function () {
  const statDocs = document.getElementById('statDocs');
  const statMastered = document.getElementById('statMastered');
  const statQuizzes = document.getElementById('statQuizzes');
  const statAvg = document.getElementById('statAvg');
  const statWeak = document.getElementById('statWeak');
  const radarChart = document.getElementById('radarChart');
  const knowledgeList = document.getElementById('knowledgeList');
  const documentNotes = document.getElementById('documentNotes');
  const weakList = document.getElementById('weakList');

  /* ---------- 工具 ---------- */
  function escapeHTML(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  /* 掌握度：后端返回三态（unseen/learning/mastered）+ 连续分（0-100） */
  function masteryValue(p) {
    if (p.status === 'unseen') return 0;
    const s = Number(p.score);
    return (s == null || isNaN(s)) ? 0 : Math.round(s);
  }

  function statusLabel(p) {
    if (p.status === 'unseen') return ['未测', 'level-tag'];
    if (p.status === 'mastered') return ['已掌握', 'level-tag level-tag--high'];
    return ['学习中', 'level-tag level-tag--low'];
  }

  /* ---------- 渲染 ---------- */
  async function init() {
    let overview = null;
    let points = [];
    try {
      const [o, kp] = await Promise.all([
        api.getOverview(),
        api.getKnowledgePoints(),
      ]);
      overview = o;
      points = (kp && kp.list) || [];
    } catch (_) {
      /* 后端未连接：用空数据渲染占位 */
    }

    renderStats(overview);
    renderKnowledge(points);
    renderRadar(points);
    renderWeak(points);
    renderDocumentNotes();
    renderReview();
  }

  function renderStats(overview) {
    const o = overview || {};
    statDocs.textContent = o.documentCount != null ? o.documentCount : '—';
    statMastered.textContent = o.masteredCount != null ? o.masteredCount : '—';
    statQuizzes.textContent = o.quizCount != null ? o.quizCount : '—';
    statAvg.textContent = o.averageScore != null ? o.averageScore : '—';
    statWeak.textContent = o.unmasteredCount != null ? o.unmasteredCount : '—';
  }

  function renderKnowledge(points) {
    knowledgeList.innerHTML = '';
    if (points.length === 0) {
      knowledgeList.innerHTML = '<p class="weak-list__empty">暂无知识点数据</p>';
      return;
    }
    points.forEach((p) => {
      const value = masteryValue(p);
      const [label, cls] = statusLabel(p);

      const item = document.createElement('div');
      item.className = 'knowledge-item';

      const head = document.createElement('div');
      head.className = 'knowledge-item__head';
      head.innerHTML =
        `<span class="knowledge-item__name">${escapeHTML(p.name)}</span>` +
        `<span class="${cls}">${label}</span>`;

      const bar = document.createElement('div');
      bar.className = 'progress-bar';
      const fill = document.createElement('div');
      fill.className = 'progress-bar__fill' + (value < 40 ? ' progress-bar__fill--low' : '');
      fill.style.width = value + '%';
      bar.appendChild(fill);

      item.appendChild(head);
      item.appendChild(bar);
      knowledgeList.appendChild(item);
    });
  }

  /* ---------- 雷达图（SVG，最多 8 轴，超出取前 8） ---------- */
  function renderRadar(points) {
    const cx = 150, cy = 150, R = 100;
    const labels = points.slice(0, 8);
    radarChart.innerHTML = '';

    if (labels.length === 0) {
      radarChart.innerHTML = '<text x="150" y="150" fill="var(--text-muted)" text-anchor="middle" font-size="13">暂无知识点数据</text>';
      return;
    }

    const n = labels.length;
    const angleFor = (i) => (Math.PI * 2 * i) / n - Math.PI / 2;
    const pointAt = (i, r) => [cx + r * Math.cos(angleFor(i)), cy + r * Math.sin(angleFor(i))];

    // 背景网格（3 层）
    [0.33, 0.66, 1].forEach((scale) => {
      const poly = [];
      for (let i = 0; i < n; i++) {
        const [x, y] = pointAt(i, R * scale);
        poly.push(`${x},${y}`);
      }
      const el = document.createElementNS('http://www.w3.org/2000/svg', 'polygon');
      el.setAttribute('points', poly.join(' '));
      el.setAttribute('fill', 'none');
      el.setAttribute('stroke', 'var(--border)');
      el.setAttribute('stroke-width', '1');
      radarChart.appendChild(el);
    });

    // 轴线 + 标签
    for (let i = 0; i < n; i++) {
      const [x, y] = pointAt(i, R);
      const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
      line.setAttribute('x1', cx); line.setAttribute('y1', cy);
      line.setAttribute('x2', x); line.setAttribute('y2', y);
      line.setAttribute('stroke', 'var(--border)');
      line.setAttribute('stroke-width', '1');
      radarChart.appendChild(line);

      const [lx, ly] = pointAt(i, R + 22);
      const text = document.createElementNS('http://www.w3.org/2000/svg', 'text');
      text.setAttribute('x', lx); text.setAttribute('y', ly);
      text.setAttribute('fill', 'var(--text-muted)');
      text.setAttribute('font-size', '11');
      text.setAttribute('text-anchor', 'middle');
      text.setAttribute('dominant-baseline', 'middle');
      text.textContent = labels[i].name;
      radarChart.appendChild(text);
    }

    // 数据多边形
    const dataPoly = [];
    for (let i = 0; i < n; i++) {
      const value = masteryValue(labels[i]);
      const [x, y] = pointAt(i, R * value / 100);
      dataPoly.push(`${x},${y}`);
    }
    const poly = document.createElementNS('http://www.w3.org/2000/svg', 'polygon');
    poly.setAttribute('points', dataPoly.join(' '));
    poly.setAttribute('fill', 'rgba(212, 175, 55, .2)');
    poly.setAttribute('stroke', 'var(--gold)');
    poly.setAttribute('stroke-width', '2');
    radarChart.appendChild(poly);
  }

  /* ---------- 薄弱点 ---------- */
  function renderWeak(points) {
    weakList.innerHTML = '';
    const weak = points.filter((p) => p.status === 'learning');
    if (weak.length === 0) {
      weakList.innerHTML = '<p class="weak-list__empty">暂无薄弱知识点</p>';
      return;
    }
    weak.forEach((p) => {
      const tag = document.createElement('span');
      tag.className = 'weak-tag';
      tag.textContent = p.name;
      weakList.appendChild(tag);
    });
  }

  /* ---------- 今日复习（错题本） ---------- */
  async function renderReview() {
    const box = document.getElementById('reviewList');
    if (!box) return;
    let list = [];
    try {
      const data = await api.getReviewQueue();
      list = (data && data.list) || [];
    } catch (_) {
      box.innerHTML = '<p class="weak-list__empty">后端未连接</p>';
      return;
    }
    box.innerHTML = '';
    if (list.length === 0) {
      box.innerHTML = '<p class="weak-list__empty">暂无到期复习的错题</p>';
      return;
    }
    list.forEach((q) => box.appendChild(buildReviewItem(q)));
  }

  function buildReviewItem(q) {
    const item = document.createElement('div');
    item.className = 'review-item';
    const typeLabel = { choice: '选择', judgment: '判断', short_answer: '简答' }[q.type] || q.type;
    item.innerHTML =
      `<div class="review-item__stem">${escapeHTML(q.stem)}</div>` +
      `<div class="review-item__meta">${typeLabel}${q.source ? ' · ' + escapeHTML(q.source) : ''}</div>` +
      `<div class="review-item__actions">` +
      `<button class="btn btn--sm btn--danger" type="button">我答错了</button>` +
      `<button class="btn btn--sm" type="button">我答对了</button>` +
      `</div>`;
    item.querySelector('.btn--danger').addEventListener('click', () => submitReview(q.questionId, false));
    item.querySelector('.btn--sm:not(.btn--danger)').addEventListener('click', () => submitReview(q.questionId, true));
    return item;
  }

  async function submitReview(questionId, correct) {
    try {
      await api.submitReview(questionId, correct);
      renderReview();
    } catch (err) {
      alert('提交失败：' + (err.message || '请确认后端已启动'));
    }
  }

  /* ---------- 资料笔记（本地自动保存 + 缩略滑块） ---------- */
  async function renderDocumentNotes() {
    let docs = [];
    try {
      const data = await api.listDocuments();
      docs = (data && data.list) || [];
    } catch (_) { /* 后端未连接 */ }

    documentNotes.innerHTML = '';
    if (docs.length === 0) {
      documentNotes.innerHTML = '<p class="weak-list__empty">暂无资料</p>';
      return;
    }

    for (const doc of docs) {
      let initial = '';
      try {
        const note = await api.getDocumentNote(doc.id);
        initial = (note && note.content) || '';
      } catch (_) { /* 忽略：无笔记则空 */ }
      documentNotes.appendChild(buildNote(doc, initial));
    }
  }

  function buildNote(doc, initial) {
    const box = document.createElement('div');
    box.className = 'doc-note';

    const head = document.createElement('div');
    head.className = 'doc-note__head';
    head.innerHTML =
      `<span class="doc-note__title">${escapeHTML(doc.fileName)}</span>` +
      `<span class="doc-note__status">自动保存</span>`;

    const ta = document.createElement('textarea');
    ta.className = 'doc-note__textarea';
    ta.rows = 3;
    ta.value = initial;

    let saveTimer = null;
    const save = async () => {
      try {
        await api.saveDocumentNote(doc.id, ta.value);
        head.querySelector('.doc-note__status').textContent = '已保存';
      } catch (_) {
        head.querySelector('.doc-note__status').textContent = '保存失败';
      }
    };
    ta.addEventListener('input', () => {
      head.querySelector('.doc-note__status').textContent = '保存中…';
      clearTimeout(saveTimer);
      saveTimer = setTimeout(save, 800);
    });

    // 缩略滑块
    const slider = document.createElement('div');
    slider.className = 'doc-note__slider';
    const range = document.createElement('input');
    range.type = 'range';
    range.min = 2;
    range.max = 12;
    range.value = 3;
    const val = document.createElement('span');
    val.className = 'doc-note__slider-val';
    val.textContent = '3 行';
    range.addEventListener('input', () => {
      ta.rows = Number(range.value);
      val.textContent = range.value + ' 行';
    });
    slider.appendChild(range);
    slider.appendChild(val);

    box.appendChild(head);
    box.appendChild(ta);
    box.appendChild(slider);
    return box;
  }

  /* ---------- 统计卡片点击跳转 ---------- */
  document.querySelectorAll('#progressStats .stat-card').forEach((card) => {
    card.addEventListener('click', () => {
      if (card.dataset.route) {
        location.hash = '#' + card.dataset.route;
      } else if (card.dataset.scroll) {
        const el = document.getElementById(card.dataset.scroll);
        if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
  });

  init();
})();
