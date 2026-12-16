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
