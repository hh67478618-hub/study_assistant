/* 资料库页：资料管理（上传 / 列表 / 删除 / 重试） */

(function () {
  const ACCEPTED_EXT = ['.pdf', '.pptx', '.docx', '.md', '.markdown', '.txt'];

  const uploadZone = document.getElementById('uploadZone');
  const fileInput = document.getElementById('fileInput');
  const tableBody = document.getElementById('documentTableBody');

  /* ---------- 格式与大小 ---------- */
  function extOf(name) {
    const i = name.lastIndexOf('.');
    return i === -1 ? '' : name.slice(i).toLowerCase();
  }

  function formatSize(bytes) {
    if (bytes == null) return '—';
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / 1024 / 1024).toFixed(1) + ' MB';
  }

  function formatTime(str) {
    if (!str) return '—';
    const d = new Date(str);
    if (isNaN(d.getTime())) return str;
    const p = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
  }

  /* ---------- 提示 ---------- */
  function toast(message, type) {
    const el = document.createElement('div');
    el.className = 'toast toast--' + (type || 'success');
    el.textContent = message;
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 2500);
  }

  /* ---------- 上传 ---------- */
  async function uploadFile(file) {
    if (!ACCEPTED_EXT.includes(extOf(file.name))) {
      toast(`「${file.name}」格式不支持`, 'error');
      return;
    }
    const fd = new FormData();
    fd.append('file', file);
    try {
      await api.uploadDocument(fd);
      toast(`「${file.name}」上传成功`, 'success');
      document.dispatchEvent(new CustomEvent('documents-changed'));
    } catch (err) {
      toast(`「${file.name}」上传失败`, 'error');
      console.error(err);
    }
    loadList();
  }

  async function handleFiles(files) {
    for (const file of files) {
      await uploadFile(file);
    }
  }

  fileInput.addEventListener('change', () => {
    handleFiles(Array.from(fileInput.files));
    fileInput.value = '';
  });

  uploadZone.addEventListener('click', () => fileInput.click());

  uploadZone.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fileInput.click(); }
  });

  ['dragenter', 'dragover'].forEach((type) => {
    uploadZone.addEventListener(type, (e) => {
      e.preventDefault();
      uploadZone.classList.add('is-dragover');
    });
  });
  ['dragleave', 'drop'].forEach((type) => {
    uploadZone.addEventListener(type, (e) => {
      e.preventDefault();
      uploadZone.classList.remove('is-dragover');
    });
  });
  uploadZone.addEventListener('drop', (e) => {
    handleFiles(Array.from(e.dataTransfer.files));
  });

  /* ---------- 列表渲染 ---------- */
  function statusBadge(status) {
    const map = {
      pending: ['解析中', 'badge'],
      parsing: ['解析中', 'badge'],
      success: ['完成', 'badge badge--success'],
      failed: ['失败', 'badge badge--error'],
    };
    const [label, cls] = map[status] || [status, 'badge'];
    return `<span class="${cls}">${label}</span>`;
  }

  function renderList(docs) {
    tableBody.innerHTML = '';
    docs.forEach((doc) => {
      const tr = document.createElement('tr');
      tr.innerHTML = `
        <td class="td-name" title="${escapeHTML(doc.fileName)}">${escapeHTML(doc.fileName)}</td>
        <td>${escapeHTML(doc.fileType || '—')}</td>
        <td>${formatSize(doc.size)}</td>
        <td>${statusBadge(doc.parseStatus)}</td>
        <td>${formatTime(doc.uploadTime)}</td>
        <td class="td-actions"></td>`;
      const actions = tr.querySelector('.td-actions');
      if (doc.parseStatus === 'failed') {
        const retry = document.createElement('button');
        retry.type = 'button';
        retry.className = 'btn btn--sm';
        retry.textContent = '重试';
        retry.addEventListener('click', () => retryUpload(doc));
        actions.appendChild(retry);
      }
      const del = document.createElement('button');
      del.type = 'button';
      del.className = 'btn btn--sm btn--danger';
      del.textContent = '删除';
      del.addEventListener('click', () => removeDocument(doc));
      actions.appendChild(del);
      tableBody.appendChild(tr);
    });
  }

  async function loadList() {
    try {
      const data = await api.listDocuments();
      renderList((data && data.list) || []);
    } catch (err) {
      renderList([]);
      console.error(err);
    }
  }

  /* ---------- 删除 / 重试 ---------- */
  async function removeDocument(doc) {
    if (!confirm(`确定删除「${doc.fileName}」？`)) return;
    try {
      await api.deleteDocument(doc.id);
      toast('删除成功', 'success');
      document.dispatchEvent(new CustomEvent('documents-changed'));
    } catch (err) {
      toast('删除失败', 'error');
      console.error(err);
    }
    loadList();
  }

  async function retryUpload(doc) {
    try {
      await api.reparseDocument(doc.id);
      toast(`已重新解析「${doc.fileName}」`, 'success');
    } catch (err) {
      toast('重试失败', 'error');
      console.error(err);
    }
    loadList();
  }

  function escapeHTML(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  loadList();
})();
