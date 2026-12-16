/* 报告页：生成学习周报（本周/自定义日期 + 下载 + 历史） */

(function () {
  const reportForm = document.getElementById('reportForm');
  const thisWeekBtn = document.getElementById('thisWeekBtn');
  const weekStart = document.getElementById('weekStart');
  const weekEnd = document.getElementById('weekEnd');
  const genReportBtn = document.getElementById('genReportBtn');
  const reportResult = document.getElementById('reportResult');
  const downloadReportBtn = document.getElementById('downloadReportBtn');
  const reportContent = document.getElementById('reportContent');
  const reportHistoryList = document.getElementById('reportHistoryList');

  let currentReport = null; // { range, content }

  /* ---------- 日期工具 ---------- */
  function toISO(d) {
    const p = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
  }

  function thisWeekRange() {
    const now = new Date();
    const day = now.getDay(); // 0=周日
    const diff = day === 0 ? -6 : 1 - day; // 到周一的偏移
    const monday = new Date(now);
    monday.setDate(now.getDate() + diff);
    const sunday = new Date(monday);
    sunday.setDate(monday.getDate() + 6);
    return { start: toISO(monday), end: toISO(sunday) };
  }

  function setThisWeek() {
    const { start, end } = thisWeekRange();
    weekStart.value = start;
    weekEnd.value = end;
  }

  function fmtTime(str) {
    if (!str) return '—';
    const d = new Date(str);
    if (isNaN(d.getTime())) return str;
    const p = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
  }

  /* ---------- 生成 ---------- */
  reportForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    genReportBtn.disabled = true;
    genReportBtn.textContent = '正在生成周报…';

    try {
      const res = await api.generateWeeklyReport(weekStart.value, weekEnd.value);
      const content = typeof res.content === 'string' ? res.content : JSON.stringify(res.content, null, 2);
      currentReport = {
        range: `${weekStart.value || '—'} ~ ${weekEnd.value || '—'}`,
        content,
      };
      reportContent.innerHTML = renderMarkdown(content);
      renderCharts(res.stats);
      reportResult.hidden = false;
      reportResult.scrollIntoView({ behavior: 'smooth' });
    } catch (err) {
      alert('生成周报失败：' + (err.message || '请确认后端已启动'));
      console.error(err);
    } finally {
      genReportBtn.disabled = false;
      genReportBtn.textContent = '生成周报';
    }
  });

  thisWeekBtn.addEventListener('click', setThisWeek);

  /* ---------- 下载 ---------- */
  downloadReportBtn.addEventListener('click', () => {
    if (!currentReport) return;
    const filename = `周报_${currentReport.range.replace(/[~/ ]/g, '')}.md`;
    const blob = new Blob([currentReport.content], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  });

  /* ---------- 历史报告 ---------- */
  async function renderHistory() {
    try {
      const data = await api.listWeeklyReports();
      const list = (data && data.list) || [];
      reportHistoryList.innerHTML = '';
      if (list.length === 0) {
        reportHistoryList.innerHTML = '<p class="report-history-list__empty">暂无历史报告</p>';
        return;
      }
      list.forEach((r) => {
        const item = document.createElement('div');
        item.className = 'report-history-item';
        item.innerHTML =
          `<span class="report-history-item__range">${fmtTime(r.weekStart)} ~ ${fmtTime(r.weekEnd)}</span>` +
          `<span class="report-history-item__meta">${fmtTime(r.createdAt)}</span>` +
          `<span class="report-history-item__view">查看</span>`;
        item.addEventListener('click', () => openReport(r.id));
        reportHistoryList.appendChild(item);
      });
    } catch (_) {
      reportHistoryList.innerHTML = '<p class="report-history-list__empty">后端未连接</p>';
    }
  }

  async function openReport(id) {
    try {
      const r = await api.getWeeklyReport(id);
      const content = typeof r.content === 'string' ? r.content : JSON.stringify(r.content, null, 2);
      currentReport = { range: `${fmtTime(r.weekStart)} ~ ${fmtTime(r.weekEnd)}`, content };
      reportContent.innerHTML = renderMarkdown(content);
      reportResult.hidden = false;
      reportResult.scrollIntoView({ behavior: 'smooth' });
    } catch (err) {
      alert('打开报告失败。');
      console.error(err);
    }
  }

  /* ---------- 图表 ---------- */
  function renderCharts(stats) {
    const box = document.getElementById('reportCharts');
    if (!box) return;
    box.innerHTML = '';
    if (!stats) return;

    const trend = stats.trend || [];
    if (trend.length >= 2) box.appendChild(buildTrendChart(trend));
    if (stats.mastery) box.appendChild(buildMasteryChart(stats.mastery));
  }

  function buildTrendChart(trend) {
    const wrap = document.createElement('div');
    wrap.className = 'report-chart';
    const title = document.createElement('h3');
    title.className = 'report-chart__title';
    title.textContent = '成绩趋势';
    wrap.appendChild(title);

    const w = 360, h = 160, pl = 30, pr = 10, pt = 10, pb = 25;
    const scores = trend.map((t) => Number(t.score) || 0);
    const maxScore = Math.max.apply(null, scores.concat([1]));
    const n = trend.length;
    const x = (i) => pl + (w - pl - pr) * (n === 1 ? 0.5 : i / (n - 1));
    const y = (s) => pt + (h - pt - pb) * (1 - s / maxScore);

    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
    svg.setAttribute('width', '100%');
    svg.setAttribute('height', String(h));

    const pts = trend.map((t, i) => `${x(i)},${y(Number(t.score) || 0)}`).join(' ');
    const poly = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
    poly.setAttribute('points', pts);
    poly.setAttribute('fill', 'none');
    poly.setAttribute('stroke', 'var(--gold, #d4af37)');
    poly.setAttribute('stroke-width', '2');
    svg.appendChild(poly);

    trend.forEach((t, i) => {
      const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      c.setAttribute('cx', String(x(i)));
      c.setAttribute('cy', String(y(Number(t.score) || 0)));
      c.setAttribute('r', '3');
      c.setAttribute('fill', 'var(--gold, #d4af37)');
      svg.appendChild(c);
    });

    wrap.appendChild(svg);
    return wrap;
  }

  function buildMasteryChart(mastery) {
    const wrap = document.createElement('div');
    wrap.className = 'report-chart';
    const title = document.createElement('h3');
    title.className = 'report-chart__title';
    title.textContent = '知识点掌握分布';
    wrap.appendChild(title);

    const items = [
      ['已掌握', mastery.mastered, 'var(--gold, #d4af37)'],
      ['学习中', mastery.learning, '#6a9955'],
      ['未测', mastery.unseen, 'var(--text-muted, #888)'],
    ];
    const maxVal = Math.max.apply(null, items.map((i) => i[1]).concat([1]));

    items.forEach(([label, val, color]) => {
      const row = document.createElement('div');
      row.className = 'report-bar-row';
      const lab = document.createElement('span');
      lab.className = 'report-bar-label';
      lab.textContent = label;
      row.appendChild(lab);
      const track = document.createElement('div');
      track.className = 'report-bar-track';
      const bar = document.createElement('div');
      bar.className = 'report-bar-fill';
      bar.style.width = ((val / maxVal) * 100) + '%';
      bar.style.background = color;
      track.appendChild(bar);
      row.appendChild(track);
      const num = document.createElement('span');
      num.className = 'report-bar-num';
      num.textContent = val;
      row.appendChild(num);
      wrap.appendChild(row);
    });
    return wrap;
  }

  /* ---------- Markdown 渲染 ---------- */
  function escapeHTML(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  function renderMarkdown(text) {
    let html = escapeHTML(text);
    html = html.replace(/`([^`]+)`/g, '<code>$1</code>');
    html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');

    const lines = html.split('\n');
    const out = [];
    let inCode = false;
    let listType = null;

    function closeList() {
      if (listType) { out.push('</' + listType + '>'); listType = null; }
    }

    for (const line of lines) {
      if (/^```/.test(line)) {
        if (inCode) { out.push('</code></pre>'); inCode = false; }
        else { closeList(); out.push('<pre><code>'); inCode = true; }
        continue;
      }
      if (inCode) { out.push(line); continue; }

      const h = line.match(/^(#{1,3})\s+(.*)/);
      if (h) { closeList(); out.push(`<h${h[1].length}>${h[2]}</h${h[1].length}>`); continue; }

      const q = line.match(/^>\s?(.*)/);
      if (q) { closeList(); out.push(`<blockquote>${q[1]}</blockquote>`); continue; }

      const ul = line.match(/^\s*[-*]\s+(.*)/);
      if (ul) { if (listType !== 'ul') { closeList(); out.push('<ul>'); listType = 'ul'; } out.push(`<li>${ul[1]}</li>`); continue; }

      const ol = line.match(/^\s*\d+\.\s+(.*)/);
      if (ol) { if (listType !== 'ol') { closeList(); out.push('<ol>'); listType = 'ol'; } out.push(`<li>${ol[1]}</li>`); continue; }

      closeList();
      if (line.trim() === '') { out.push(''); continue; }
      out.push(`<p>${line}</p>`);
    }
    closeList();
    if (inCode) out.push('</code></pre>');
    return out.join('\n');
  }

  /* ---------- 初始化 ---------- */
  setThisWeek();
  renderHistory();
})();
