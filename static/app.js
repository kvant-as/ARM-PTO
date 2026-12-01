/* ============================================================
   Общий JS: AJAX-хелперы, уведомления, справочник отделов
   ============================================================ */

async function api(url, options = {}) {
    const resp = await fetch(url, options);
    let payload = null;
    try { payload = await resp.json(); } catch (e) { /* пустой ответ */ }
    if (!resp.ok) {
        const errors = payload && payload.errors
            ? payload.errors
            : [payload && payload.error ? payload.error : `Ошибка сервера (${resp.status})`];
        const err = new Error(errors[0]);
        err.errors = errors;
        throw err;
    }
    return payload;
}

function esc(s) {
    return String(s ?? '').replace(/[&<>"']/g, c => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[c]));
}

function showAlert(message, type = 'danger') {
    const container = document.getElementById('alerts');
    if (!container) return;
    const div = document.createElement('div');
    div.className = `alert alert-${type} alert-dismissible fade show`;
    div.innerHTML = `${message}` +
        `<button type="button" class="btn-close" data-bs-dismiss="alert"></button>`;
    container.appendChild(div);
    setTimeout(() => bootstrap.Alert.getOrCreateInstance(div).close(), 6000);
}

function showErrors(errors) {
    showAlert(Array.isArray(errors) ? errors.map(esc).join('<br>') : esc(errors), 'danger');
}

/* ---- Справочник отделов (кэшируется, обновляется после изменений) ---- */
let departmentsCache = [];

async function loadDepartments() {
    try {
        departmentsCache = await api('/api/departments');
    } catch (e) {
        departmentsCache = [];
        throw e; // ошибку покажет вызывающая страница
    }
    return departmentsCache;
}

function departmentOptions(selectedId) {
    let html = '<option value="">— не выбран —</option>';
    for (const d of departmentsCache) {
        const sel = String(d.id) === String(selectedId ?? '') ? ' selected' : '';
        html += `<option value="${d.id}"${sel}>${esc(d.name)}</option>`;
    }
    return html;
}

function departmentName(id) {
    const d = departmentsCache.find(x => x.id === id);
    return d ? d.name : '—';
}
