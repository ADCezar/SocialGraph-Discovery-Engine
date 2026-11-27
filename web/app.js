(function () {
    const appState = {
        backendOnline: false,
        meta: { platforms: [], presets: [] },
        platform: 'x',
        mode: 'demo',
        presetId: 'ai-ml',
        currentRunId: null,
        pollTimer: null,
        profiles: [],
        dedupeResult: null,
        graphData: { nodes: [], edges: [] },
        graphTransform: { x: 0, y: 0, scale: 1 },
        graphLayout: new Map(),
        draggingGraph: false,
        dragStart: { x: 0, y: 0 }
    };

    const $ = (id) => document.getElementById(id);

    const els = {
        runtimeBadge: $('runtimeModeBadge'),
        statusBadge: $('runStatusBadge'),
        platformPills: $('platformPills'),
        platformHint: $('platformHint'),
        modeSegmented: $('modeSegmented'),
        presetSelect: $('presetSelect'),
        seedInput: $('seedHandlesInput'),
        queryInput: $('searchQueryInput'),
        wlInput: $('whitelistInput'),
        blInput: $('blacklistInput'),
        hardRejectCheck: $('hardRejectCheck'),
        domainsInput: $('domainsInput'),
        ambiguousInput: $('ambiguousInput'),
        suffixesInput: $('suffixesInput'),
        minFollowers: $('minFollowersInput'),
        maxFollowers: $('maxFollowersInput'),
        approveThresh: $('approveThresholdInput'),
        reviewThresh: $('reviewThresholdInput'),
        workersSlider: $('workersSlider'),
        workersValue: $('workersValue'),
        intervalMin: $('intervalMinInput'),
        intervalMax: $('intervalMaxInput'),
        maxDepth: $('maxDepthInput'),
        maxProfiles: $('maxProfilesInput'),
        startBtn: $('startBtn'),
        pauseBtn: $('pauseBtn'),
        stopBtn: $('stopBtn'),
        newSearchBtn: $('newSearchBtn'),
        tabProfilesBadge: $('tabProfilesBadge'),
        tabReviewBadge: $('tabReviewBadge'),
        kpiUnique: $('kpiUnique'),
        kpiApproved: $('kpiApproved'),
        kpiReview: $('kpiReview'),
        kpiRejected: $('kpiRejected'),
        kpiDupes: $('kpiDupes'),
        kpiProcessed: $('kpiProcessed'),
        progressText: $('progressText'),
        progressBar: $('progressBar'),
        workersSummary: $('workersSummary'),
        workersGrid: $('workersGrid'),
        logsStream: $('logsStream'),
        profileSearch: $('profileSearchInput'),
        profileStatus: $('profileStatusFilter'),
        profileSort: $('profileSortSelect'),
        exportCsvBtn: $('exportCsvBtn'),
        exportJsonBtn: $('exportJsonBtn'),
        profilesBody: $('profilesTableBody'),
        reviewList: $('reviewQueueList'),
        hideRejectedGraph: $('hideRejectedGraph'),
        resetGraphBtn: $('resetGraphBtn'),
        graphStats: $('graphStats'),
        graphCanvas: $('graphCanvas'),
        graphTooltip: $('graphTooltip'),
        graphInspector: $('graphInspector'),
        loadSampleCsvBtn: $('loadSampleCsvBtn'),
        dedupeFileInput: $('dedupeFileInput'),
        dedupePlatSelect: $('dedupePlatformSelect'),
        dedupeTextInput: $('dedupeTextInput'),
        runDedupeBtn: $('runDedupeBtn'),
        dedupeExportCsvBtn: $('dedupeExportCsvBtn'),
        dedupeExportJsonBtn: $('dedupeExportJsonBtn'),
        dedupeRowsRead: $('dedupeRowsRead'),
        dedupeUnique: $('dedupeUnique'),
        dedupeRemoved: $('dedupeRemoved'),
        dedupeApprovedReview: $('dedupeApprovedReview'),
        dedupeBody: $('dedupeTableBody'),
        credForm: $('credForm'),
        credPlat: $('credPlatformSelect'),
        credLabel: $('credLabelInput'),
        credToken: $('credTokenInput'),
        credExtraField: $('credExtraField'),
        credExtra: $('credExtraInput'),
        credBody: $('credTableBody')
    };

    function splitCsvList(text) {
        return String(text || '').split(/[\n,]+/).map(s => s.trim()).filter(Boolean);
    }

    function escapeHtml(str) {
        return String(str || '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
    }

    async function apiJson(path, options = {}) {
        const resp = await fetch(path, {
            headers: { 'Content-Type': 'application/json' },
            ...options
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
        return data;
    }

    function buildConfigFromForm() {
        return {
            platform: appState.platform,
            mode: appState.mode,
            preset_id: appState.presetId,
            seed_handles: splitCsvList(els.seedInput.value),
            search_query: els.queryInput.value.trim(),
            whitelist_keywords: splitCsvList(els.wlInput.value),
            blacklist_keywords: splitCsvList(els.blInput.value),
            target_domains: splitCsvList(els.domainsInput.value),
            ambiguous_tokens: splitCsvList(els.ambiguousInput.value),
            disambiguation_suffixes: splitCsvList(els.suffixesInput.value),
            min_followers: Number(els.minFollowers.value || 0),
            max_followers: Number(els.maxFollowers.value || 5000000),
            approve_threshold: Number(els.approveThresh.value || 50),
            review_threshold: Number(els.reviewThresh.value || 25),
            hard_reject_blacklist: els.hardRejectCheck.checked,
            workers: Number(els.workersSlider.value || 3),
            interval_min: Number(els.intervalMin.value || 0.2),
            interval_max: Number(els.intervalMax.value || 0.5),
            max_depth: Number(els.maxDepth.value || 2),
            max_profiles: Number(els.maxProfiles.value || 35)
        };
    }

    function applyPresetToForm(presetId) {
        appState.presetId = presetId;
        const preset = appState.meta.presets.find(p => p.id === presetId) || appState.meta.presets[0];
        if (!preset) return;
        const seeds = (preset.seeds && preset.seeds[appState.platform]) || [];
        els.seedInput.value = seeds.join(', ');
        els.queryInput.value = preset.search_query || '';
        els.wlInput.value = (preset.whitelist_keywords || []).join(', ');
        els.blInput.value = (preset.blacklist_keywords || []).join(', ');
        els.domainsInput.value = (preset.target_domains || []).join(', ');
        els.ambiguousInput.value = (preset.ambiguous_tokens || []).join(', ');
        els.suffixesInput.value = (preset.disambiguation_suffixes || []).join(', ');
    }

    function renderPlatformControls() {
        els.platformPills.innerHTML = '';
        appState.meta.platforms.forEach(p => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = `platform-pill${p.id === appState.platform ? ' active' : ''}`;
            btn.textContent = p.name;
            btn.addEventListener('click', () => {
                appState.platform = p.id;
                renderPlatformControls();
                applyPresetToForm(appState.presetId);
            });
            els.platformPills.appendChild(btn);
        });
        const activeMeta = appState.meta.platforms.find(p => p.id === appState.platform);
        els.platformHint.textContent = activeMeta ? activeMeta.auth_hint : '';
    }

    function updateControlButtons(status) {
        els.statusBadge.textContent = (status || 'idle').toUpperCase();
        els.statusBadge.className = `badge badge-${status || 'idle'}`;
        const running = status === 'running';
        const paused = status === 'paused';
        els.startBtn.disabled = running || paused;
        els.pauseBtn.disabled = !(running || paused);
        els.pauseBtn.textContent = paused ? 'Resume' : 'Pause';
        els.stopBtn.disabled = !(running || paused);
    }

    function renderOverview(run, workers, logs) {
        const unique = run ? run.unique_profiles : 0;
        const cap = run ? run.config.max_profiles : Number(els.maxProfiles.value || 35);
        els.kpiUnique.textContent = String(unique);
        els.kpiApproved.textContent = String(run ? run.approved_count : 0);
        els.kpiReview.textContent = String(run ? run.review_count : 0);
        els.kpiRejected.textContent = String(run ? run.rejected_count : 0);
        els.kpiDupes.textContent = String(run ? run.duplicates_skipped : 0);
        els.kpiProcessed.textContent = String(run ? run.total_processed : 0);

        els.tabProfilesBadge.textContent = String(unique);
        els.tabReviewBadge.textContent = String(run ? run.review_count : 0);

        const pct = Math.min(100, Math.round((unique / Math.max(1, cap)) * 100));
        els.progressBar.style.width = `${pct}%`;
        els.progressText.textContent = `${unique} / ${cap} profiles (${pct}%)`;

        els.workersSummary.textContent = workers.length
            ? `Active pool: ${workers.length} worker(s)`
            : `Configured: ${els.workersSlider.value}`;

        if (!workers.length) {
            els.workersGrid.innerHTML = '<p class="empty-msg">Press Start to spawn parallel discovery workers.</p>';
        } else {
            els.workersGrid.innerHTML = workers.map(w => `
                <div class="worker-row">
                    <div>
                        <strong>${escapeHtml(w.worker_id)}</strong>
                        <span class="muted">· slot: ${escapeHtml(w.slot_label || '-')}</span>
                    </div>
                    <div>
                        <span class="muted">${w.current_handle ? `@${escapeHtml(w.current_handle)}` : `${w.processed_count} saved`}</span>
                        <span class="status-tag status-${w.state === 'fetching' ? 'approved' : (w.state === 'paused' || w.state === 'rate_limited' ? 'review' : 'rejected')}">${escapeHtml(w.state)}</span>
                    </div>
                </div>
            `).join('');
        }

        if (!logs.length) {
            els.logsStream.innerHTML = '<p class="empty-msg">No logs recorded yet.</p>';
        } else {
            els.logsStream.innerHTML = logs.map(l => {
                const t = new Date((l.ts || Date.now() / 1000) * 1000).toLocaleTimeString();
                return `<div class="log-line log-${escapeHtml(l.level)}">[${t}] [${escapeHtml(l.worker_id)}] ${escapeHtml(l.message)}</div>`;
            }).join('');
            els.logsStream.scrollTop = els.logsStream.scrollHeight;
        }
    }

    function renderProfilesTable(profiles) {
        if (!profiles.length) {
            els.profilesBody.innerHTML = '<tr><td colspan="6" class="empty-cell">No profiles match the current filter.</td></tr>';
            return;
        }
        els.profilesBody.innerHTML = profiles.map(p => {
            const status = p.effective_status || p.status;
            const wlPills = (p.matched_whitelist || []).slice(0, 4).map(k => `<span class="signal-pill">${escapeHtml(k)}</span>`).join('');
            const flagPills = (p.ambiguity_flags || []).map(f => `<span class="signal-pill signal-warn">${escapeHtml(f)}</span>`).join('');
            const blPills = (p.matched_blacklist || []).map(b => `<span class="signal-pill signal-bad">-${escapeHtml(b)}</span>`).join('');
            return `
                <tr>
                    <td>
                        <a class="profile-link" href="${escapeHtml(p.profile_url)}" target="_blank" rel="noopener noreferrer">@${escapeHtml(p.handle)}</a>
                        <div>${escapeHtml(p.display_name || '')}</div>
                        <div class="bio-snippet">${escapeHtml(p.bio || '')}</div>
                    </td>
                    <td>${p.followers != null ? Number(p.followers).toLocaleString() : '—'}</td>
                    <td>${p.depth ?? 0}</td>
                    <td>
                        <strong>${p.score}</strong>
                        <div class="score-bar"><span style="width:${p.score}%"></span></div>
                    </td>
                    <td><div class="pill-list">${wlPills}${flagPills}${blPills}</div></td>
                    <td><span class="status-tag status-${status}">${status === 'review' ? 'Needs Review' : status}</span></td>
                </tr>
            `;
        }).join('');
    }

    function renderReviewQueue(profiles) {
        const pending = profiles.filter(p => (p.effective_status || p.status) === 'review');
        if (!pending.length) {
            els.reviewList.innerHTML = '<p class="empty-msg">No profiles currently awaiting manual review.</p>';
            return;
        }
        els.reviewList.innerHTML = pending.map(p => {
            const flags = (p.ambiguity_flags || []).map(f => `<span class="signal-pill signal-warn">${escapeHtml(f)}</span>`).join('');
            const wl = (p.matched_whitelist || []).map(k => `<span class="signal-pill">+${escapeHtml(k)}</span>`).join('');
            return `
                <article class="review-card" data-pid="${p.id}">
                    <div class="review-card-head">
                        <div>
                            <a class="profile-link" href="${escapeHtml(p.profile_url)}" target="_blank" rel="noopener noreferrer">@${escapeHtml(p.handle)}</a>
                            <div><strong>${escapeHtml(p.display_name || p.handle)}</strong> · <span class="muted">${p.followers != null ? `${Number(p.followers).toLocaleString()} followers` : 'N/A'}</span></div>
                        </div>
                        <span class="status-tag status-review">Score ${p.score}</span>
                    </div>
                    <div class="bio-snippet">${escapeHtml(p.bio || 'No bio provided.')}</div>
                    <div class="pill-list">${flags}${wl}</div>
                    <div class="muted">${escapeHtml((p.reasons || []).join(' · '))}</div>
                    <div class="review-actions">
                        <button type="button" class="btn btn-primary btn-sm" data-review="approved">Approve</button>
                        <button type="button" class="btn btn-danger btn-sm" data-review="rejected">Reject</button>
                        <button type="button" class="btn btn-secondary btn-sm" data-add-wl="${escapeHtml(p.handle)}">+ Whitelist</button>
                        <button type="button" class="btn btn-ghost btn-sm" data-add-bl="${escapeHtml(p.handle)}">+ Blacklist</button>
                    </div>
                </article>
            `;
        }).join('');

        els.reviewList.querySelectorAll('.review-card').forEach(card => {
            const pid = Number(card.dataset.pid);
            card.querySelectorAll('[data-review]').forEach(btn => {
                btn.addEventListener('click', () => handleReviewAction(pid, btn.dataset.review));
            });
            card.querySelector('[data-add-wl]')?.addEventListener('click', () => {
                const tok = window.prompt('Enter token to append to Whitelist rules (leave blank to just approve):', '') || '';
                handleReviewAction(pid, 'approved', tok.trim(), '');
            });
            card.querySelector('[data-add-bl]')?.addEventListener('click', () => {
                const tok = window.prompt('Enter token to append to Blacklist rules (leave blank to just reject):', '') || '';
                handleReviewAction(pid, 'rejected', '', tok.trim());
            });
        });
    }

    async function handleReviewAction(pid, decision, addWl = '', addBl = '') {
        if (!appState.currentRunId) return;
        if (addWl) {
            const cur = splitCsvList(els.wlInput.value);
            if (!cur.includes(addWl.toLowerCase())) {
                cur.push(addWl.toLowerCase());
                els.wlInput.value = cur.join(', ');
            }
        }
        if (addBl) {
            const cur = splitCsvList(els.blInput.value);
            if (!cur.includes(addBl.toLowerCase())) {
                cur.push(addBl.toLowerCase());
                els.blInput.value = cur.join(', ');
            }
        }
        if (appState.backendOnline) {
            await apiJson(`/api/runs/${appState.currentRunId}/profiles/${pid}/review`, {
                method: 'POST',
                body: JSON.stringify({ decision, add_whitelist: addWl, add_blacklist: addBl })
            });
        } else {
            window.SocialGraphDemoEngine.reviewProfile(appState.currentRunId, pid, decision, addWl, addBl);
        }
        await refreshActiveRun();
    }

    // Network Graph Canvas
    function layoutGraphNodes(nodes) {
        const w = els.graphCanvas.clientWidth || 760;
        const h = els.graphCanvas.clientHeight || 480;
        const cx = (w - 40) / 2;
        const cy = (h - 36) / 2;
        const maxR = Math.max(80, Math.min(w - 150, h - 88) * 0.44);
        const byDepth = new Map();
        nodes.forEach(n => {
            const d = n.depth || 0;
            if (!byDepth.has(d)) byDepth.set(d, []);
            byDepth.get(d).push(n);
        });
        for (const [depth, list] of byDepth.entries()) {
            const radius = depth === 0 ? Math.min(72, list.length * 22) : Math.min(maxR, depth * 112);
            list.forEach((n, idx) => {
                if (!appState.graphLayout.has(n.id)) {
                    const angle = (idx / Math.max(1, list.length)) * Math.PI * 2 + depth * 0.4;
                    const x = cx + Math.cos(angle) * (list.length === 1 && depth === 0 ? 0 : radius);
                    const y = cy + Math.sin(angle) * (list.length === 1 && depth === 0 ? 0 : radius);
                    appState.graphLayout.set(n.id, { x, y });
                }
            });
        }
    }

    function drawGraph() {
        const canvas = els.graphCanvas;
        const rect = canvas.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        const dpr = window.devicePixelRatio || 1;
        canvas.width = Math.round(rect.width * dpr);
        canvas.height = Math.round(rect.height * dpr);
        const ctx = canvas.getContext('2d');
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, rect.width, rect.height);

        const hideRejected = els.hideRejectedGraph.checked;
        const nodes = appState.graphData.nodes.filter(n => !hideRejected || n.status !== 'rejected');
        const visibleIds = new Set(nodes.map(n => n.id));
        const edges = appState.graphData.edges.filter(e => visibleIds.has(e.source) && visibleIds.has(e.target));
        els.graphStats.textContent = `${nodes.length} nodes · ${edges.length} edges`;

        layoutGraphNodes(nodes);

        ctx.save();
        ctx.translate(appState.graphTransform.x, appState.graphTransform.y);
        ctx.scale(appState.graphTransform.scale, appState.graphTransform.scale);

        ctx.strokeStyle = 'rgba(139, 155, 176, 0.25)';
        ctx.lineWidth = 1;
        edges.forEach(e => {
            const s = appState.graphLayout.get(e.source);
            const t = appState.graphLayout.get(e.target);
            if (!s || !t) return;
            ctx.beginPath();
            ctx.moveTo(s.x, s.y);
            ctx.lineTo(t.x, t.y);
            ctx.stroke();
        });

        const colors = { approved: '#10b981', review: '#f59e0b', rejected: '#f43f5e' };
        nodes.forEach(n => {
            const pos = appState.graphLayout.get(n.id);
            if (!pos) return;
            const r = n.depth === 0 ? 9 : 6.5;
            ctx.beginPath();
            ctx.arc(pos.x, pos.y, r, 0, Math.PI * 2);
            ctx.fillStyle = colors[n.status] || '#8b9bb0';
            ctx.fill();
            if (n.depth === 0) {
                ctx.lineWidth = 2;
                ctx.strokeStyle = '#38bdf8';
                ctx.stroke();
            }
            ctx.fillStyle = '#cbd5e1';
            ctx.font = '10px sans-serif';
            ctx.fillText(`@${n.handle}`, pos.x + r + 3, pos.y + 3);
        });
        ctx.restore();
    }

    async function refreshActiveRun() {
        if (!appState.currentRunId) return;
        let runObj, workers, logs, profiles, graph;
        const statusF = els.profileStatus.value;
        const searchF = els.profileSearch.value;
        const sortF = els.profileSort.value;

        if (appState.backendOnline) {
            const [runRes, profRes, logRes, graphRes] = await Promise.all([
                apiJson(`/api/runs/${appState.currentRunId}`),
                apiJson(`/api/runs/${appState.currentRunId}/profiles?status=${encodeURIComponent(statusF)}&search=${encodeURIComponent(searchF)}&sort=${encodeURIComponent(sortF)}`),
                apiJson(`/api/runs/${appState.currentRunId}/logs?limit=120`),
                apiJson(`/api/runs/${appState.currentRunId}/graph`)
            ]);
            runObj = runRes.run;
            workers = runRes.workers || [];
            profiles = profRes.profiles || [];
            logs = logRes.logs || [];
            graph = graphRes;
        } else {
            const res = window.SocialGraphDemoEngine.getRun(appState.currentRunId);
            runObj = res?.run;
            workers = res?.workers || [];
            profiles = window.SocialGraphDemoEngine.getProfiles(appState.currentRunId, statusF, searchF, sortF);
            logs = window.SocialGraphDemoEngine.getLogs(appState.currentRunId);
            graph = window.SocialGraphDemoEngine.getGraph(appState.currentRunId);
        }

        if (!runObj) return;
        appState.profiles = profiles;
        appState.graphData = graph;
        updateControlButtons(runObj.status);
        renderOverview(runObj, workers, logs);
        renderProfilesTable(profiles);
        // Fetch unfiltered review queue when filter hides review rows
        let allProfiles = profiles;
        if (statusF && appState.backendOnline) {
            const rAll = await apiJson(`/api/runs/${appState.currentRunId}/profiles?status=review`);
            allProfiles = rAll.profiles || [];
        } else if (statusF) {
            allProfiles = window.SocialGraphDemoEngine.getProfiles(appState.currentRunId, 'review');
        }
        renderReviewQueue(allProfiles);
        drawGraph();

        if (['completed', 'stopped', 'error'].includes(runObj.status) && appState.pollTimer) {
            clearInterval(appState.pollTimer);
            appState.pollTimer = null;
        }
    }

    function startPolling() {
        if (appState.pollTimer) clearInterval(appState.pollTimer);
        appState.pollTimer = setInterval(refreshActiveRun, 450);
    }

    async function handleStart() {
        const config = buildConfigFromForm();
        if (appState.pollTimer) clearInterval(appState.pollTimer);
        appState.graphLayout.clear();
        if (appState.backendOnline) {
            const data = await apiJson('/api/runs', {
                method: 'POST',
                body: JSON.stringify({ config, auto_start: true })
            });
            appState.currentRunId = data.run.id;
        } else {
            const data = window.SocialGraphDemoEngine.createRun(config, true);
            appState.currentRunId = data.run.id;
        }
        startPolling();
        await refreshActiveRun();
    }

    async function handlePauseResume() {
        if (!appState.currentRunId) return;
        const isPaused = els.statusBadge.textContent === 'PAUSED';
        const action = isPaused ? 'resume' : 'pause';
        if (appState.backendOnline) {
            await apiJson(`/api/runs/${appState.currentRunId}/${action}`, { method: 'POST', body: '{}' });
        } else {
            window.SocialGraphDemoEngine.action(appState.currentRunId, action);
        }
        if (action === 'resume') startPolling();
        await refreshActiveRun();
    }

    async function handleStop() {
        if (!appState.currentRunId) return;
        if (appState.backendOnline) {
            await apiJson(`/api/runs/${appState.currentRunId}/stop`, { method: 'POST', body: '{}' });
        } else {
            window.SocialGraphDemoEngine.action(appState.currentRunId, 'stop');
        }
        await refreshActiveRun();
    }

    async function handleNewSearch() {
        if (appState.currentRunId && ['RUNNING', 'PAUSED'].includes(els.statusBadge.textContent)) {
            await handleStop();
        }
        if (appState.pollTimer) {
            clearInterval(appState.pollTimer);
            appState.pollTimer = null;
        }
        appState.currentRunId = null;
        appState.profiles = [];
        appState.graphData = { nodes: [], edges: [] };
        appState.graphLayout.clear();
        els.graphInspector.classList.add('hidden');
        updateControlButtons('idle');
        renderOverview(null, [], []);
        renderProfilesTable([]);
        renderReviewQueue([]);
        drawGraph();
    }

    function downloadTextFile(filename, content, mime) {
        const blob = new Blob([content], { type: mime });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
    }

    async function handleExport(fmt) {
        if (!appState.currentRunId) return;
        if (appState.backendOnline) {
            const statusF = els.profileStatus.value;
            window.open(`/api/runs/${appState.currentRunId}/export?format=${fmt}&status=${encodeURIComponent(statusF)}`, '_blank');
        } else {
            const list = window.SocialGraphDemoEngine.getProfiles(appState.currentRunId, els.profileStatus.value, els.profileSearch.value, els.profileSort.value);
            if (fmt === 'json') {
                downloadTextFile(`socialgraph_${appState.currentRunId}.json`, JSON.stringify(list, null, 2), 'application/json');
            } else {
                downloadTextFile(`socialgraph_${appState.currentRunId}.csv`, window.SocialGraphDemoEngine.toCsv(list), 'text/csv');
            }
        }
    }

    // Credentials
    async function refreshCredentials() {
        let list = [];
        if (appState.backendOnline) {
            const res = await apiJson('/api/credentials');
            list = res.credentials || [];
        } else {
            list = window.SocialGraphDemoEngine.listCredentials();
        }
        if (!list.length) {
            els.credBody.innerHTML = '<tr><td colspan="6" class="empty-cell">No API keys configured yet. Bluesky Live &amp; Demo Simulator work without keys.</td></tr>';
            return;
        }
        els.credBody.innerHTML = list.map(c => `
            <tr>
                <td><strong>${escapeHtml(c.platform.toUpperCase())}</strong></td>
                <td>${escapeHtml(c.label)}</td>
                <td><code>${escapeHtml(c.token_masked)}</code></td>
                <td>${c.usage_count || 0}</td>
                <td><span class="status-tag status-${c.last_error ? 'review' : 'approved'}">${c.last_error ? escapeHtml(c.last_error) : 'Ready'}</span></td>
                <td><button type="button" class="btn btn-danger btn-sm" data-del-cred="${escapeHtml(c.id)}">Delete</button></td>
            </tr>
        `).join('');
        els.credBody.querySelectorAll('[data-del-cred]').forEach(btn => {
            btn.addEventListener('click', async () => {
                if (appState.backendOnline) {
                    await apiJson(`/api/credentials/${btn.dataset.delCred}`, { method: 'DELETE' });
                } else {
                    window.SocialGraphDemoEngine.deleteCredential(btn.dataset.delCred);
                }
                await refreshCredentials();
            });
        });
    }

    // Deduplicator
    async function runDeduplicate() {
        const content = els.dedupeTextInput.value;
        if (!content.trim()) return;
        const cfg = buildConfigFromForm();
        const plat = els.dedupePlatSelect.value;
        let res;
        if (appState.backendOnline) {
            res = await apiJson('/api/import-dedupe', {
                method: 'POST',
                body: JSON.stringify({ content, format: 'auto', platform: plat, config: cfg })
            });
        } else {
            res = window.SocialGraphDemoEngine.deduplicate(content, 'auto', plat, cfg);
        }
        appState.dedupeResult = res;
        els.dedupeRowsRead.textContent = String(res.rows_read);
        els.dedupeUnique.textContent = String(res.unique_count);
        els.dedupeRemoved.textContent = String(res.duplicates_removed);
        els.dedupeApprovedReview.textContent = `${res.approved_count} / ${res.review_count}`;
        els.dedupeExportCsvBtn.disabled = !res.profiles.length;
        els.dedupeExportJsonBtn.disabled = !res.profiles.length;

        els.dedupeBody.innerHTML = res.profiles.map(p => `
            <tr>
                <td>${escapeHtml(p.platform.toUpperCase())}</td>
                <td><strong>@${escapeHtml(p.handle)}</strong></td>
                <td>${escapeHtml(p.display_name || '—')}</td>
                <td><strong>${p.score}</strong></td>
                <td><span class="status-tag status-${p.status}">${p.status === 'review' ? 'Needs Review' : p.status}</span></td>
                <td class="muted">${escapeHtml((p.ambiguity_flags || []).join(', ') || (p.matched_whitelist || []).join(', ') || '—')}</td>
            </tr>
        `).join('');
    }

    function wireEvents() {
        // Tabs
        document.querySelectorAll('#mainTabs .tab').forEach(tab => {
            tab.addEventListener('click', () => {
                document.querySelectorAll('#mainTabs .tab').forEach(t => t.classList.remove('active'));
                document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
                tab.classList.add('active');
                $(`tab-${tab.dataset.tab}`)?.classList.add('active');
                if (tab.dataset.tab === 'graph') setTimeout(drawGraph, 20);
            });
        });

        // Mode toggle
        els.modeSegmented.querySelectorAll('.seg-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                els.modeSegmented.querySelectorAll('.seg-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                appState.mode = btn.dataset.mode;
            });
        });

        els.presetSelect.addEventListener('change', () => applyPresetToForm(els.presetSelect.value));
        els.workersSlider.addEventListener('input', () => {
            els.workersValue.textContent = els.workersSlider.value;
            if (!appState.currentRunId) els.workersSummary.textContent = `Configured: ${els.workersSlider.value}`;
        });

        els.startBtn.addEventListener('click', handleStart);
        els.pauseBtn.addEventListener('click', handlePauseResume);
        els.stopBtn.addEventListener('click', handleStop);
        els.newSearchBtn.addEventListener('click', handleNewSearch);

        els.profileSearch.addEventListener('input', refreshActiveRun);
        els.profileStatus.addEventListener('change', refreshActiveRun);
        els.profileSort.addEventListener('change', refreshActiveRun);
        els.exportCsvBtn.addEventListener('click', () => handleExport('csv'));
        els.exportJsonBtn.addEventListener('click', () => handleExport('json'));

        // Graph interactions
        els.hideRejectedGraph.addEventListener('change', drawGraph);
        els.resetGraphBtn.addEventListener('click', () => {
            appState.graphTransform = { x: 0, y: 0, scale: 1 };
            appState.graphLayout.clear();
            drawGraph();
        });
        els.graphCanvas.addEventListener('mousedown', (ev) => {
            appState.draggingGraph = true;
            appState.dragStart = { x: ev.clientX - appState.graphTransform.x, y: ev.clientY - appState.graphTransform.y };
        });
        window.addEventListener('mousemove', (ev) => {
            if (!appState.draggingGraph) return;
            appState.graphTransform.x = ev.clientX - appState.dragStart.x;
            appState.graphTransform.y = ev.clientY - appState.dragStart.y;
            drawGraph();
        });
        els.graphCanvas.addEventListener('mousemove', (ev) => {
            if (appState.draggingGraph) return;
            const rect = els.graphCanvas.getBoundingClientRect();
            const mx = (ev.clientX - rect.left - appState.graphTransform.x) / appState.graphTransform.scale;
            const my = (ev.clientY - rect.top - appState.graphTransform.y) / appState.graphTransform.scale;
            let hit = null;
            for (const n of appState.graphData.nodes) {
                const pos = appState.graphLayout.get(n.id);
                if (pos && Math.hypot(mx - pos.x, my - pos.y) <= 11) {
                    hit = n;
                    break;
                }
            }
            if (hit) {
                els.graphTooltip.classList.remove('hidden');
                els.graphTooltip.style.left = `${Math.min(rect.width - 180, ev.clientX - rect.left + 12)}px`;
                els.graphTooltip.style.top = `${Math.max(8, ev.clientY - rect.top - 10)}px`;
                els.graphTooltip.innerHTML = `<strong>@${escapeHtml(hit.handle)}</strong> (${hit.score})`;
            } else {
                els.graphTooltip.classList.add('hidden');
            }
        });
        els.graphCanvas.addEventListener('mouseleave', () => {
            els.graphTooltip.classList.add('hidden');
        });
        window.addEventListener('mouseup', () => { appState.draggingGraph = false; });
        els.graphCanvas.addEventListener('wheel', (ev) => {
            ev.preventDefault();
            const factor = ev.deltaY < 0 ? 1.1 : 0.9;
            appState.graphTransform.scale = Math.max(0.4, Math.min(2.5, appState.graphTransform.scale * factor));
            drawGraph();
        }, { passive: false });
        els.graphCanvas.addEventListener('click', (ev) => {
            const rect = els.graphCanvas.getBoundingClientRect();
            const mx = (ev.clientX - rect.left - appState.graphTransform.x) / appState.graphTransform.scale;
            const my = (ev.clientY - rect.top - appState.graphTransform.y) / appState.graphTransform.scale;
            for (const n of appState.graphData.nodes) {
                const pos = appState.graphLayout.get(n.id);
                if (pos && Math.hypot(mx - pos.x, my - pos.y) <= 12) {
                    els.graphInspector.classList.remove('hidden');
                    els.graphInspector.innerHTML = `<strong>@${escapeHtml(n.handle)}</strong> (${escapeHtml(n.display_name)}) · Score: <strong>${n.score}</strong> · Status: <span class="status-tag status-${n.status}">${n.status}</span> · <a class="profile-link" href="${escapeHtml(n.profile_url)}" target="_blank" rel="noopener noreferrer">Open Profile</a>`;
                    return;
                }
            }
        });

        // Deduplicator
        els.loadSampleCsvBtn.addEventListener('click', () => {
            els.dedupeTextInput.value = [
                'platform,handle,display_name,followers,bio,external_url',
                'x,https://x.com/karpathy_lab,Neural Systems Lab,185000,"Open source deep learning & pytorch kernels",https://github.com/karpathy_lab',
                'x,@karpathy_lab?s=20,Neural Systems Lab,185000,"Duplicate URL format test",https://github.com/karpathy_lab',
                'x,alexia_ml,Alexia Research Notes,4100,"Studying machine learning and coding essays",',
                'x,@ALEXIA_ML,Alexia Research Notes,4100,"Case duplicate",',
                'x,jordan_tech,Jordan Tech Desk,18600,"Hardware & open source commentary",https://youtube.com/@jordantech',
                'x,crypto_airdrop_promo,Free Token Drops,84000,"Join our crypto scam giveaway today!",'
            ].join('\n');
            runDeduplicate();
        });
        els.dedupeFileInput.addEventListener('change', (ev) => {
            const file = ev.target.files?.[0];
            if (!file) return;
            const reader = new FileReader();
            reader.onload = () => { els.dedupeTextInput.value = String(reader.result || ''); };
            reader.readAsText(file);
        });
        els.runDedupeBtn.addEventListener('click', runDeduplicate);
        els.dedupeExportCsvBtn.addEventListener('click', () => {
            if (!appState.dedupeResult) return;
            downloadTextFile('deduplicated_profiles.csv', window.SocialGraphDemoEngine.toCsv(appState.dedupeResult.profiles), 'text/csv');
        });
        els.dedupeExportJsonBtn.addEventListener('click', () => {
            if (!appState.dedupeResult) return;
            downloadTextFile('deduplicated_profiles.json', JSON.stringify(appState.dedupeResult.profiles, null, 2), 'application/json');
        });

        // Credentials
        els.credPlat.addEventListener('change', () => {
            els.credExtraField.classList.toggle('hidden', els.credPlat.value !== 'instagram');
        });
        els.credForm.addEventListener('submit', async (ev) => {
            ev.preventDefault();
            const plat = els.credPlat.value;
            const label = els.credLabel.value.trim();
            const token = els.credToken.value.trim();
            const extraId = els.credExtra.value.trim();
            if (!label || !token) return;
            if (appState.backendOnline) {
                await apiJson('/api/credentials', {
                    method: 'POST',
                    body: JSON.stringify({ platform: plat, label, token, extra_id: extraId })
                });
            } else {
                window.SocialGraphDemoEngine.addCredential(plat, label, token, extraId);
            }
            els.credForm.reset();
            els.credExtraField.classList.add('hidden');
            await refreshCredentials();
        });
    }

    async function init() {
        try {
            const health = await apiJson('/api/health');
            appState.backendOnline = health && health.status === 'ok';
        } catch {
            appState.backendOnline = false;
        }

        if (appState.backendOnline) {
            els.runtimeBadge.textContent = 'LOCAL PYTHON BACKEND';
            els.runtimeBadge.className = 'badge badge-running';
            appState.meta = await apiJson('/api/meta');
        } else {
            els.runtimeBadge.textContent = 'BROWSER LIVE DEMO';
            els.runtimeBadge.className = 'badge badge-info';
            appState.meta = window.SocialGraphDemoEngine.getMeta();
        }

        els.presetSelect.innerHTML = appState.meta.presets
            .map(p => `<option value="${escapeHtml(p.id)}">${escapeHtml(p.name)}</option>`)
            .join('');

        renderPlatformControls();
        applyPresetToForm(appState.meta.presets[0]?.id || 'ai-ml');
        wireEvents();
        await refreshCredentials();
    }

    init();
})();
