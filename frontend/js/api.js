/* 请求封装：统一前缀 /api，按功能需求文档第二节列全接口 */

const API_BASE = '/api';

async function request(method, path, { body, isForm = false } = {}) {
  const options = { method, headers: {} };
  if (body !== undefined) {
    if (isForm) {
      options.body = body;
    } else {
      options.headers['Content-Type'] = 'application/json';
      options.body = JSON.stringify(body);
    }
  }
  let res;
  try {
    res = await fetch(API_BASE + path, options);
  } catch (_) {
    throw new Error('后端未连接，请确认后端服务已启动');
  }
  if (!res.ok) {
    let detail = '';
    try { detail = (await res.json()).message || ''; } catch (_) { /* 非 JSON 响应忽略 */ }
    throw new Error(detail || `${method} ${path} 失败（HTTP ${res.status}）`);
  }
  return res.json();
}

const api = {
  // 资料
  listDocuments: (page = 1, pageSize = 20) =>
    request('GET', `/documents?page=${page}&pageSize=${pageSize}`),
  uploadDocument: (formData) =>
    request('POST', '/documents/upload', { body: formData, isForm: true }),
  getDocument: (id) =>
    request('GET', `/documents/${encodeURIComponent(id)}`),
  deleteDocument: (id) =>
    request('DELETE', `/documents/${encodeURIComponent(id)}`),
  reparseDocument: (id) =>
    request('POST', `/documents/${encodeURIComponent(id)}/reparse`),
  getDocumentNote: (id) =>
    request('GET', `/documents/${encodeURIComponent(id)}/note`),
  saveDocumentNote: (id, content) =>
    request('PUT', `/documents/${encodeURIComponent(id)}/note`, { body: { content } }),

  // 聊天
  sendChat: (question, documentIds, conversationId) =>
    request('POST', '/chat', {
      body: { question, documentIds, ...(conversationId ? { conversationId } : {}) },
    }),
  listConversations: (page = 1, pageSize = 20) =>
    request('GET', `/conversations?page=${page}&pageSize=${pageSize}`),
  getMessages: (conversationId) =>
    request('GET', `/conversations/${encodeURIComponent(conversationId)}/messages`),

  // 测评（counts 为各题型数量，difficulty 为 easy/medium/hard/mixed）
  generateQuiz: (documentIds, counts, difficulty) =>
    request('POST', '/quizzes/generate', {
      body: { documentIds, counts, difficulty },
    }),
  submitQuiz: (quizId, answers) =>
    request('POST', `/quizzes/${encodeURIComponent(quizId)}/submit`, { body: { answers } }),
  getQuiz: (quizId) =>
    request('GET', `/quizzes/${encodeURIComponent(quizId)}`),
  listQuizzes: (page = 1, pageSize = 20) =>
    request('GET', `/quizzes?page=${page}&pageSize=${pageSize}`),

  // 进度
  getOverview: () => request('GET', '/progress/overview'),
  getKnowledgePoints: (status) =>
    request('GET', `/progress/knowledge-points${status ? `?status=${encodeURIComponent(status)}` : ''}`),
  getTrend: () => request('GET', '/progress/trend'),

  // 复习（错题本）
  getReviewQueue: () => request('GET', '/review/queue'),
  submitReview: (questionId, correct) =>
    request('POST', `/review/${encodeURIComponent(questionId)}/submit`, { body: { correct } }),

  // 每日一练
  getDaily: () => request('GET', '/daily'),

  // 设置（大模型配置）
  getSettings: () => request('GET', '/settings'),
  saveSettings: (cfg) => request('PUT', '/settings', { body: cfg }),

  // 周报
  generateWeeklyReport: (weekStart, weekEnd) =>
    request('POST', '/reports/weekly/generate', {
      body: { ...(weekStart ? { weekStart } : {}), ...(weekEnd ? { weekEnd } : {}) },
    }),
  listWeeklyReports: (page = 1, pageSize = 20) =>
    request('GET', `/reports/weekly?page=${page}&pageSize=${pageSize}`),
  getWeeklyReport: (id) =>
    request('GET', `/reports/weekly/${encodeURIComponent(id)}`),
};

/* 连通探测：用已有接口 /documents 判断后台是否可达，不新增后台接口 */
async function checkBackend(timeoutMs = 2000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${API_BASE}/documents`, { signal: controller.signal });
    return res.status < 500; // 有响应（含 4xx）即视为后台可达
  } catch (_) {
    return false; // 网络失败 / 超时 → 后台断开
  } finally {
    clearTimeout(timer);
  }
}
