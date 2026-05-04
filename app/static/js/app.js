// ──────────────── Toast Notifications ────────────────

function showToast(message, type = 'success') {
    let container = document.querySelector('.toast-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'toast-container';
        document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        toast.style.transition = 'all 0.3s';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}


// ──────────────── Tabs ────────────────

document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));

        btn.classList.add('active');
        document.getElementById(btn.dataset.tab).classList.add('active');

        if (btn.dataset.tab === 'tab-messages') loadMessages();
    });
});


// ──────────────── API Helpers ────────────────

async function apiGet(url) {
    const res = await fetch(url);
    if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || res.statusText);
    }
    return res.json();
}

async function apiPost(url, formData) {
    const res = await fetch(url, { method: 'POST', body: formData });
    if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || res.statusText);
    }
    return res.json();
}

async function apiDelete(url) {
    const res = await fetch(url, { method: 'DELETE' });
    if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || res.statusText);
    }
    return res.json();
}


// ──────────────── Stats ────────────────

async function loadStats() {
    try {
        const stats = await apiGet('/api/stats');
        document.getElementById('stat-sources').textContent = stats.sources;
        document.getElementById('stat-targets').textContent = stats.targets;
        document.getElementById('stat-mappings').textContent = stats.mappings;
        document.getElementById('stat-grabbed').textContent = stats.grabbed;
        document.getElementById('stat-posted').textContent = stats.posted;
    } catch (e) {
        console.error('Failed to load stats:', e);
    }
}


// ──────────────── Sources ────────────────

async function loadSources() {
    try {
        const sources = await apiGet('/api/sources');
        const tbody = document.getElementById('sources-table');
        tbody.innerHTML = '';

        if (sources.length === 0) {
            tbody.innerHTML = '<tr><td colspan="4" class="empty-state">No source channels added yet</td></tr>';
            return sources;
        }

        sources.forEach(s => {
            tbody.innerHTML += `
                <tr>
                    <td><strong>${escHtml(s.title)}</strong><br><small style="color:var(--text-muted)">${escHtml(s.channel_id)}</small></td>
                    <td>
                        <span class="badge ${s.is_active ? 'badge-active' : 'badge-inactive'}">
                            ${s.is_active ? 'Active' : 'Inactive'}
                        </span>
                    </td>
                    <td>${s.last_message_id || 0}</td>
                    <td>
                        <button class="btn btn-sm btn-warning" onclick="toggleSource(${s.id})">${s.is_active ? 'Pause' : 'Resume'}</button>
                        <button class="btn btn-sm btn-danger" onclick="deleteSource(${s.id})">Delete</button>
                    </td>
                </tr>
            `;
        });

        return sources;
    } catch (e) {
        showToast('Failed to load sources: ' + e.message, 'error');
        return [];
    }
}

async function addSource() {
    const input = document.getElementById('source-input');
    const value = input.value.trim();
    if (!value) return;

    const fd = new FormData();
    fd.append('channel_id', value);

    try {
        await apiPost('/api/sources', fd);
        input.value = '';
        showToast('Source channel added');
        await Promise.all([loadSources(), loadStats(), updateMappingSelects()]);
    } catch (e) {
        showToast('Error: ' + e.message, 'error');
    }
}

async function deleteSource(id) {
    if (!confirm('Delete this source channel?')) return;
    try {
        await apiDelete(`/api/sources/${id}`);
        showToast('Source deleted');
        await Promise.all([loadSources(), loadStats(), loadMappings(), updateMappingSelects()]);
    } catch (e) {
        showToast('Error: ' + e.message, 'error');
    }
}

async function toggleSource(id) {
    try {
        const result = await apiPost(`/api/sources/${id}/toggle`, new FormData());
        showToast(result.is_active ? 'Source activated' : 'Source paused');
        await loadSources();
    } catch (e) {
        showToast('Error: ' + e.message, 'error');
    }
}


// ──────────────── Targets ────────────────

