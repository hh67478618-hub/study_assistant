/* 学习页：聊天交互（UI + 交互骨架，后端未接时不返回模拟内容） */

(function () {
  const STORAGE_KEY = 'study-assistant-conversations';

  const chatScope = document.getElementById('chatScope');
  const newChatBtn = document.getElementById('newChatBtn');
  const messagesEl = document.getElementById('chatMessages');
  const chatForm = document.getElementById('chatForm');
  const chatInput = document.getElementById('chatInput');
  const sendBtn = document.getElementById('sendBtn');
  const stopBtn = document.getElementById('stopBtn');
  const historyList = document.getElementById('historyList');

  let currentConversationId = null;
  let conversations = loadConversations();
  let currentController = null; // 用于中止流式请求

  /* ---------- 历史对话存储 ---------- */
  function loadConversations() {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY)) || [];
    } catch (_) {
      return [];
    }
  }

  function saveConversations() {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(conversations));
  }

  function newConversation() {
    const id = Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
    const conv = { id, title: '新对话', messages: [] };
    conversations.unshift(conv);
    currentConversationId = id;
    saveConversations();
    renderHistory();
    renderMessages();
  }

  function getConversation(id) {
    return conversations.find((c) => c.id === id);
  }

  /* ---------- 渲染 ---------- */
  function renderHistory() {
    historyList.innerHTML = '';
    conversations.forEach((conv) => {
      const item = document.createElement('li');
      item.className = 'history-item' + (conv.id === currentConversationId ? ' is-active' : '');
      item.textContent = conv.title;
      item.title = conv.title;
      item.addEventListener('click', () => {
        currentConversationId = conv.id;
        renderHistory();
        renderMessages();
      });
      historyList.appendChild(item);
    });
  }

  function renderMessages() {
    const conv = getConversation(currentConversationId);
    if (!conv || conv.messages.length === 0) {
      messagesEl.innerHTML = emptyStateHTML();
      return;
    }
    messagesEl.innerHTML = '';
    conv.messages.forEach((msg) => messagesEl.appendChild(buildMessage(msg)));
    scrollToBottom();
  }

  function emptyStateHTML() {
    return `
      <div class="chat__empty">
        <svg class="chat__empty-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
          <path d="M21 12a9 9 0 1 1-9-9" stroke-linecap="round"/>
          <path d="M21 3l-9 9" stroke-linecap="round"/>
        </svg>
        <p>选择一份资料开始提问，或直接开启普通对话</p>
      </div>`;
  }

  function buildMessage(msg) {
    const wrap = document.createElement('div');
    wrap.className = 'message message--' + (msg.role === 'user' ? 'user' : 'assistant');

    const content = document.createElement('div');
    content.className = 'message__content';
    if (msg.role === 'assistant') {
      const parsed = extractFollowup(msg.content);
      content.innerHTML = renderMarkdown(parsed.content);
      wrap.appendChild(content);
      if (parsed.followup) {
        wrap.appendChild(buildFollowup(parsed.followup));
      }
    } else {
      content.innerHTML = escapeHTML(msg.content);
      wrap.appendChild(content);
    }

    if (msg.role === 'assistant' && msg.sources && msg.sources.length) {
      wrap.appendChild(buildSources(msg.sources));
    }
    return wrap;
  }

  function extractFollowup(content) {
    const m = (content || '').match(/追问建议[：:]\s*(.+)/);
    if (m) {
      return { followup: m[1].trim(), content: content.replace(m[0], '').trim() };
    }
    return { followup: null, content: content || '' };
  }

  function buildFollowup(text) {
    const box = document.createElement('div');
    box.className = 'message__followup';
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'btn btn--sm';
    btn.textContent = '追问：' + text;
    btn.addEventListener('click', () => {
      chatInput.value = text;
      autoResize();
      handleSend();
    });
    box.appendChild(btn);
    return box;
  }

  function buildSources(sources) {
    const box = document.createElement('div');
    box.className = 'message__sources';

    const toggle = document.createElement('button');
    toggle.type = 'button';
    toggle.className = 'message__sources-toggle';
    toggle.innerHTML = '<span class="message__sources-arrow">▶</span> 引用资料';
    toggle.addEventListener('click', () => {
      box.classList.toggle('is-open');
      body.hidden = !body.hidden;
    });

    const body = document.createElement('div');
    body.className = 'message__sources-body';
    body.hidden = true;
    sources.forEach((s) => {
      const item = document.createElement('div');
      item.className = 'source-item';
      item.innerHTML = `<span class="source-item__doc">${escapeHTML(s.documentName || s.documentId || '')}</span>`;
      if (s.location) {
        const loc = document.createElement('span');
        loc.className = 'source-item__loc';
        loc.textContent = ' · ' + s.location;
        item.appendChild(loc);
      }
      body.appendChild(item);
    });

    box.appendChild(toggle);
    box.appendChild(body);
    return box;
  }

  /* ---------- 发送 ---------- */
  function setStreaming(on) {
    chatInput.disabled = on;
    sendBtn.hidden = on;
    stopBtn.hidden = !on;
  }

  function appendUserMessage(text) {
    const conv = getConversation(currentConversationId);
    conv.messages.push({ role: 'user', content: text, sources: [] });
    if (conv.title === '新对话') conv.title = text.slice(0, 20);
    saveConversations();
    renderHistory();
    renderMessages();
  }

  async function handleSend() {
    const text = chatInput.value.trim();
    if (!text || chatInput.disabled) return;
    if (!currentConversationId) newConversation();

    appendUserMessage(text);
    chatInput.value = '';
    autoResize();
    setStreaming(true);

    const documentIds = chatScope.value ? [chatScope.value] : [];
    await streamChat(text, documentIds, currentConversationId);
  }

  async function streamChat(question, documentIds, conversationId) {
    const conv = getConversation(conversationId);
    const assistantMsg = { role: 'assistant', content: '', sources: [] };
    conv.messages.push(assistantMsg);
    saveConversations();
    renderMessages();

    // 定位当前流式消息的正文元素
    const msgEl = messagesEl.querySelector('.message--assistant:last-child .message__content');

    const controller = new AbortController();
    currentController = controller;

    try {
      const res = await fetch('/api/chat/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, documentIds, conversationId }),
        signal: controller.signal,
      });
      if (!res.ok) {
        let detail = '';
        try { detail = (await res.json()).message || ''; } catch (_) { /* 忽略 */ }
        throw new Error(detail || '请求失败');
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let fullText = '';
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let idx;
        while ((idx = buffer.indexOf('\n\n')) !== -1) {
          const eventStr = buffer.slice(0, idx);
          buffer = buffer.slice(idx + 2);
          for (const line of eventStr.split('\n')) {
            if (!line.startsWith('data: ')) continue;
            let data;
            try { data = JSON.parse(line.slice(6)); } catch (_) { continue; }
            if (data.sources) {
              assistantMsg.sources = data.sources;
            } else if (data.delta) {
              fullText += data.delta;
              assistantMsg.content = fullText;
              if (msgEl) msgEl.innerHTML = renderMarkdown(fullText);
            } else if (data.error) {
              assistantMsg.content = '（' + data.error + '）';
              if (msgEl) msgEl.textContent = assistantMsg.content;
            }
          }
        }
        scrollToBottom();
      }
    } catch (err) {
      if (err.name === 'AbortError') {
        if (!assistantMsg.content) assistantMsg.content = '（已停止生成）';
      } else {
        assistantMsg.content = '（' + (err.message || '生成失败') + '）';
        console.error(err);
      }
    } finally {
      currentController = null;
      setStreaming(false);
      saveConversations();
      renderMessages();
    }
  }

  /* ---------- 输入框：回车发送 / Shift+回车换行 / 自适应高度 ---------- */
  function autoResize() {
    chatInput.style.height = 'auto';
    chatInput.style.height = Math.min(chatInput.scrollHeight, 160) + 'px';
  }

  chatInput.addEventListener('input', autoResize);

  chatInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  });

  chatForm.addEventListener('submit', (e) => {
    e.preventDefault();
    handleSend();
  });

  newChatBtn.addEventListener('click', newConversation);

  stopBtn.addEventListener('click', () => {
    if (currentController) currentController.abort();
  });

  /* ---------- 加载下拉框选项 ---------- */
  async function loadScopeOptions() {
    try {
      const data = await api.listDocuments();
      const docs = (data && data.list) || [];
      // 清空旧的资料选项（保留第一个「普通对话」默认项）
      while (chatScope.options.length > 1) {
        chatScope.remove(1);
      }
      docs.forEach((doc) => {
        const opt = document.createElement('option');
        opt.value = doc.id;
        opt.textContent = doc.fileName;
        chatScope.appendChild(opt);
      });
    } catch (_) {
      // 后端未连接：仅保留「普通对话」默认项
    }
  }

  document.addEventListener('documents-changed', loadScopeOptions);

  function scrollToBottom() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  /* ---------- 轻量 Markdown 渲染（标题/列表/代码块/表格/引用） ---------- */
  function renderMarkdown(text) {
    let html = escapeHTML(text);

    // 行内代码 `` `code` ``
    html = html.replace(/`([^`]+)`/g, '<code>$1</code>');

    const lines = html.split('\n');
    const out = [];
    let inCode = false;
    let listType = null;

    function closeList() {
      if (listType) { out.push('</' + listType + '>'); listType = null; }
    }

    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      const codeMatch = line.match(/^```/);
      if (codeMatch) {
        if (inCode) { out.push('</code></pre>'); inCode = false; }
        else { closeList(); out.push('<pre><code>'); inCode = true; }
        continue;
      }
      if (inCode) { out.push(line); continue; }

      const h = line.match(/^(#{1,3})\s+(.*)/);
      if (h) { closeList(); out.push(`<h${h[1].length}>${h[2]}</h${h[1].length}>`); continue; }

      const ul = line.match(/^\s*[-*]\s+(.*)/);
      if (ul) {
        if (listType !== 'ul') { closeList(); out.push('<ul>'); listType = 'ul'; }
        out.push(`<li>${ul[1]}</li>`);
        continue;
      }
      const ol = line.match(/^\s*\d+\.\s+(.*)/);
      if (ol) {
        if (listType !== 'ol') { closeList(); out.push('<ol>'); listType = 'ol'; }
        out.push(`<li>${ol[1]}</li>`);
        continue;
      }

      closeList();
      if (line.trim() === '') { out.push(''); continue; }
      out.push(`<p>${line}</p>`);
    }
    closeList();
    if (inCode) out.push('</code></pre>');

    return out.join('\n');
  }

  function escapeHTML(s) {
    return s
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
  }

  /* ---------- 每日一练 + streak ---------- */
  const STREAK_KEY = 'study-assistant-streak';

  function updateStreak() {
    const today = new Date();
    const p = (n) => String(n).padStart(2, '0');
    const dateStr = `${today.getFullYear()}-${p(today.getMonth() + 1)}-${p(today.getDate())}`;
    let streak = { date: '', count: 0 };
    try { streak = JSON.parse(localStorage.getItem(STREAK_KEY)) || streak; } catch (_) { /* 忽略 */ }
    if (streak.date !== dateStr) {
      const yesterday = new Date(today);
      yesterday.setDate(today.getDate() - 1);
      const yStr = `${yesterday.getFullYear()}-${p(yesterday.getMonth() + 1)}-${p(yesterday.getDate())}`;
      streak.count = (streak.date === yStr) ? streak.count + 1 : 1;
      streak.date = dateStr;
      localStorage.setItem(STREAK_KEY, JSON.stringify(streak));
    }
    return streak.count;
  }

  async function loadDaily() {
    const days = updateStreak();
    const streakEl = document.getElementById('streakDays');
    const dueEl = document.getElementById('dailyDue');
    if (streakEl) streakEl.textContent = days;
    try {
      const data = await api.getDaily();
      if (dueEl) dueEl.textContent = (data && data.dueCount) || 0;
    } catch (_) { /* 后端未连接 */ }
  }

  const dailyBtn = document.getElementById('dailyBtn');
  if (dailyBtn) {
    dailyBtn.addEventListener('click', () => { location.hash = '#progress'; });
  }

  /* ---------- 初始化 ---------- */
  if (conversations.length === 0) newConversation();
  else {
    currentConversationId = conversations[0].id;
    renderHistory();
    renderMessages();
  }
  loadScopeOptions();
  loadDaily();
})();
