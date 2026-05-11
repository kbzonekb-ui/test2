const WS_URL = `ws://${location.host}/ws`;
let ws;
let reconnectTimer;

// ── WebSocket ────────────────────────────────
function connect() {
    ws = new WebSocket(WS_URL);

    ws.onopen = () => {
        console.log('WS connected');
        if (reconnectTimer) { clearInterval(reconnectTimer); reconnectTimer = null; }
    };

    ws.onmessage = (ev) => {
        const msg = JSON.parse(ev.data);
        handleMessage(msg);
    };

    ws.onclose = () => {
        console.log('WS disconnected, retry in 3s');
        reconnectTimer = setInterval(() => { if (ws.readyState === WebSocket.CLOSED) connect(); }, 3000);
    };
}

function handleMessage(msg) {
    switch (msg.type) {
        case 'init':
            renderAgents(msg.data.agents || []);
            renderStats(msg.data);
            break;
        case 'agent_updated':
            updateAgent(msg.data);
            break;
        case 'task_created':
            prependTask(msg.data);
            break;
        case 'task_updated':
            updateTask(msg.data);
            break;
        case 'alert':
            addLog('WARNING', 'ALERT', JSON.stringify(msg.data));
            break;
    }
}

// ── Agents Panel ─────────────────────────────
function renderAgents(agents) {
    const el = document.getElementById('agent-list');
    el.innerHTML = agents.map(a => `
        <div class="agent-card" id="agent-${a.id}">
            <div class="name">
                <span class="status-dot ${a.status}"></span>${a.name}
            </div>
            <div class="type">${a.agent_type} · ${a.description}</div>
            <div class="stats">
                <span>完成: <strong>${a.tasks_completed || 0}</strong></span>
                <span>失败: <strong>${a.tasks_failed || 0}</strong></span>
            </div>
        </div>
    `).join('');
}

function updateAgent(data) {
    const card = document.getElementById(`agent-${data.id}`);
    if (!card) { renderAgents([data]); return; }
    const dot = card.querySelector('.status-dot');
    dot.className = `status-dot ${data.status}`;
    const stats = card.querySelector('.stats');
    if (stats) {
        stats.innerHTML = `
            <span>完成: <strong>${data.tasks_completed || 0}</strong></span>
            <span>失败: <strong>${data.tasks_failed || 0}</strong></span>
        `;
    }
}

// ── Task Panel ───────────────────────────────
function submitTask() {
    const title = document.getElementById('task-title').value.trim();
    const desc = document.getElementById('task-desc').value.trim();
    const priority = document.getElementById('task-priority').value;

    if (!title) return;

    ws.send(JSON.stringify({
        action: 'submit_task',
        title,
        description: desc,
        priority
    }));

    document.getElementById('task-title').value = '';
    document.getElementById('task-desc').value = '';
}

function prependTask(task) {
    const el = document.getElementById('task-list');
    el.insertAdjacentHTML('afterbegin', taskHTML(task));
}

function updateTask(task) {
    const el = document.getElementById(`task-${task.id}`);
    if (el) { el.outerHTML = taskHTML(task); }
}

function taskHTML(task) {
    const statusClass = task.status;
    const statusText = {
        pending: '待处理', decomposing: '分解中', in_progress: '执行中',
        completed: '已完成', failed: '失败', cancelled: '已取消'
    }[task.status] || task.status;

    const subTasksHTML = (task.sub_tasks || []).map(st => `
        <div class="subtask-item">
            <span>↳ ${st.title} <span class="badge ${st.status}">${statusText}</span></span>
            <span style="font-size:11px;color:var(--text-muted)">${st.agent_type || ''}</span>
        </div>
    `).join('');

    return `
        <div class="task-item" id="task-${task.id}">
            <div class="task-header">
                <span class="task-title">${escHtml(task.title)}</span>
                <span class="badge ${statusClass}">${statusText}</span>
            </div>
            <div style="font-size:12px;color:var(--text-muted);margin-bottom:6px;">${escHtml(task.description || '')}</div>
            ${subTasksHTML ? `<div class="subtask-list">${subTasksHTML}</div>` : ''}
            <div style="font-size:11px;color:var(--text-muted);margin-top:4px;">
                ${task.id} · ${new Date(task.created_at).toLocaleString()}
            </div>
        </div>
    `;
}

// ── Stats Header ─────────────────────────────
function renderStats(stats) {
    const el = document.getElementById('header-stats');
    if (!el) return;
    el.innerHTML = `
        <span class="pill ok">${stats.agent_count || 0} Agents</span>
        <span class="pill warn">${stats.active_tasks || 0} Active</span>
        <span class="pill ok">${stats.completed_tasks || 0} Done</span>
    `;
}

// ── Event Log ────────────────────────────────
function addLog(level, source, message) {
    const el = document.getElementById('log-list');
    const time = new Date().toLocaleTimeString();
    el.insertAdjacentHTML('afterbegin', `
        <div class="log-entry ${level}">
            <span class="ts">${time}</span>
            <span class="source">[${source}]</span> ${escHtml(message)}
        </div>
    `);
    if (el.children.length > 200) el.removeChild(el.lastChild);
}

// ── Utils ────────────────────────────────────
function escHtml(s) {
    const div = document.createElement('div');
    div.textContent = s;
    return div.innerHTML;
}

// ── Init ─────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    connect();
    document.getElementById('task-title')?.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') submitTask();
    });
});