async function loadTargets() {
    try {
        const targets = await apiGet('/api/targets');
        const tbody = document.getElementById('targets-table');
        tbody.innerHTML = '';

        if (targets.length === 0) {
            tbody.innerHTML = '<tr><td colspan="3" class="empty-state">No target channels added yet</td></tr>';
            return targets;
        }

        targets.forEach(t => {
            tbody.innerHTML += `
                <tr>
                    <td><strong>${escHtml(t.title)}</strong><br><small style="color:var(--text-muted)">${escHtml(t.channel_id)}</small></td>
                    <td>
                        <span class="badge ${t.is_active ? 'badge-active' : 'badge-inactive'}">
                            ${t.is_active ? 'Active' : 'Inactive'}
                        </span>
                    </td>
                    <td>
                        <button class="btn btn-sm btn-warning" onclick="toggleTarget(${t.id})">${t.is_active ? 'Pause' : 'Resume'}</button>
                        <button class="btn btn-sm btn-danger" onclick="deleteTarget(${t.id})">Delete</button>
                    </td>
                </tr>
            `;
        });

        return targets;
    } catch (e) {
        showToast('Failed to load targets: ' + e.message, 'error');
        return [];
    }
}

async function addTarget() {
    const input = document.getElementById('target-input');
    const value = input.value.trim();
    if (!value) return;

    const fd = new FormData();
    fd.append('channel_id', value);

    try {
        await apiPost('/api/targets', fd);
        input.value = '';
        showToast('Target channel added');
        await Promise.all([loadTargets(), loadStats(), updateMappingSelects()]);
    } catch (e) {
        showToast('Error: ' + e.message, 'error');
    }
}

async function deleteTarget(id) {
    if (!confirm('Delete this target channel?')) return;
    try {
        await apiDelete(`/api/targets/${id}`);
        showToast('Target deleted');
        await Promise.all([loadTargets(), loadStats(), loadMappings(), updateMappingSelects()]);
    } catch (e) {
        showToast('Error: ' + e.message, 'error');
    }
}

async function toggleTarget(id) {
    try {
        const result = await apiPost(`/api/targets/${id}/toggle`, new FormData());
        showToast(result.is_active ? 'Target activated' : 'Target paused');
        await loadTargets();
    } catch (e) {
        showToast('Error: ' + e.message, 'error');
    }
}


// ──────────────── Mappings ────────────────

async function loadMappings() {
    try {
        const mappings = await apiGet('/api/mappings');
        const tbody = document.getElementById('mappings-table');
        tbody.innerHTML = '';

        if (mappings.length === 0) {
            tbody.innerHTML = '<tr><td colspan="4" class="empty-state">No mappings created yet</td></tr>';
            return;
        }

        mappings.forEach(m => {
            tbody.innerHTML += `
                <tr>
                    <td><strong>${escHtml(m.source_title)}</strong><br><small style="color:var(--text-muted)">${escHtml(m.source_channel)}</small></td>
                    <td><strong>${escHtml(m.target_title)}</strong><br><small style="color:var(--text-muted)">${escHtml(m.target_channel)}</small></td>
                    <td>
                        <span class="badge ${m.is_active ? 'badge-active' : 'badge-inactive'}">
                            ${m.is_active ? 'Active' : 'Inactive'}
                        </span>
                    </td>
                    <td>
                        <button class="btn btn-sm btn-warning" onclick="toggleMapping(${m.id})">${m.is_active ? 'Pause' : 'Resume'}</button>
                        <button class="btn btn-sm btn-danger" onclick="deleteMapping(${m.id})">Delete</button>
                    </td>
                </tr>
            `;
        });
    } catch (e) {
        showToast('Failed to load mappings: ' + e.message, 'error');
    }
}

