/* 应用入口：# 锚点路由 + 页面切换 + 后台状态点 */

const VALID_ROUTES = ['learn', 'library', 'quiz', 'progress', 'report'];
const DEFAULT_ROUTE = 'learn';

const pages = Array.from(document.querySelectorAll('.page'));
const tabs = Array.from(document.querySelectorAll('.tab'));
const statusDot = document.getElementById('statusDot');

function currentRoute() {
  const raw = (location.hash || '').replace(/^#\/?/, '');
  return VALID_ROUTES.includes(raw) ? raw : DEFAULT_ROUTE;
}

function renderRoute() {
  const route = currentRoute();
  pages.forEach((page) => { page.hidden = page.dataset.page !== route; });
  tabs.forEach((tab) => { tab.classList.toggle('is-active', tab.dataset.route === route); });
}

function setBackendStatus(online) {
  statusDot.classList.toggle('is-online', online);
  statusDot.classList.toggle('is-offline', !online);
  statusDot.setAttribute('aria-label', `后台连接状态：${online ? '已连接' : '未连接'}`);
}

async function refreshBackendStatus() {
  const online = await checkBackend();
  setBackendStatus(online);
}

window.addEventListener('hashchange', renderRoute);
renderRoute();
setBackendStatus(false);
refreshBackendStatus();
setInterval(refreshBackendStatus, 5000);

/* ---------- 设置弹窗 ---------- */
const settingsBtn = document.getElementById('settingsBtn');
const settingsModal = document.getElementById('settingsModal');
const setBaseUrl = document.getElementById('setBaseUrl');
const setApiKey = document.getElementById('setApiKey');
const setModel = document.getElementById('setModel');

function openSettings() {
  settingsModal.hidden = false;
  api.getSettings().then((s) => {
    setBaseUrl.value = (s && s.baseUrl) || '';
    setModel.value = (s && s.model) || '';
    setApiKey.value = '';
    setApiKey.placeholder = (s && s.configured)
      ? '已配置 ' + (s.apiKeyMasked || '') + '，留空则不修改'
      : 'sk-...';
  }).catch(() => { /* 后端未连接，弹窗仍可打开但无法加载 */ });
}

function closeSettings() {
  settingsModal.hidden = true;
}

settingsBtn.addEventListener('click', openSettings);
document.getElementById('cancelSettingsBtn').addEventListener('click', closeSettings);
settingsModal.querySelector('.modal__overlay').addEventListener('click', closeSettings);

document.getElementById('saveSettingsBtn').addEventListener('click', async (e) => {
  const btn = e.currentTarget;
  btn.disabled = true;
  try {
    await api.saveSettings({
      baseUrl: setBaseUrl.value.trim(),
      apiKey: setApiKey.value.trim(),
      model: setModel.value.trim(),
    });
    closeSettings();
    alert('配置已保存并立即生效');
  } catch (err) {
    alert('保存失败：' + (err.message || '请检查输入'));
  } finally {
    btn.disabled = false;
  }
});