async function updateMappingSelects() {
    const [sources, targets] = await Promise.all([
        apiGet('/api/sources'),
        apiGet('/api/targets'),
    ]);

    const srcSelect = document.getElementById('mapping-source');
    const tgtSelect = document.getElementById('mapping-target');

    srcSelect.innerHTML = '<option value="">-- Select source --</option>';
    targets.forEach(() => {});
    sources.forEach(s => {
        srcSelect.innerHTML += `<option value="${s.id}">${escHtml(s.title)} (${escHtml(s.channel_id)})</option>`;
    });

    tgtSelect.innerHTML = '<option value="">-- Select target --</option>';
    targets.forEach(t => {
        tgtSelect.innerHTML += `<option value="${t.id}">${escHtml(t.title)} (${escHtml(t.channel_id)})</option>`;
    });
}

async function addMapping() {
    const srcSelect = document.getElementById('mapping-source');
    const tgtSelect = document.getElementById('mapping-target');

    if (!srcSelect.value || !tgtSelect.value) {
        showToast('Select both source and target channels', 'error');
        return;
    }

    const fd = new FormData();
    fd.append('source_id', srcSelect.value);
    fd.append('target_id', tgtSelect.value);

    try {
        await apiPost('/api/mappings', fd);
        showToast('Mapping created');
        srcSelect.value = '';
        tgtSelect.value = '';
        await Promise.all([loadMappings(), loadStats()]);
    } catch (e) {
        showToast('Error: ' + e.message, 'error');
    }
}

async function deleteMapping(id) {
    if (!confirm('Delete this mapping?')) return;
    try {
        await apiDelete(`/api/mappings/${id}`);
        showToast('Mapping deleted');
        await Promise.all([loadMappings(), loadStats()]);
    } catch (e) {
        showToast('Error: ' + e.message, 'error');
    }
}

async function toggleMapping(id) {
    try {
        const result = await apiPost(`/api/mappings/${id}/toggle`, new FormData());
        showToast(result.is_active ? 'Mapping activated' : 'Mapping paused');
        await loadMappings();
    } catch (e) {
        showToast('Error: ' + e.message, 'error');
    }
}


// ──────────────── Messages ────────────────

async function loadMessages() {
    try {
        const messages = await apiGet('/api/messages?limit=50');
        const tbody = document.getElementById('messages-table');
        tbody.innerHTML = '';

        if (messages.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" class="empty-state">No messages grabbed yet</td></tr>';
            return;
        }

        messages.forEach(m => {
            const grabbed = m.grabbed_at ? new Date(m.grabbed_at).toLocaleString() : '-';
            tbody.innerHTML += `
                <tr>
                    <td>${escHtml(m.source_title)}</td>
                    <td style="max-width:350px;overflow:hidden;text-overflow:ellipsis">${escHtml(m.text || '(media)')}</td>
                    <td>${m.has_media ? 'Yes' : 'No'}</td>
                    <td>
                        <span class="badge ${m.is_posted ? 'badge-posted' : 'badge-pending'}">
                            ${m.is_posted ? 'Posted' : 'Pending'}
                        </span>
                    </td>
                    <td>${grabbed}</td>
                </tr>
            `;
        });
    } catch (e) {
        showToast('Failed to load messages: ' + e.message, 'error');
    }
}


// ──────────────── Grab Now ────────────────

async function grabNow() {
    const btn = document.getElementById('grab-now-btn');
    btn.disabled = true;
    btn.textContent = 'Grabbing...';

    try {
        const result = await apiPost('/api/grab-now', new FormData());
        showToast(`Grabbed: ${result.stats.grabbed}, Posted: ${result.stats.posted}`);
        await Promise.all([loadStats(), loadMessages()]);
    } catch (e) {
        showToast('Error: ' + e.message, 'error');
    } finally {
        btn.disabled = false;
        btn.textContent = 'Grab Now';
    }
}


// ──────────────── Utils ────────────────

function escHtml(str) {
    if (!str) return '';
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}


// ──────────────── Init ────────────────

document.addEventListener('DOMContentLoaded', async () => {
    await Promise.all([
        loadStats(),
        loadSources(),
        loadTargets(),
        loadMappings(),
        updateMappingSelects(),
    ]);

    // Auto-refresh stats every 30 seconds
    setInterval(loadStats, 30000);
});
