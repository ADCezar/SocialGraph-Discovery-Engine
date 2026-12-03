(function () {
    const TAB_TITLES = {
        overview: 'Telemetry',
        profiles: 'Entities',
        review: 'Triage Queue',
        graph: 'Graph Topology',
        audit: 'Relationship Audit',
        dedupe: 'Deduplicator',
        credentials: 'Credential Vault'
    };

    const DEFAULT_SUFFIXES = ['a', 'ia', 'ina', 'andra', 'tina', 'tv', 'bot', 'official'];

    const PACING_PROFILES = {
        fast: { min: 0.15, max: 0.35 },
        balanced: { min: 0.25, max: 0.65 },
        polite: { min: 0.80, max: 1.80 },
        stealth: { min: 2.00, max: 4.00 }
    };

    const PLATFORM_SEED_PLACEHOLDERS = {
        x: 'karpathy_lab, hf_hub_sim',
        youtube: 'AndrejKarpathy, 3blue1brown',
        instagram: 'ai.research.daily, ml_engineering_hub',
        bluesky: 'natolambert.bsky.social, bsky.app',
        github: 'torvalds, karpathy'
    };

    const appState = {
        backendOnline: false,
        meta: { platforms: [], presets: [] },
        platform: 'x',
        mode: 'live',
        presetId: 'ai-ml',
        disambiguationSuffixes: [...DEFAULT_SUFFIXES],
        currentRunId: null,
        pollTimer: null,
        refreshInFlight: false,
        refreshQueued: false,
        profiles: [],
        reviewProfiles: [],
        triageFocusIdx: 0,
        credentials: [],
        dedupeResult: null,
        auditMode: 'export',
        auditCat: 'not_following_back',
        auditResult: null,
        auditLastPayload: null,
        graphData: { nodes: [], edges: [] },
        graphTransform: { x: 0, y: 0, scale: 1 },
        graphLayout: new Map(),
        graphSearch: '',
        draggingGraph: false,
        dragStart: { x: 0, y: 0 }
    };

    const $ = (id) => document.getElementById(id);

    const els = {
        navRail: $('navRail'),
        navBackdrop: $('navBackdrop'),
        mobileNavBtn: $('mobileNavBtn'),
        activeViewTitle: $('activeViewTitle'),
        runtimeBadge: $('runtimeModeBadge'),
        railSummary: $('railConfigSummary'),
        missionSummary: $('missionSummary'),
        runHistorySelect: $('runHistorySelect'),
        deleteRunBtn: $('deleteRunBtn'),
        deleteAllRunsBtn: $('deleteAllRunsBtn'),
        statusBadge: $('runStatusBadge'),
        platformPills: $('platformPills'),
        platformHint: $('platformHint'),
        modeSegmented: $('modeSegmented'),
        modeBanner: $('modeBanner'),
        modeBannerText: $('modeBannerText'),
        bannerOpenVaultBtn: $('bannerOpenVaultBtn'),
        bannerSwitchModeBtn: $('bannerSwitchModeBtn'),
        openConfigBtn: $('openConfigBtn'),
        closeConfigBtn: $('closeConfigBtn'),
        configDrawer: $('configDrawer'),
        drawerDoneBtn: $('drawerDoneBtn'),
        drawerRescoreBtn: $('drawerRescoreBtn'),
        drawerStartBtn: $('drawerStartBtn'),
        actionModal: $('actionModal'),
        actionModalTitle: $('actionModalTitle'),
        actionModalDesc: $('actionModalDesc'),
        actionModalField: $('actionModalField'),
        actionModalLabel: $('actionModalLabel'),
        actionModalInput: $('actionModalInput'),
        actionModalConfirmBtn: $('actionModalConfirmBtn'),
        toastRegion: $('toastRegion'),
        srAnnouncer: $('srAnnouncer'),
        presetSelect: $('presetSelect'),
        savePresetBtn: $('savePresetBtn'),
        resetPresetBtn: $('resetPresetBtn'),
        deletePresetBtn: $('deletePresetBtn'),
        exportPresetBtn: $('exportPresetBtn'),
        importPresetBtn: $('importPresetBtn'),
        importPresetFile: $('importPresetFile'),
        seedInput: $('seedHandlesInput'),
        queryInput: $('searchQueryInput'),
        searchQueryNote: $('searchQueryNote'),
        wlInput: $('whitelistInput'),
        blInput: $('blacklistInput'),
        hardRejectCheck: $('hardRejectCheck'),
        ambiguityTriageCheck: $('ambiguityTriageCheck'),
        domainsInput: $('domainsInput'),
        ambiguousInput: $('ambiguousInput'),
        minFollowers: $('minFollowersInput'),
        maxFollowers: $('maxFollowersInput'),
        approveThresh: $('approveThresholdInput'),
        reviewThresh: $('reviewThresholdInput'),
        workersSlider: $('workersSlider'),
        workersValue: $('workersValue'),
        pacingProfileSelect: $('pacingProfileSelect'),
        maxDepth: $('maxDepthInput'),
        maxFollowing: $('maxFollowingInput'),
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
        rescoreFromProfilesBtn: $('rescoreFromProfilesBtn'),
        exportCsvBtn: $('exportCsvBtn'),
        exportJsonBtn: $('exportJsonBtn'),
        masterCountBadge: $('masterCountBadge'),
        exportMasterCsvBtn: $('exportMasterCsvBtn'),
        exportMasterJsonBtn: $('exportMasterJsonBtn'),
        profilesBody: $('profilesTableBody'),
        reviewSearchInput: $('reviewSearchInput'),
        reviewSortSelect: $('reviewSortSelect'),
        approveAllReviewBtn: $('approveAllReviewBtn'),
        approveHighReviewBtn: $('approveHighReviewBtn'),
        rejectAllReviewBtn: $('rejectAllReviewBtn'),
        rescoreFromReviewBtn: $('rescoreFromReviewBtn'),
        reviewList: $('reviewQueueList'),
        hideRejectedGraph: $('hideRejectedGraph'),
        graphSearchInput: $('graphSearchInput'),
        graphZoomInBtn: $('graphZoomInBtn'),
        graphZoomOutBtn: $('graphZoomOutBtn'),
        resetGraphBtn: $('resetGraphBtn'),
        exportGraphSvgBtn: $('exportGraphSvgBtn'),
        exportGraphPngBtn: $('exportGraphPngBtn'),
        graphStats: $('graphStats'),
        graphCanvas: $('graphCanvas'),
        graphTooltip: $('graphTooltip'),
        graphInspector: $('graphInspector'),
        // Audit elements
        auditModeSeg: $('auditModeSegmented'),
        loadSampleAuditBtn: $('loadSampleAuditBtn'),
        auditExportPanel: $('auditExportPanel'),
        auditLivePanel: $('auditLivePanel'),
        auditFollowersFile: $('auditFollowersFile'),
        auditFollowersText: $('auditFollowersText'),
        auditFollowingFile: $('auditFollowingFile'),
        auditFollowingText: $('auditFollowingText'),
        auditPlatformSelect: $('auditPlatformSelect'),
        auditSnapshotSelect: $('auditSnapshotSelect'),
        auditIgnoreInput: $('auditIgnoreInput'),
        runAuditCompareBtn: $('runAuditCompareBtn'),
        auditLivePlatform: $('auditLivePlatform'),
        auditLiveMode: $('auditLiveMode'),
        auditLiveHandle: $('auditLiveHandle'),
        runAuditLiveBtn: $('runAuditLiveBtn'),
        auditFollowingCount: $('auditFollowingCount'),
        auditFollowersCount: $('auditFollowersCount'),
        auditMutualsCount: $('auditMutualsCount'),
        auditNotBackCount: $('auditNotBackCount'),
        auditRatio: $('auditRatio'),
        auditSubTabs: $('auditSubTabs'),
        auditCatNotBack: $('auditCatNotBack'),
        auditCatFans: $('auditCatFans'),
        auditCatMutuals: $('auditCatMutuals'),
        auditCatUnf: $('auditCatUnf'),
        auditSearchInput: $('auditSearchInput'),
        auditTagFilter: $('auditTagFilter'),
        saveAuditSnapshotBtn: $('saveAuditSnapshotBtn'),
        auditExportCsvBtn: $('auditExportCsvBtn'),
        auditExportJsonBtn: $('auditExportJsonBtn'),
        auditTableBody: $('auditTableBody'),
        auditSnapshotsList: $('auditSnapshotsList'),
        // Deduplicator & Credentials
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
        credBody: $('credTableBody'),
        vaultCallout: $('vaultCallout')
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

    function safeUrl(raw) {
        const val = String(raw || '').trim();
        if (!val) return '#';
        try {
            const u = new URL(val, window.location.origin);
            return (u.protocol === 'https:' || u.protocol === 'http:') ? u.href : '#';
        } catch {
            return '#';
        }
    }

    function debounce(fn, delayMs = 180) {
        let timer = null;
        return (...args) => {
            if (timer) clearTimeout(timer);
            timer = setTimeout(() => fn(...args), delayMs);
        };
    }

    function announceStatus(message) {
        const clean = String(message || '').trim();
        if (!clean) return;
        if (typeof document.ariaNotify === 'function') {
            try {
                document.ariaNotify(clean);
                return;
            } catch { /* fallback to live region */ }
        }
        if (els.srAnnouncer) {
            els.srAnnouncer.textContent = '';
            setTimeout(() => { els.srAnnouncer.textContent = clean; }, 20);
        }
    }

    function showToast(message, variant = 'info', durationMs = 4200) {
        const clean = String(message || '').trim();
        if (!clean || !els.toastRegion) return;
        // Suppress toasts while a blocking modal dialog is open so announcements aren't swallowed
        if (els.actionModal?.open) {
            announceStatus(clean);
            return;
        }

        const toast = document.createElement('div');
        toast.className = `toast-item toast-${variant}`;

        const textSpan = document.createElement('span');
        textSpan.textContent = clean;

        const closeBtn = document.createElement('button');
        closeBtn.type = 'button';
        closeBtn.className = 'btn btn-ghost btn-sm toast-close';
        closeBtn.setAttribute('aria-label', 'Dismiss notification');
        closeBtn.textContent = '\u00d7';

        toast.append(textSpan, closeBtn);
        els.toastRegion.appendChild(toast);

        if (typeof els.toastRegion.showPopover === 'function' && !els.toastRegion.matches(':popover-open')) {
            try { els.toastRegion.showPopover(); } catch { /* ignore */ }
        }
        announceStatus(clean);

        let timerId = null;
        let hoveredOrFocused = false;
        const dismiss = (manageFocus = false) => {
            if (timerId) clearTimeout(timerId);
            const wasFocused = manageFocus && toast.contains(document.activeElement);
            const nextToast = toast.nextElementSibling || toast.previousElementSibling;
            toast.remove();
            if (els.toastRegion.children.length === 0 && typeof els.toastRegion.hidePopover === 'function') {
                try { els.toastRegion.hidePopover(); } catch { /* ignore */ }
            }
            if (wasFocused && nextToast) {
                nextToast.querySelector('button')?.focus();
            }
        };

        const scheduleHide = () => {
            if (durationMs <= 0 || hoveredOrFocused) return;
            if (timerId) clearTimeout(timerId);
            timerId = setTimeout(() => dismiss(false), durationMs);
        };

        toast.addEventListener('mouseenter', () => { hoveredOrFocused = true; if (timerId) clearTimeout(timerId); });
        toast.addEventListener('mouseleave', () => { hoveredOrFocused = false; scheduleHide(); });
        toast.addEventListener('focusin', () => { hoveredOrFocused = true; if (timerId) clearTimeout(timerId); });
        toast.addEventListener('focusout', () => { hoveredOrFocused = false; scheduleHide(); });
        closeBtn.addEventListener('click', () => dismiss(true));

        scheduleHide();
    }

    function openActionDialog({
        title = 'Confirm Action',
        message = '',
        confirmText = 'Confirm',
        danger = false,
        promptMode = false,
        label = 'Value',
        defaultValue = '',
        placeholder = ''
    }) {
        const dialog = els.actionModal;
        if (!dialog || typeof dialog.showModal !== 'function') {
            if (promptMode) return Promise.resolve(window.prompt(message || title, defaultValue));
            return Promise.resolve(window.confirm(message || title));
        }
        return new Promise((resolve) => {
            els.actionModalTitle.textContent = title;
            els.actionModalDesc.textContent = message;
            els.actionModalConfirmBtn.textContent = confirmText;
            els.actionModalConfirmBtn.className = danger ? 'btn btn-danger-outline' : 'btn btn-white';

            if (promptMode) {
                els.actionModalField.classList.remove('hidden');
                els.actionModalLabel.textContent = label;
                els.actionModalInput.value = defaultValue;
                els.actionModalInput.placeholder = placeholder;
            } else {
                els.actionModalField.classList.add('hidden');
                els.actionModalInput.value = '';
            }

            dialog.returnValue = '';
            const onClose = () => {
                dialog.removeEventListener('close', onClose);
                const ret = dialog.returnValue;
                dialog.returnValue = '';
                if (promptMode) {
                    resolve(ret === 'confirm' ? els.actionModalInput.value : null);
                } else {
                    resolve(ret === 'confirm');
                }
            };
            dialog.addEventListener('close', onClose);
            dialog.showModal();
            if (promptMode) {
                setTimeout(() => {
                    els.actionModalInput.focus();
                    els.actionModalInput.select();
                }, 0);
            }
        });
    }

    function openConfirmDialog(opts) {
        return openActionDialog({ ...opts, promptMode: false });
    }

    function openPromptDialog(opts) {
        return openActionDialog({ ...opts, promptMode: true });
    }

    function enableClosedByFallback(dialog) {
        if (!dialog || 'closedBy' in HTMLDialogElement.prototype) return;
        const isOutside = (ev) => {
            const r = dialog.getBoundingClientRect();
            return ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom;
        };
        let pressedOutside = false;
        dialog.addEventListener('pointerdown', (ev) => { pressedOutside = isOutside(ev); });
        dialog.addEventListener('pointerup', (ev) => {
            if (pressedOutside && isOutside(ev) && dialog.open) dialog.close();
        });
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

    function inferPacingProfile(minVal, maxVal) {
        const minN = Number(minVal ?? 0.25);
        const maxN = Number(maxVal ?? 0.65);
        const avg = (minN + maxN) / 2;
        if (avg <= 0.30) return 'fast';
        if (avg <= 0.85) return 'balanced';
        if (avg <= 2.10) return 'polite';
        return 'stealth';
    }

    function updateDrawerPlatformState() {
        if (els.seedInput) {
            els.seedInput.placeholder = PLATFORM_SEED_PLACEHOLDERS[appState.platform] || 'handle1, handle2';
        }
        const igLive = appState.platform === 'instagram' && appState.mode === 'live';
        if (els.queryInput) {
            els.queryInput.disabled = igLive;
        }
        if (els.searchQueryNote) {
            if (igLive) {
                els.searchQueryNote.textContent = 'Meta Graph API requires explicit Business/Creator seed handles — global keyword search is unsupported.';
                els.searchQueryNote.classList.remove('hidden');
            } else {
                els.searchQueryNote.textContent = '';
                els.searchQueryNote.classList.add('hidden');
            }
        }
        if (els.ambiguousInput && els.ambiguityTriageCheck) {
            els.ambiguousInput.disabled = !els.ambiguityTriageCheck.checked;
        }
    }

    function updateRailSummary() {
        const preset = appState.meta.presets.find(p => p.id === appState.presetId);
        const pName = preset ? preset.name.split('&')[0].trim() : appState.presetId;
        const workers = els.workersSlider.value;
        const depth = els.maxDepth.value || '2';
        const perNode = els.maxFollowing?.value || '12';
        const maxEnt = els.maxProfiles.value || '35';
        els.railSummary.textContent = `${workers} workers · ${pName}`;
        if (els.missionSummary) {
            els.missionSummary.textContent = `${pName} · ${workers} workers · depth ${depth} · ${perNode}/node · max ${maxEnt}`;
        }
    }

    function setDrawerOpen(open) {
        const dialog = els.configDrawer;
        if (!dialog) return;
        if (open) {
            updateDrawerPlatformState();
            if (!dialog.open && typeof dialog.showModal === 'function') {
                dialog.returnValue = '';
                dialog.showModal();
            }
        } else if (dialog.open) {
            dialog.close();
        }
    }

    function setMobileNavOpen(open) {
        els.navRail.classList.toggle('open', open);
        els.navBackdrop.classList.toggle('hidden', !open);
    }

    function buildConfigFromForm() {
        const pacing = PACING_PROFILES[els.pacingProfileSelect?.value || 'balanced'] || PACING_PROFILES.balanced;
        const approveT = Math.max(1, Math.min(100, Number(els.approveThresh.value || 45)));
        const reviewT = Math.max(0, Math.min(approveT, Number(els.reviewThresh.value ?? 20)));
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
            disambiguation_suffixes: appState.disambiguationSuffixes.length ? [...appState.disambiguationSuffixes] : [...DEFAULT_SUFFIXES],
            min_followers: Number(els.minFollowers.value || 0),
            max_followers: Number(els.maxFollowers.value || 5000000),
            approve_threshold: approveT,
            review_threshold: reviewT,
            hard_reject_blacklist: els.hardRejectCheck.checked,
            enable_ambiguity_triage: els.ambiguityTriageCheck.checked,
            workers: Number(els.workersSlider.value || 3),
            interval_min: pacing.min,
            interval_max: pacing.max,
            max_depth: Number(els.maxDepth.value || 2),
            max_following_per_node: Math.max(1, Math.min(50, Number(els.maxFollowing?.value || 12))),
            max_profiles: Number(els.maxProfiles.value || 35)
        };
    }

    function applyRunConfigToForm(cfg) {
        if (!cfg || typeof cfg !== 'object') return;
        appState.platform = cfg.platform || appState.platform;
        appState.presetId = cfg.preset_id || appState.presetId;
        if (els.presetSelect) els.presetSelect.value = appState.presetId;
        setExecutionMode(cfg.mode || appState.mode);
        renderPlatformControls();
        els.seedInput.value = (cfg.seed_handles || []).join(', ');
        els.queryInput.value = cfg.search_query || '';
        els.wlInput.value = (cfg.whitelist_keywords || []).join(', ');
        els.blInput.value = (cfg.blacklist_keywords || []).join(', ');
        els.domainsInput.value = (cfg.target_domains || []).join(', ');
        els.ambiguousInput.value = (cfg.ambiguous_tokens || []).join(', ');
        appState.disambiguationSuffixes = Array.isArray(cfg.disambiguation_suffixes) && cfg.disambiguation_suffixes.length
            ? [...cfg.disambiguation_suffixes]
            : [...DEFAULT_SUFFIXES];
        els.minFollowers.value = String(cfg.min_followers ?? 10);
        els.maxFollowers.value = String(cfg.max_followers ?? 5000000);
        els.approveThresh.value = String(cfg.approve_threshold ?? 45);
        els.reviewThresh.value = String(cfg.review_threshold ?? 20);
        els.hardRejectCheck.checked = cfg.hard_reject_blacklist !== false;
        els.ambiguityTriageCheck.checked = cfg.enable_ambiguity_triage !== false;
        els.workersSlider.value = String(cfg.workers ?? 3);
        els.workersValue.textContent = els.workersSlider.value;
        if (els.pacingProfileSelect) {
            els.pacingProfileSelect.value = inferPacingProfile(cfg.interval_min, cfg.interval_max);
        }
        els.maxDepth.value = String(cfg.max_depth ?? 2);
        if (els.maxFollowing) els.maxFollowing.value = String(cfg.max_following_per_node ?? 12);
        els.maxProfiles.value = String(cfg.max_profiles ?? 35);
        updateDrawerPlatformState();
        updateRailSummary();
    }

    function renderPresetOptions(selectedId = appState.presetId) {
        els.presetSelect.innerHTML = appState.meta.presets
            .map(p => `<option value="${escapeHtml(p.id)}">${escapeHtml(p.name)}${p.is_custom ? ' ★' : ''}</option>`)
            .join('');
        const target = appState.meta.presets.some(p => p.id === selectedId)
            ? selectedId
            : (appState.meta.presets[0]?.id || 'ai-ml');
        els.presetSelect.value = target;
        appState.presetId = target;
        updatePresetActionState();
    }

    function updatePresetActionState() {
        const cur = appState.meta.presets.find(p => p.id === appState.presetId);
        if (els.deletePresetBtn) els.deletePresetBtn.disabled = !(cur && cur.is_custom);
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
        appState.disambiguationSuffixes = Array.isArray(preset.disambiguation_suffixes) && preset.disambiguation_suffixes.length
            ? [...preset.disambiguation_suffixes]
            : [...DEFAULT_SUFFIXES];
        updatePresetActionState();
        updateDrawerPlatformState();
        updateRailSummary();
    }

    function renderPlatformControls() {
        els.platformPills.replaceChildren();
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
        updateDrawerPlatformState();
        renderModeBanner();
    }

    function renderModeBanner() {
        const platMeta = appState.meta.platforms.find(p => p.id === appState.platform) || { id: appState.platform, name: appState.platform.toUpperCase(), requires_auth_live: true };
        const platName = platMeta.name || appState.platform.toUpperCase();
        const keyCount = appState.credentials.filter(c => c.platform === appState.platform).length;

        if (appState.mode === 'demo') {
            els.modeBanner.className = 'mode-banner mode-banner-demo';
            els.modeBannerText.textContent = `Demo Mode active on ${platName} — simulating parallel workers and graph discovery offline (zero API keys required).`;
            els.bannerOpenVaultBtn.classList.add('hidden');
            els.bannerSwitchModeBtn.textContent = 'Switch to Live API';
            els.bannerSwitchModeBtn.className = 'btn btn-outline btn-sm';
            return;
        }

        if (!platMeta.requires_auth_live) {
            els.modeBanner.className = 'mode-banner mode-banner-live';
            if (!appState.backendOnline && appState.platform === 'github') {
                els.modeBannerText.textContent = 'Live API ready on GitHub (Browser Mode) — public REST endpoints active (60 req/hr unauthenticated). For 5,000 req/hr with a PAT and SQLite persistence, clone and run locally.';
            } else {
                els.modeBannerText.textContent = `Live API ready on ${platName} — public endpoints active with zero API keys needed. Press Start to query live accounts, or use Demo Mode to test offline.`;
            }
            els.bannerOpenVaultBtn.classList.add('hidden');
            els.bannerSwitchModeBtn.textContent = 'Try Demo Mode';
            els.bannerSwitchModeBtn.className = 'btn btn-outline btn-sm';
            return;
        }

        if (!appState.backendOnline) {
            els.modeBanner.className = 'mode-banner mode-banner-warn';
            els.modeBannerText.textContent = `Live API on ${platName} requires the local Python/Docker backend. Switch to Bluesky or GitHub for key-free browser live mode, or click Demo Mode to test right away.`;
            els.bannerOpenVaultBtn.classList.add('hidden');
            els.bannerSwitchModeBtn.textContent = 'Try Demo Mode';
            els.bannerSwitchModeBtn.className = 'btn btn-white btn-sm';
            return;
        }

        if (keyCount === 0) {
            els.modeBanner.className = 'mode-banner mode-banner-warn';
            els.modeBannerText.textContent = `Live API on ${platName} needs an API key in Credential Vault. Add a key or switch to Demo Mode to test everything without keys.`;
            els.bannerOpenVaultBtn.classList.remove('hidden');
            els.bannerSwitchModeBtn.textContent = 'Try Demo Mode';
            els.bannerSwitchModeBtn.className = 'btn btn-white btn-sm';
        } else {
            els.modeBanner.className = 'mode-banner mode-banner-live';
            els.modeBannerText.textContent = `Live API ready on ${platName} — ${keyCount} credential slot(s) configured in Vault. Press Start to begin live discovery.`;
            els.bannerOpenVaultBtn.classList.add('hidden');
            els.bannerSwitchModeBtn.textContent = 'Try Demo Mode';
            els.bannerSwitchModeBtn.className = 'btn btn-outline btn-sm';
        }
    }

    function setExecutionMode(newMode) {
        appState.mode = newMode === 'demo' ? 'demo' : 'live';
        els.modeSegmented.querySelectorAll('.seg-btn').forEach(b => {
            b.classList.toggle('active', b.dataset.mode === appState.mode);
        });
        updateDrawerPlatformState();
        renderModeBanner();
    }

    function updateControlButtons(status) {
        const st = status || 'idle';
        els.statusBadge.className = `status-pill pill-${st}`;
        const txtEl = els.statusBadge.querySelector('.status-text');
        if (txtEl) txtEl.textContent = st.toUpperCase();
        const running = st === 'running';
        const paused = st === 'paused';
        els.startBtn.disabled = running || paused;
        els.pauseBtn.disabled = !(running || paused);
        els.pauseBtn.textContent = paused ? 'Resume' : 'Pause';
        els.stopBtn.disabled = !(running || paused);
        const hasRun = Boolean(appState.currentRunId || els.runHistorySelect?.value);
        if (els.rescoreFromProfilesBtn) els.rescoreFromProfilesBtn.disabled = !appState.currentRunId;
        if (els.rescoreFromReviewBtn) els.rescoreFromReviewBtn.disabled = !appState.currentRunId;
        if (els.drawerRescoreBtn) els.drawerRescoreBtn.disabled = !appState.currentRunId;
        if (els.deleteRunBtn) els.deleteRunBtn.disabled = !hasRun;
    }

    async function refreshRunHistory() {
        let runs = [];
        try {
            if (appState.backendOnline) {
                const res = await apiJson('/api/runs');
                runs = res.runs || [];
            } else {
                runs = window.SocialGraphDemoEngine.listRuns();
            }
        } catch {
            runs = [];
        }
        const cur = appState.currentRunId || '';
        els.runHistorySelect.innerHTML = '<option value="">Current / New Run</option>' + runs.map(r => {
            const label = `${String(r.id).slice(0, 8)} · ${String(r.platform || '').toUpperCase()} (${r.mode}) · ${r.unique_profiles}`;
            return `<option value="${escapeHtml(r.id)}">${escapeHtml(label)}</option>`;
        }).join('');
        els.runHistorySelect.value = runs.some(r => r.id === cur) ? cur : '';
        if (els.deleteRunBtn) els.deleteRunBtn.disabled = !appState.currentRunId;
        if (els.deleteAllRunsBtn) els.deleteAllRunsBtn.disabled = runs.length === 0;
        await refreshMasterCount();
    }

    async function refreshMasterCount() {
        let count = 0;
        try {
            if (appState.backendOnline) {
                const res = await apiJson('/api/runs/master?status=approved');
                count = res.unique_count || 0;
            } else {
                count = window.SocialGraphDemoEngine.getMasterProfiles('approved', '').unique_count || 0;
            }
        } catch {
            count = 0;
        }
        if (els.masterCountBadge) els.masterCountBadge.textContent = `Master: ${count}`;
        if (els.exportMasterCsvBtn) els.exportMasterCsvBtn.disabled = count === 0;
        if (els.exportMasterJsonBtn) els.exportMasterJsonBtn.disabled = count === 0;
    }

    async function handleDeleteRun() {
        const targetId = els.runHistorySelect.value || appState.currentRunId;
        if (!targetId) return;
        const confirmed = await openConfirmDialog({
            title: 'Delete Saved Run',
            message: `Delete saved run ${targetId} and all of its indexed profiles and edges?`,
            confirmText: 'Delete Run',
            danger: true
        });
        if (!confirmed) return;
        try {
            if (appState.pollTimer) {
                clearInterval(appState.pollTimer);
                appState.pollTimer = null;
            }
            if (appState.backendOnline) {
                await apiJson(`/api/runs/${targetId}`, { method: 'DELETE' });
            } else {
                window.SocialGraphDemoEngine.deleteRun(targetId);
            }
            if (appState.currentRunId === targetId) {
                appState.currentRunId = null;
                await handleNewSearch();
            } else {
                await refreshRunHistory();
            }
            showToast(`Deleted run ${targetId}.`, 'success');
        } catch (err) {
            showToast(`Delete failed: ${err.message}`, 'error');
        }
    }

    async function handleDeleteAllRuns() {
        const confirmed = await openConfirmDialog({
            title: 'Clear All Saved Runs',
            message: 'Delete ALL saved discovery runs, profiles, and graphs? This cannot be undone.',
            confirmText: 'Clear All Runs',
            danger: true
        });
        if (!confirmed) return;
        try {
            if (appState.pollTimer) {
                clearInterval(appState.pollTimer);
                appState.pollTimer = null;
            }
            if (appState.backendOnline) {
                await apiJson('/api/runs', { method: 'DELETE' });
            } else {
                window.SocialGraphDemoEngine.deleteAllRuns();
            }
            appState.currentRunId = null;
            await handleNewSearch();
            showToast('All saved discovery runs cleared.', 'success');
        } catch (err) {
            showToast(`Clear runs failed: ${err.message}`, 'error');
        }
    }

    async function handleMasterExport(fmt) {
        if (appState.backendOnline) {
            window.open(`/api/runs/master?status=approved&format=${fmt}`, '_blank');
        } else {
            const list = window.SocialGraphDemoEngine.getMasterProfiles('approved', '').profiles;
            if (fmt === 'json') downloadTextFile('socialgraph_master.json', JSON.stringify(list, null, 2), 'application/json');
            else downloadTextFile('socialgraph_master.csv', window.SocialGraphDemoEngine.toCsv(list), 'text/csv');
        }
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
        els.progressText.textContent = `${unique} / ${cap} entities (${pct}%)`;

        els.workersSummary.textContent = workers.length
            ? `Active pool: ${workers.length} thread(s)`
            : `Configured: ${els.workersSlider.value}`;

        if (!workers.length) {
            els.workersGrid.innerHTML = '<p class="empty-msg">Press Start to spawn parallel discovery workers.</p>';
        } else {
            els.workersGrid.innerHTML = workers.map(w => `
                <div class="worker-row">
                    <div>
                        <strong class="mono">${escapeHtml(w.worker_id)}</strong>
                        <span class="muted"> · ${escapeHtml(w.slot_label || '-')}</span>
                    </div>
                    <div>
                        <span class="mono muted">${w.current_handle ? `@${escapeHtml(w.current_handle)}` : `${w.processed_count} saved`}</span>
                        <span class="status-tag status-${w.state === 'fetching' ? 'approved' : (w.state === 'paused' || w.state === 'rate_limited' ? 'review' : 'rejected')}">${escapeHtml(w.state)}</span>
                    </div>
                </div>
            `).join('');
        }

        if (!logs.length) {
            els.logsStream.innerHTML = '<p class="empty-msg">Awaiting execution telemetry...</p>';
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
            els.profilesBody.innerHTML = '<tr><td colspan="7" class="empty-cell">No entities match the active filter.</td></tr>';
            return;
        }
        els.profilesBody.innerHTML = profiles.map(p => {
            const status = p.effective_status || p.status;
            const hubBadge = (p.in_degree || 0) >= 2 ? `<span class="signal-pill signal-hub">Hub &times;${p.in_degree}</span>` : '';
            const wlPills = (p.matched_whitelist || []).slice(0, 4).map(k => `<span class="signal-pill">${escapeHtml(k)}</span>`).join('');
            const flagPills = (p.ambiguity_flags || []).map(f => `<span class="signal-pill signal-warn">${escapeHtml(f)}</span>`).join('');
            const blPills = (p.matched_blacklist || []).map(b => `<span class="signal-pill signal-bad">-${escapeHtml(b)}</span>`).join('');
            return `
                <tr>
                    <td>
                        <a class="profile-link" href="${escapeHtml(safeUrl(p.profile_url))}" target="_blank" rel="noopener noreferrer">@${escapeHtml(p.handle)}</a>
                        <div>${escapeHtml(p.display_name || '')}</div>
                        <div class="bio-snippet">${escapeHtml(p.bio || '')}</div>
                    </td>
                    <td class="mono">${p.followers != null ? Number(p.followers).toLocaleString() : '—'}</td>
                    <td class="mono">${p.depth ?? 0}</td>
                    <td class="mono">
                        <strong>${p.score}</strong>
                        <div class="score-bar"><span style="width:${p.score}%"></span></div>
                    </td>
                    <td><div class="pill-list">${hubBadge}${wlPills}${flagPills}${blPills}</div></td>
                    <td><span class="status-tag status-${status}">${status === 'review' ? 'Triage' : status}</span></td>
                    <td>
                        <div class="table-actions">
                            <button type="button" class="btn btn-outline btn-sm" data-inline-review="approved" data-pid="${p.id}"${status === 'approved' ? ' disabled' : ''}>Approve</button>
                            <button type="button" class="btn btn-danger-outline btn-sm" data-inline-review="rejected" data-pid="${p.id}"${status === 'rejected' ? ' disabled' : ''}>Reject</button>
                        </div>
                    </td>
                </tr>
            `;
        }).join('');

        els.profilesBody.querySelectorAll('[data-inline-review]').forEach(btn => {
            btn.addEventListener('click', () => handleReviewAction(Number(btn.dataset.pid), btn.dataset.inlineReview));
        });
    }

    function focusTriageCard(nextIdx) {
        const cards = [...els.reviewList.querySelectorAll('.review-card')];
        if (!cards.length) {
            appState.triageFocusIdx = 0;
            return;
        }
        const clamped = Math.max(0, Math.min(cards.length - 1, nextIdx));
        appState.triageFocusIdx = clamped;
        cards.forEach((c, i) => c.classList.toggle('kbd-focused', i === clamped));
        cards[clamped]?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    }

    function renderReviewQueue(profiles) {
        const pending = profiles.filter(p => (p.effective_status || p.status) === 'review');
        appState.reviewProfiles = pending;
        appState.triageFocusIdx = Math.min(appState.triageFocusIdx, Math.max(0, pending.length - 1));
        const highCount = pending.filter(p => Number(p.score) >= 40).length;
        els.approveAllReviewBtn.textContent = `Approve All (${pending.length})`;
        els.approveAllReviewBtn.disabled = pending.length === 0;
        els.approveHighReviewBtn.textContent = `Approve ≥ 40 (${highCount})`;
        els.approveHighReviewBtn.disabled = highCount === 0;
        els.rejectAllReviewBtn.disabled = pending.length === 0;

        if (!pending.length) {
            els.reviewList.innerHTML = '<p class="empty-msg">Triage queue is clear.</p>';
            return;
        }
        els.reviewList.innerHTML = pending.map((p, idx) => {
            const hub = (p.in_degree || 0) >= 2 ? `<span class="signal-pill signal-hub">Hub &times;${p.in_degree}</span>` : '';
            const flags = (p.ambiguity_flags || []).map(f => `<span class="signal-pill signal-warn">${escapeHtml(f)}</span>`).join('');
            const wl = (p.matched_whitelist || []).map(k => `<span class="signal-pill">+${escapeHtml(k)}</span>`).join('');
            return `
                <article class="review-card${idx === appState.triageFocusIdx ? ' kbd-focused' : ''}" data-pid="${p.id}" data-idx="${idx}">
                    <div class="review-card-head">
                        <div>
                            <a class="profile-link" href="${escapeHtml(safeUrl(p.profile_url))}" target="_blank" rel="noopener noreferrer">@${escapeHtml(p.handle)}</a>
                            <div><strong>${escapeHtml(p.display_name || p.handle)}</strong> · <span class="mono muted">${p.followers != null ? `${Number(p.followers).toLocaleString()} followers` : 'N/A'}</span></div>
                        </div>
                        <span class="status-tag status-review">Score ${p.score}</span>
                    </div>
                    <div class="bio-snippet">${escapeHtml(p.bio || 'No bio provided.')}</div>
                    <div class="pill-list">${hub}${flags}${wl}</div>
                    <div class="muted">${escapeHtml((p.reasons || []).join(' · '))}</div>
                    <div class="review-actions">
                        <button type="button" class="btn btn-white btn-sm" data-review="approved">Approve</button>
                        <button type="button" class="btn btn-danger-outline btn-sm" data-review="rejected">Reject</button>
                        <button type="button" class="btn btn-outline btn-sm" data-add-wl="${escapeHtml(p.handle)}">+ Whitelist</button>
                        <button type="button" class="btn btn-ghost btn-sm" data-add-bl="${escapeHtml(p.handle)}">+ Blacklist</button>
                    </div>
                </article>
            `;
        }).join('');

        els.reviewList.querySelectorAll('.review-card').forEach(card => {
            const pid = Number(card.dataset.pid);
            const idx = Number(card.dataset.idx);
            card.addEventListener('click', (ev) => {
                if (!ev.target.closest('button, a')) focusTriageCard(idx);
            });
            card.querySelectorAll('[data-review]').forEach(btn => {
                btn.addEventListener('click', () => handleReviewAction(pid, btn.dataset.review));
            });
            card.querySelector('[data-add-wl]')?.addEventListener('click', async () => {
                const tok = await openPromptDialog({
                    title: 'Add Whitelist Keyword',
                    message: 'Append a keyword token to the active run whitelist and approve this entity (leave blank to approve only).',
                    label: 'Whitelist Keyword',
                    placeholder: 'e.g. robotics',
                    confirmText: 'Apply & Approve'
                });
                if (tok === null) return;
                handleReviewAction(pid, 'approved', tok.trim(), '');
            });
            card.querySelector('[data-add-bl]')?.addEventListener('click', async () => {
                const tok = await openPromptDialog({
                    title: 'Add Blacklist Keyword',
                    message: 'Append a keyword token to the active run blacklist and reject this entity (leave blank to reject only).',
                    label: 'Blacklist Keyword',
                    placeholder: 'e.g. airdrop',
                    confirmText: 'Apply & Reject',
                    danger: true
                });
                if (tok === null) return;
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
        await refreshRunHistory();
    }

    async function handleBulkReview(decision, minScore = null) {
        if (!appState.currentRunId) return;
        const search = els.reviewSearchInput.value.trim();
        try {
            if (appState.backendOnline) {
                await apiJson(`/api/runs/${appState.currentRunId}/review/bulk`, {
                    method: 'POST',
                    body: JSON.stringify({
                        decision,
                        source_status: 'review',
                        min_score: minScore,
                        search
                    })
                });
            } else {
                window.SocialGraphDemoEngine.bulkReview(appState.currentRunId, decision, {
                    sourceStatus: 'review',
                    minScore,
                    search
                });
            }
            await refreshActiveRun();
            await refreshRunHistory();
            showToast(`Bulk ${decision} applied.`, 'success');
        } catch (err) {
            showToast(`Bulk action failed: ${err.message}`, 'error');
        }
    }

    async function handleRescoreActiveRun(clearOverrides = false) {
        if (!appState.currentRunId) return;
        const config = buildConfigFromForm();
        try {
            let res;
            if (appState.backendOnline) {
                res = await apiJson(`/api/runs/${appState.currentRunId}/rescore`, {
                    method: 'POST',
                    body: JSON.stringify({ config, clear_overrides: clearOverrides })
                });
            } else {
                res = window.SocialGraphDemoEngine.rescoreRun(appState.currentRunId, config, clearOverrides);
            }
            await refreshActiveRun();
            await refreshRunHistory();
            showToast(`Re-scored ${res?.rescored_count ?? 0} cached profile(s) with zero API quota.`, 'success');
        } catch (err) {
            showToast(`Re-score failed: ${err.message}`, 'error');
        }
    }

    // Graph Canvas
    function layoutGraphNodes(nodes) {
        const w = els.graphCanvas.clientWidth || 760;
        const h = els.graphCanvas.clientHeight || 500;
        const cx = (w - 50) / 2;
        const cy = (h - 38) / 2;
        const maxR = Math.max(85, Math.min(w - 170, h - 96) * 0.44);
        const byDepth = new Map();
        nodes.forEach(n => {
            const d = n.depth || 0;
            if (!byDepth.has(d)) byDepth.set(d, []);
            byDepth.get(d).push(n);
        });
        for (const [depth, list] of byDepth.entries()) {
            const radius = depth === 0 ? Math.min(72, list.length * 22) : Math.min(maxR, depth * 116);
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

    function getVisibleGraphData() {
        const hideRejected = els.hideRejectedGraph.checked;
        const nodes = appState.graphData.nodes.filter(n => !hideRejected || n.status !== 'rejected');
        const visibleIds = new Set(nodes.map(n => n.id));
        const edges = appState.graphData.edges.filter(e => visibleIds.has(e.source) && visibleIds.has(e.target));
        return { nodes, edges };
    }

    function drawGraph() {
        const canvas = els.graphCanvas;
        const { nodes, edges } = getVisibleGraphData();
        els.graphStats.textContent = `${nodes.length} nodes · ${edges.length} edges`;
        if (els.exportGraphSvgBtn) els.exportGraphSvgBtn.disabled = nodes.length === 0;
        if (els.exportGraphPngBtn) els.exportGraphPngBtn.disabled = nodes.length === 0;

        const rect = canvas.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        const dpr = window.devicePixelRatio || 1;
        canvas.width = Math.round(rect.width * dpr);
        canvas.height = Math.round(rect.height * dpr);
        const ctx = canvas.getContext('2d');
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, rect.width, rect.height);

        layoutGraphNodes(nodes);
        const query = appState.graphSearch.trim().toLowerCase();

        ctx.save();
        ctx.translate(appState.graphTransform.x, appState.graphTransform.y);
        ctx.scale(appState.graphTransform.scale, appState.graphTransform.scale);

        ctx.strokeStyle = 'rgba(255, 255, 255, 0.14)';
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

        const colors = { approved: '#22c55e', review: '#eab308', rejected: '#ef4444' };
        nodes.forEach(n => {
            const pos = appState.graphLayout.get(n.id);
            if (!pos) return;
            const inDeg = n.in_degree || 0;
            const isHub = inDeg >= 2;
            const isMatch = query && (
                String(n.handle || '').toLowerCase().includes(query) ||
                String(n.display_name || '').toLowerCase().includes(query)
            );
            const r = n.depth === 0 ? 8 : Math.min(9.5, 5.5 + Math.min(4, inDeg) * 0.85);
            if (isMatch) {
                ctx.beginPath();
                ctx.arc(pos.x, pos.y, r + 5, 0, Math.PI * 2);
                ctx.strokeStyle = '#facc15';
                ctx.lineWidth = 2;
                ctx.stroke();
            }
            ctx.beginPath();
            ctx.arc(pos.x, pos.y, r, 0, Math.PI * 2);
            ctx.fillStyle = colors[n.status] || '#8a8a93';
            ctx.fill();
            if (n.depth === 0 || isHub) {
                ctx.lineWidth = 2;
                ctx.strokeStyle = n.depth === 0 ? '#60a5fa' : '#38bdf8';
                ctx.stroke();
            }
            ctx.fillStyle = isMatch ? '#ffffff' : '#d4d4d8';
            ctx.font = isMatch ? 'bold 10.5px ui-monospace, monospace' : '10px ui-monospace, monospace';
            ctx.fillText(`@${n.handle}`, pos.x + r + 4, pos.y + 3);
        });
        ctx.restore();
    }

    function zoomGraphBy(factor) {
        const rect = els.graphCanvas.getBoundingClientRect();
        const cx = (rect.width || 760) / 2;
        const cy = (rect.height || 500) / 2;
        const prevScale = appState.graphTransform.scale;
        const nextScale = Math.max(0.4, Math.min(2.5, prevScale * factor));
        const ratio = nextScale / prevScale;
        appState.graphTransform.x = cx - (cx - appState.graphTransform.x) * ratio;
        appState.graphTransform.y = cy - (cy - appState.graphTransform.y) * ratio;
        appState.graphTransform.scale = nextScale;
        drawGraph();
    }

    function focusGraphSearchNode() {
        const q = appState.graphSearch.trim().toLowerCase();
        if (!q) return;
        const { nodes } = getVisibleGraphData();
        layoutGraphNodes(nodes);
        const match = nodes.find(n =>
            String(n.handle || '').toLowerCase().includes(q) ||
            String(n.display_name || '').toLowerCase().includes(q)
        );
        if (!match) {
            showToast(`No visible node matching "${appState.graphSearch.trim()}".`, 'warn');
            return;
        }
        const pos = appState.graphLayout.get(match.id);
        const rect = els.graphCanvas.getBoundingClientRect();
        if (pos && rect.width && rect.height) {
            appState.graphTransform.scale = 1.25;
            appState.graphTransform.x = rect.width / 2 - pos.x * 1.25;
            appState.graphTransform.y = rect.height / 2 - pos.y * 1.25;
            drawGraph();
        }
    }

    function exportGraphSvg() {
        const { nodes, edges } = getVisibleGraphData();
        if (!nodes.length) return;
        layoutGraphNodes(nodes);

        const pad = 70;
        let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
        nodes.forEach(n => {
            const p = appState.graphLayout.get(n.id);
            if (!p) return;
            minX = Math.min(minX, p.x);
            minY = Math.min(minY, p.y);
            maxX = Math.max(maxX, p.x + 120);
            maxY = Math.max(maxY, p.y + 20);
        });
        const width = Math.max(820, Math.round(maxX - minX + pad * 2));
        const height = Math.max(540, Math.round(maxY - minY + pad * 2));
        const ox = pad - minX;
        const oy = pad - minY;
        const colors = { approved: '#22c55e', review: '#eab308', rejected: '#ef4444' };

        const edgeSvg = edges.map(e => {
            const s = appState.graphLayout.get(e.source);
            const t = appState.graphLayout.get(e.target);
            if (!s || !t) return '';
            return `<line x1="${(s.x + ox).toFixed(1)}" y1="${(s.y + oy).toFixed(1)}" x2="${(t.x + ox).toFixed(1)}" y2="${(t.y + oy).toFixed(1)}" stroke="rgba(255,255,255,0.16)" stroke-width="1"/>`;
        }).join('');

        const nodeSvg = nodes.map(n => {
            const pos = appState.graphLayout.get(n.id);
            if (!pos) return '';
            const cx = (pos.x + ox).toFixed(1);
            const cy = (pos.y + oy).toFixed(1);
            const inDeg = n.in_degree || 0;
            const isHub = inDeg >= 2;
            const r = (n.depth === 0 ? 8 : Math.min(9.5, 5.5 + Math.min(4, inDeg) * 0.85)).toFixed(1);
            const fill = colors[n.status] || '#8a8a93';
            const ring = (n.depth === 0 || isHub)
                ? ` stroke="${n.depth === 0 ? '#60a5fa' : '#38bdf8'}" stroke-width="2"`
                : '';
            const tx = (pos.x + ox + Number(r) + 4).toFixed(1);
            const ty = (pos.y + oy + 3).toFixed(1);
            return `<circle cx="${cx}" cy="${cy}" r="${r}" fill="${fill}"${ring}/><text x="${tx}" y="${ty}" fill="#d4d4d8" font-family="ui-monospace, Menlo, Consolas, monospace" font-size="10">@${escapeHtml(n.handle)}</text>`;
        }).join('');

        const runTag = appState.currentRunId || 'snapshot';
        const svg = `<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">\n<rect width="100%" height="100%" fill="#060608"/>\n<g>${edgeSvg}</g>\n<g>${nodeSvg}</g>\n<rect x="14" y="${height - 36}" width="380" height="24" rx="5" fill="#0a0a0c" stroke="rgba(255,255,255,0.12)"/>\n<text x="24" y="${height - 20}" fill="#9898a2" font-family="ui-monospace, Menlo, Consolas, monospace" font-size="10">SocialGraph · ${escapeHtml(runTag)} · ${nodes.length} nodes · ${edges.length} edges</text>\n</svg>`;
        downloadTextFile(`socialgraph_topology_${runTag}.svg`, svg, 'image/svg+xml');
        showToast('Exported graph topology SVG.', 'success');
    }

    function exportGraphPng() {
        const { nodes, edges } = getVisibleGraphData();
        if (!nodes.length) return;
        layoutGraphNodes(nodes);

        const rect = els.graphCanvas.getBoundingClientRect();
        const w = Math.max(820, Math.round(rect.width || 820));
        const h = Math.max(520, Math.round(rect.height || 520));
        const scale = 2;
        const off = document.createElement('canvas');
        off.width = w * scale;
        off.height = h * scale;
        const ctx = off.getContext('2d');
        ctx.setTransform(scale, 0, 0, scale, 0, 0);

        ctx.fillStyle = '#060608';
        ctx.fillRect(0, 0, w, h);
        ctx.fillStyle = 'rgba(255,255,255,0.06)';
        for (let gx = 10; gx < w; gx += 20) {
            for (let gy = 10; gy < h; gy += 20) {
                ctx.fillRect(gx, gy, 1, 1);
            }
        }

        ctx.save();
        ctx.translate(appState.graphTransform.x, appState.graphTransform.y);
        ctx.scale(appState.graphTransform.scale, appState.graphTransform.scale);

        ctx.strokeStyle = 'rgba(255, 255, 255, 0.15)';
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

        const colors = { approved: '#22c55e', review: '#eab308', rejected: '#ef4444' };
        nodes.forEach(n => {
            const pos = appState.graphLayout.get(n.id);
            if (!pos) return;
            const inDeg = n.in_degree || 0;
            const isHub = inDeg >= 2;
            const r = n.depth === 0 ? 8 : Math.min(9.5, 5.5 + Math.min(4, inDeg) * 0.85);
            ctx.beginPath();
            ctx.arc(pos.x, pos.y, r, 0, Math.PI * 2);
            ctx.fillStyle = colors[n.status] || '#8a8a93';
            ctx.fill();
            if (n.depth === 0 || isHub) {
                ctx.lineWidth = 2;
                ctx.strokeStyle = n.depth === 0 ? '#60a5fa' : '#38bdf8';
                ctx.stroke();
            }
            ctx.fillStyle = '#d4d4d8';
            ctx.font = '10px ui-monospace, monospace';
            ctx.fillText(`@${n.handle}`, pos.x + r + 4, pos.y + 3);
        });
        ctx.restore();

        const runTag = appState.currentRunId || 'snapshot';
        ctx.fillStyle = 'rgba(10, 10, 12, 0.92)';
        ctx.fillRect(12, h - 34, 340, 22);
        ctx.strokeStyle = 'rgba(255,255,255,0.12)';
        ctx.strokeRect(12, h - 34, 340, 22);
        ctx.fillStyle = '#9898a2';
        ctx.font = '10px ui-monospace, monospace';
        ctx.fillText(`SocialGraph · ${runTag} · ${nodes.length} nodes · ${edges.length} edges`, 20, h - 19);

        off.toBlob((blob) => {
            if (!blob) return;
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `socialgraph_topology_${runTag}.png`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            URL.revokeObjectURL(url);
            showToast('Exported graph topology PNG.', 'success');
        }, 'image/png');
    }

    async function refreshActiveRun() {
        if (!appState.currentRunId) return;
        if (appState.refreshInFlight) {
            appState.refreshQueued = true;
            return;
        }
        appState.refreshInFlight = true;
        try {
            let runObj, workers, logs, profiles, reviewProfiles, graph;
            const statusF = els.profileStatus.value;
            const searchF = els.profileSearch.value;
            const sortF = els.profileSort.value;
            const revSearch = els.reviewSearchInput.value;
            const revSort = els.reviewSortSelect.value;

            if (appState.backendOnline) {
                const [runRes, profRes, revRes, logRes, graphRes] = await Promise.all([
                    apiJson(`/api/runs/${appState.currentRunId}`),
                    apiJson(`/api/runs/${appState.currentRunId}/profiles?status=${encodeURIComponent(statusF)}&search=${encodeURIComponent(searchF)}&sort=${encodeURIComponent(sortF)}`),
                    apiJson(`/api/runs/${appState.currentRunId}/profiles?status=review&search=${encodeURIComponent(revSearch)}&sort=${encodeURIComponent(revSort)}`),
                    apiJson(`/api/runs/${appState.currentRunId}/logs?limit=120`),
                    apiJson(`/api/runs/${appState.currentRunId}/graph`)
                ]);
                runObj = runRes.run;
                workers = runRes.workers || [];
                profiles = profRes.profiles || [];
                reviewProfiles = revRes.profiles || [];
                logs = logRes.logs || [];
                graph = graphRes;
            } else {
                const res = window.SocialGraphDemoEngine.getRun(appState.currentRunId);
                runObj = res?.run;
                workers = res?.workers || [];
                profiles = window.SocialGraphDemoEngine.getProfiles(appState.currentRunId, statusF, searchF, sortF);
                reviewProfiles = window.SocialGraphDemoEngine.getProfiles(appState.currentRunId, 'review', revSearch, revSort);
                logs = window.SocialGraphDemoEngine.getLogs(appState.currentRunId);
                graph = window.SocialGraphDemoEngine.getGraph(appState.currentRunId);
            }

            if (!runObj) return;
            appState.profiles = profiles;
            appState.graphData = graph;
            updateControlButtons(runObj.status);
            renderOverview(runObj, workers, logs);
            renderProfilesTable(profiles);
            renderReviewQueue(reviewProfiles);
            drawGraph();

            if (['completed', 'stopped', 'error'].includes(runObj.status) && appState.pollTimer) {
                clearInterval(appState.pollTimer);
                appState.pollTimer = null;
                refreshRunHistory();
            }
            if (['completed', 'stopped', 'error'].includes(runObj.status)) {
                refreshMasterCount();
            }
        } finally {
            appState.refreshInFlight = false;
            if (appState.refreshQueued) {
                appState.refreshQueued = false;
                refreshActiveRun();
            }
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
        try {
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
            await refreshRunHistory();
            showToast(`Started ${config.platform.toUpperCase()} (${config.mode}) discovery run.`, 'info');
        } catch (err) {
            showToast(`Unable to start run: ${err.message}`, 'error');
        }
    }

    async function handlePauseResume() {
        if (!appState.currentRunId) return;
        const isPaused = els.statusBadge.querySelector('.status-text')?.textContent === 'PAUSED';
        const action = isPaused ? 'resume' : 'pause';
        try {
            if (appState.backendOnline) {
                await apiJson(`/api/runs/${appState.currentRunId}/${action}`, { method: 'POST', body: '{}' });
            } else {
                window.SocialGraphDemoEngine.action(appState.currentRunId, action);
            }
            if (action === 'resume') startPolling();
            await refreshActiveRun();
            await refreshRunHistory();
            showToast(action === 'resume' ? 'Discovery run resumed.' : 'Discovery run paused.', 'info');
        } catch (err) {
            showToast(`Action failed: ${err.message}`, 'error');
        }
    }

    async function handleStop() {
        if (!appState.currentRunId) return;
        try {
            if (appState.backendOnline) {
                await apiJson(`/api/runs/${appState.currentRunId}/stop`, { method: 'POST', body: '{}' });
            } else {
                window.SocialGraphDemoEngine.action(appState.currentRunId, 'stop');
            }
            await refreshActiveRun();
            await refreshRunHistory();
            showToast('Discovery run stopped.', 'warn');
        } catch (err) {
            showToast(`Stop failed: ${err.message}`, 'error');
        }
    }

    async function handleNewSearch() {
        const curText = els.statusBadge.querySelector('.status-text')?.textContent;
        if (appState.currentRunId && ['RUNNING', 'PAUSED'].includes(curText)) {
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
        if (els.runHistorySelect) els.runHistorySelect.value = '';
        updateControlButtons('idle');
        renderOverview(null, [], []);
        renderProfilesTable([]);
        renderReviewQueue([]);
        drawGraph();
        await refreshRunHistory();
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
            if (fmt === 'json') downloadTextFile(`socialgraph_${appState.currentRunId}.json`, JSON.stringify(list, null, 2), 'application/json');
            else downloadTextFile(`socialgraph_${appState.currentRunId}.csv`, window.SocialGraphDemoEngine.toCsv(list), 'text/csv');
        }
    }

    // Relationship Audit (Followers vs. Following)
    async function refreshSnapshots() {
        let snaps = [];
        if (appState.backendOnline) {
            const res = await apiJson('/api/audit/snapshots');
            snaps = res.snapshots || [];
        } else {
            snaps = window.SocialGraphDemoEngine.listSnapshots();
        }
        els.auditSnapshotSelect.innerHTML = '<option value="">None (Current diff only)</option>' + snaps.map(s => {
            const dt = new Date((s.created_at || 0) * 1000).toLocaleString();
            return `<option value="${escapeHtml(s.id)}">${escapeHtml(s.account_label)} (${escapeHtml(s.platform)}) · ${s.followers_count} followers · ${dt}</option>`;
        }).join('');

        if (!snaps.length) {
            els.auditSnapshotsList.innerHTML = '<p class="empty-msg">No snapshots saved yet. Run an audit and click Save Snapshot to track future unfollows.</p>';
        } else {
            els.auditSnapshotsList.innerHTML = snaps.map(s => {
                const dt = new Date((s.created_at || 0) * 1000).toLocaleString();
                return `
                    <div class="snapshot-row">
                        <div>
                            <strong>${escapeHtml(s.account_label)}</strong>
                            <span class="mono muted"> · ${escapeHtml(s.platform.toUpperCase())} · ${s.followers_count} followers / ${s.following_count} following · ${dt}</span>
                        </div>
                        <button type="button" class="btn btn-danger-outline btn-sm" data-del-snap="${escapeHtml(s.id)}">Delete</button>
                    </div>
                `;
            }).join('');
            els.auditSnapshotsList.querySelectorAll('[data-del-snap]').forEach(btn => {
                btn.addEventListener('click', async () => {
                    try {
                        if (appState.backendOnline) await apiJson(`/api/audit/snapshots/${btn.dataset.delSnap}`, { method: 'DELETE' });
                        else window.SocialGraphDemoEngine.deleteSnapshot(btn.dataset.delSnap);
                        await refreshSnapshots();
                        showToast('Deleted follower snapshot.', 'success');
                    } catch (err) {
                        showToast(`Delete snapshot failed: ${err.message}`, 'error');
                    }
                });
            });
        }
    }

    const AUDIT_TAGS_KEY = 'sg_audit_tags_v1';
    function readAuditTags() {
        try {
            return JSON.parse(localStorage.getItem(AUDIT_TAGS_KEY) || '{}') || {};
        } catch { return {}; }
    }
    function getAuditTag(platform, normHandle) {
        const map = readAuditTags();
        return map[`${platform}::${normHandle}`] || '';
    }
    function toggleAuditTag(platform, normHandle, tag) {
        const map = readAuditTags();
        const k = `${platform}::${normHandle}`;
        if (map[k] === tag) delete map[k];
        else map[k] = tag;
        try { localStorage.setItem(AUDIT_TAGS_KEY, JSON.stringify(map)); } catch { /* ignore */ }
    }

    function getFilteredAuditRows() {
        const res = appState.auditResult;
        if (!res) return [];
        const list = res[appState.auditCat] || [];
        const q = els.auditSearchInput.value.trim().toLowerCase();
        const tagF = els.auditTagFilter ? els.auditTagFilter.value : '';
        const nowSec = Date.now() / 1000;
        return list.filter(item => {
            if (q && !item.handle.toLowerCase().includes(q)) return false;
            const curTag = getAuditTag(item.platform, item.normalized_handle);
            if (tagF === 'untagged' && curTag) return false;
            if (tagF === 'keep' && curTag !== 'keep') return false;
            if (tagF === 'mute' && curTag !== 'mute') return false;
            if (tagF === 'gt90' && (!item.timestamp || (nowSec - item.timestamp) < 90 * 86400)) return false;
            if (tagF === 'gt365' && (!item.timestamp || (nowSec - item.timestamp) < 365 * 86400)) return false;
            return true;
        });
    }

    function renderAuditResults() {
        const res = appState.auditResult;
        if (!res) return;
        const st = res.stats;
        els.auditFollowingCount.textContent = String(st.following_count);
        els.auditFollowersCount.textContent = String(st.followers_count);
        els.auditMutualsCount.textContent = String(st.mutuals_count);
        els.auditNotBackCount.textContent = String(st.not_following_back_count);
        els.auditRatio.textContent = `${st.follow_back_ratio}%`;

        els.auditCatNotBack.textContent = String(st.not_following_back_count);
        els.auditCatFans.textContent = String(st.fans_only_count);
        els.auditCatMutuals.textContent = String(st.mutuals_count);
        els.auditCatUnf.textContent = String(st.recent_unfollowers_count);

        els.saveAuditSnapshotBtn.disabled = false;
        els.auditExportCsvBtn.disabled = false;
        els.auditExportJsonBtn.disabled = false;

        const filtered = getFilteredAuditRows();

        if (!filtered.length) {
            els.auditTableBody.innerHTML = '<tr><td colspan="5" class="empty-cell">No accounts in this relationship bucket.</td></tr>';
            return;
        }

        const catLabelMap = {
            not_following_back: ['Not Following Back', 'rejected'],
            fans_only: ['Fans Only', 'info'],
            mutuals: ['Mutual', 'approved'],
            recent_unfollowers: ['Unfollowed Since Snapshot', 'review']
        };
        const [tagText, tagCls] = catLabelMap[appState.auditCat] || ['Account', 'info'];

        els.auditTableBody.innerHTML = filtered.map(item => {
            const curTag = getAuditTag(item.platform, item.normalized_handle);
            const tagBadge = curTag ? ` <span class="status-tag status-${curTag === 'keep' ? 'approved' : 'review'}">${curTag}</span>` : '';
            const ignoreBtn = appState.auditCat === 'not_following_back'
                ? `<button type="button" class="btn btn-outline btn-sm" data-audit-ignore="${escapeHtml(item.normalized_handle)}">+ Ignore</button>`
                : '';
            return `
                <tr>
                    <td><a class="profile-link" href="${escapeHtml(safeUrl(item.profile_url))}" target="_blank" rel="noopener noreferrer">@${escapeHtml(item.handle)}</a>${tagBadge}</td>
                    <td class="mono">${escapeHtml(item.platform.toUpperCase())}</td>
                    <td><span class="status-tag status-${tagCls}">${tagText}</span></td>
                    <td class="mono muted">${item.timestamp ? new Date(item.timestamp * 1000).toLocaleDateString() : '—'}</td>
                    <td>
                        <div class="table-actions">
                            <button type="button" class="btn btn-outline btn-sm btn-tag-keep${curTag === 'keep' ? ' active' : ''}" data-audit-tag="keep" data-plat="${escapeHtml(item.platform)}" data-norm="${escapeHtml(item.normalized_handle)}">Keep</button>
                            <button type="button" class="btn btn-outline btn-sm btn-tag-mute${curTag === 'mute' ? ' active' : ''}" data-audit-tag="mute" data-plat="${escapeHtml(item.platform)}" data-norm="${escapeHtml(item.normalized_handle)}">Mute</button>
                            ${ignoreBtn}
                        </div>
                    </td>
                </tr>
            `;
        }).join('');

        els.auditTableBody.querySelectorAll('[data-audit-tag]').forEach(btn => {
            btn.addEventListener('click', () => {
                toggleAuditTag(btn.dataset.plat, btn.dataset.norm, btn.dataset.auditTag);
                renderAuditResults();
            });
        });

        els.auditTableBody.querySelectorAll('[data-audit-ignore]').forEach(btn => {
            btn.addEventListener('click', () => {
                const h = btn.dataset.auditIgnore;
                const cur = splitCsvList(els.auditIgnoreInput.value);
                if (!cur.includes(h)) {
                    cur.push(h);
                    els.auditIgnoreInput.value = cur.join(', ');
                }
                if (appState.auditLastPayload?.type === 'live') runLiveAudit();
                else runCompareAudit();
            });
        });
    }

    async function runCompareAudit() {
        const followers_content = els.auditFollowersText.value;
        const following_content = els.auditFollowingText.value;
        const platform = els.auditPlatformSelect.value;
        const ignore_handles = splitCsvList(els.auditIgnoreInput.value);
        const snapshot_id = els.auditSnapshotSelect.value;
        if (!followers_content.trim() && !following_content.trim()) return;

        appState.auditLastPayload = { type: 'export', label: `${platform}-export` };
        try {
            if (appState.backendOnline) {
                appState.auditResult = await apiJson('/api/audit/compare', {
                    method: 'POST',
                    body: JSON.stringify({ platform, followers_content, following_content, ignore_handles, snapshot_id })
                });
            } else {
                appState.auditResult = window.SocialGraphDemoEngine.compareAudit(followers_content, following_content, ignore_handles, snapshot_id, platform);
            }
            renderAuditResults();
        } catch (err) {
            showToast(`Audit failed: ${err.message}`, 'error');
        }
    }

    async function runLiveAudit() {
        const platform = els.auditLivePlatform.value;
        const mode = els.auditLiveMode.value;
        const handle = els.auditLiveHandle.value.trim();
        const ignore_handles = splitCsvList(els.auditIgnoreInput.value);
        const snapshot_id = els.auditSnapshotSelect.value;
        if (!handle) return;

        appState.auditLastPayload = { type: 'live', label: handle };
        try {
            if (appState.backendOnline) {
                appState.auditResult = await apiJson('/api/audit/live', {
                    method: 'POST',
                    body: JSON.stringify({ platform, mode, handle, limit: 80, ignore_handles, snapshot_id })
                });
            } else {
                appState.auditResult = await window.SocialGraphDemoEngine.runLiveAudit(platform, mode, handle, ignore_handles, snapshot_id);
            }
            renderAuditResults();
        } catch (err) {
            showToast(err.message, 'error');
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
        appState.credentials = list;
        renderModeBanner();
        if (!list.length) {
            els.credBody.innerHTML = '<tr><td colspan="6" class="empty-cell">No credential slots registered.</td></tr>';
            return;
        }
        els.credBody.innerHTML = list.map(c => `
            <tr>
                <td class="mono"><strong>${escapeHtml(c.platform.toUpperCase())}</strong></td>
                <td>${escapeHtml(c.label)}</td>
                <td><code>${escapeHtml(c.token_masked)}</code></td>
                <td class="mono">${c.usage_count || 0}</td>
                <td><span class="status-tag status-${c.last_error ? 'review' : 'approved'}">${c.last_error ? escapeHtml(c.last_error) : 'Ready'}</span></td>
                <td><button type="button" class="btn btn-danger-outline btn-sm" data-del-cred="${escapeHtml(c.id)}">Delete</button></td>
            </tr>
        `).join('');
        els.credBody.querySelectorAll('[data-del-cred]').forEach(btn => {
            btn.addEventListener('click', async () => {
                const confirmed = await openConfirmDialog({
                    title: 'Remove Credential Slot',
                    message: 'Remove this API credential slot from the Credential Vault?',
                    confirmText: 'Remove Slot',
                    danger: true
                });
                if (!confirmed) return;
                try {
                    if (appState.backendOnline) await apiJson(`/api/credentials/${btn.dataset.delCred}`, { method: 'DELETE' });
                    else window.SocialGraphDemoEngine.deleteCredential(btn.dataset.delCred);
                    await refreshCredentials();
                    showToast('Credential slot removed.', 'success');
                } catch (err) {
                    showToast(`Remove slot failed: ${err.message}`, 'error');
                }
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
        try {
            if (appState.backendOnline) {
                res = await apiJson('/api/import-dedupe', {
                    method: 'POST',
                    body: JSON.stringify({ content, format: 'auto', platform: plat, config: cfg })
                });
            } else {
                res = window.SocialGraphDemoEngine.deduplicate(content, 'auto', plat, cfg);
            }
        } catch (err) {
            showToast(`Deduplication failed: ${err.message}`, 'error');
            return;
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
                <td class="mono">${escapeHtml(p.platform.toUpperCase())}</td>
                <td><strong class="mono">@${escapeHtml(p.handle)}</strong></td>
                <td>${escapeHtml(p.display_name || '—')}</td>
                <td class="mono"><strong>${p.score}</strong></td>
                <td><span class="status-tag status-${p.status}">${p.status === 'review' ? 'Triage' : p.status}</span></td>
                <td class="muted">${escapeHtml((p.ambiguity_flags || []).join(', ') || (p.matched_whitelist || []).join(', ') || '—')}</td>
            </tr>
        `).join('');
    }

    function bindMultiFileRead(inputEl, targetTextarea) {
        inputEl.addEventListener('change', async (ev) => {
            const files = [...(ev.target.files || [])];
            if (!files.length) return;
            const contents = await Promise.all(files.map(f => f.text()));
            targetTextarea.value = contents.join('\n');
        });
    }

    async function savePresetObject(presetObj) {
        let saved;
        if (appState.backendOnline) {
            const res = await apiJson('/api/presets/custom', {
                method: 'POST',
                body: JSON.stringify(presetObj)
            });
            saved = res.preset;
        } else {
            saved = window.SocialGraphDemoEngine.saveCustomPreset(presetObj);
        }
        const idx = appState.meta.presets.findIndex(p => p.id === saved.id);
        if (idx >= 0) appState.meta.presets[idx] = saved;
        else appState.meta.presets.push(saved);
        renderPresetOptions(saved.id);
        applyPresetToForm(saved.id);
        return saved;
    }

    async function handleSaveCustomPreset() {
        const cur = appState.meta.presets.find(p => p.id === appState.presetId);
        const suggested = cur && cur.is_custom ? cur.name : '';
        const nameRaw = await openPromptDialog({
            title: 'Save Custom Preset',
            message: 'Save the current targeting keywords, domains, and seed handles as a reusable preset.',
            label: 'Preset Name',
            defaultValue: suggested,
            placeholder: 'e.g. Embedded Rust Builders',
            confirmText: 'Save Preset'
        });
        const name = (nameRaw || '').trim();
        if (!name) return;
        const seedsMap = cur && cur.seeds ? { ...cur.seeds } : {};
        seedsMap[appState.platform] = splitCsvList(els.seedInput.value);
        try {
            await savePresetObject({
                id: cur && cur.is_custom ? cur.id : '',
                name,
                search_query: els.queryInput.value.trim(),
                seeds: seedsMap,
                whitelist_keywords: splitCsvList(els.wlInput.value),
                blacklist_keywords: splitCsvList(els.blInput.value),
                target_domains: splitCsvList(els.domainsInput.value),
                ambiguous_tokens: splitCsvList(els.ambiguousInput.value),
                disambiguation_suffixes: appState.disambiguationSuffixes.length ? [...appState.disambiguationSuffixes] : [...DEFAULT_SUFFIXES]
            });
            showToast(`Saved preset "${name}".`, 'success');
        } catch (err) {
            showToast(`Could not save preset: ${err.message}`, 'error');
        }
    }

    async function handleDeleteCustomPreset() {
        const cur = appState.meta.presets.find(p => p.id === appState.presetId);
        if (!cur || !cur.is_custom) return;
        const confirmed = await openConfirmDialog({
            title: 'Delete Custom Preset',
            message: `Delete custom preset "${cur.name}"?`,
            confirmText: 'Delete Preset',
            danger: true
        });
        if (!confirmed) return;
        try {
            if (appState.backendOnline) {
                await apiJson(`/api/presets/custom/${cur.id}`, { method: 'DELETE' });
            } else {
                window.SocialGraphDemoEngine.deleteCustomPreset(cur.id);
            }
            appState.meta.presets = appState.meta.presets.filter(p => p.id !== cur.id);
            renderPresetOptions(appState.meta.presets[0]?.id || 'ai-ml');
            applyPresetToForm(appState.presetId);
            showToast(`Deleted preset "${cur.name}".`, 'success');
        } catch (err) {
            showToast(`Delete preset failed: ${err.message}`, 'error');
        }
    }

    function handleExportPresetJson() {
        const cur = appState.meta.presets.find(p => p.id === appState.presetId);
        const payload = {
            name: cur ? cur.name : 'Exported Preset',
            search_query: els.queryInput.value.trim(),
            seeds: { ...(cur?.seeds || {}), [appState.platform]: splitCsvList(els.seedInput.value) },
            whitelist_keywords: splitCsvList(els.wlInput.value),
            blacklist_keywords: splitCsvList(els.blInput.value),
            target_domains: splitCsvList(els.domainsInput.value),
            ambiguous_tokens: splitCsvList(els.ambiguousInput.value),
            disambiguation_suffixes: appState.disambiguationSuffixes.length ? [...appState.disambiguationSuffixes] : [...DEFAULT_SUFFIXES]
        };
        downloadTextFile(`preset_${appState.presetId}.json`, JSON.stringify(payload, null, 2), 'application/json');
    }

    function wireEvents() {
        enableClosedByFallback(els.configDrawer);
        enableClosedByFallback(els.actionModal);

        // Left Rail Nav
        document.querySelectorAll('#mainTabs .nav-item').forEach(item => {
            item.addEventListener('click', () => {
                const tabId = item.dataset.tab;
                document.querySelectorAll('#mainTabs .nav-item').forEach(n => {
                    n.classList.remove('active');
                    n.removeAttribute('aria-current');
                });
                document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
                item.classList.add('active');
                item.setAttribute('aria-current', 'page');
                $(`tab-${tabId}`)?.classList.add('active');
                const viewTitle = TAB_TITLES[tabId] || 'SocialGraph';
                els.activeViewTitle.textContent = viewTitle;
                document.title = `${viewTitle} | SocialGraph`;
                setMobileNavOpen(false);
                if (tabId === 'graph') setTimeout(drawGraph, 20);
            });
        });

        els.mobileNavBtn.addEventListener('click', () => setMobileNavOpen(true));
        els.navBackdrop.addEventListener('click', () => setMobileNavOpen(false));

        // Slide-over Config Drawer (Native Modal Dialog)
        els.openConfigBtn.addEventListener('click', () => setDrawerOpen(true));
        els.closeConfigBtn.addEventListener('click', () => setDrawerOpen(false));
        els.drawerDoneBtn.addEventListener('click', () => setDrawerOpen(false));
        els.drawerStartBtn.addEventListener('click', () => {
            setDrawerOpen(false);
            handleStart();
        });
        els.drawerRescoreBtn.addEventListener('click', () => {
            setDrawerOpen(false);
            handleRescoreActiveRun(false);
        });
        window.addEventListener('keydown', (ev) => {
            if (ev.key === 'Escape') {
                setMobileNavOpen(false);
                return;
            }
            const tag = ev.target && ev.target.tagName ? ev.target.tagName.toUpperCase() : '';
            if (['INPUT', 'TEXTAREA', 'SELECT'].includes(tag) || ev.metaKey || ev.ctrlKey || ev.altKey) return;
            if (!$('tab-review')?.classList.contains('active') || els.configDrawer.open || els.actionModal?.open) return;
            if (!appState.reviewProfiles.length) return;
            const k = ev.key.toLowerCase();
            if (k === 'j' || ev.key === 'ArrowDown') {
                ev.preventDefault();
                focusTriageCard(appState.triageFocusIdx + 1);
            } else if (k === 'k' || ev.key === 'ArrowUp') {
                ev.preventDefault();
                focusTriageCard(appState.triageFocusIdx - 1);
            } else if (k === 'a') {
                ev.preventDefault();
                const cur = appState.reviewProfiles[appState.triageFocusIdx];
                if (cur) handleReviewAction(cur.id, 'approved');
            } else if (k === 'r') {
                ev.preventDefault();
                const cur = appState.reviewProfiles[appState.triageFocusIdx];
                if (cur) handleReviewAction(cur.id, 'rejected');
            } else if (k === 'o') {
                const cur = appState.reviewProfiles[appState.triageFocusIdx];
                const url = safeUrl(cur?.profile_url);
                if (url !== '#') window.open(url, '_blank', 'noopener,noreferrer');
            }
        });

        // Mode toggle & guidance banner actions
        els.modeSegmented.querySelectorAll('.seg-btn').forEach(btn => {
            btn.addEventListener('click', () => setExecutionMode(btn.dataset.mode));
        });
        els.bannerSwitchModeBtn.addEventListener('click', () => {
            setExecutionMode(appState.mode === 'live' ? 'demo' : 'live');
        });
        els.bannerOpenVaultBtn.addEventListener('click', () => {
            document.querySelector('#mainTabs [data-tab="credentials"]')?.click();
            if ([...els.credPlat.options].some(o => o.value === appState.platform)) {
                els.credPlat.value = appState.platform;
                els.credExtraField.classList.toggle('hidden', els.credPlat.value !== 'instagram');
            }
        });

        els.presetSelect.addEventListener('change', () => applyPresetToForm(els.presetSelect.value));
        els.savePresetBtn.addEventListener('click', handleSaveCustomPreset);
        els.resetPresetBtn?.addEventListener('click', () => {
            applyPresetToForm(appState.presetId);
            showToast('Restored preset defaults.', 'info');
        });
        els.deletePresetBtn.addEventListener('click', handleDeleteCustomPreset);
        els.exportPresetBtn.addEventListener('click', handleExportPresetJson);
        els.importPresetBtn.addEventListener('click', () => els.importPresetFile.click());
        els.importPresetFile.addEventListener('change', async (ev) => {
            const file = ev.target.files?.[0];
            if (!file) return;
            try {
                const parsed = JSON.parse(await file.text());
                if (!parsed || typeof parsed !== 'object') throw new Error('Invalid JSON object.');
                parsed.name = parsed.name || file.name.replace(/\.json$/i, '');
                parsed.id = '';
                await savePresetObject(parsed);
                showToast(`Imported preset "${parsed.name}".`, 'success');
            } catch (err) {
                showToast(`Preset import failed: ${err.message}`, 'error');
            } finally {
                ev.target.value = '';
            }
        });
        els.workersSlider.addEventListener('input', () => {
            els.workersValue.textContent = els.workersSlider.value;
            updateRailSummary();
            if (!appState.currentRunId) els.workersSummary.textContent = `Configured: ${els.workersSlider.value}`;
        });
        els.maxDepth.addEventListener('input', updateRailSummary);
        els.maxFollowing?.addEventListener('input', updateRailSummary);
        els.maxProfiles.addEventListener('input', updateRailSummary);
        els.ambiguityTriageCheck?.addEventListener('change', updateDrawerPlatformState);
        els.approveThresh?.addEventListener('change', () => {
            const appVal = Math.max(1, Math.min(100, Number(els.approveThresh.value || 45)));
            els.approveThresh.value = String(appVal);
            if (Number(els.reviewThresh.value) > appVal) els.reviewThresh.value = String(appVal);
        });
        els.reviewThresh?.addEventListener('change', () => {
            const appVal = Math.max(1, Math.min(100, Number(els.approveThresh.value || 45)));
            const revVal = Math.max(0, Math.min(appVal, Number(els.reviewThresh.value || 0)));
            els.reviewThresh.value = String(revVal);
        });

        els.runHistorySelect.addEventListener('change', async () => {
            const selectedId = els.runHistorySelect.value;
            if (!selectedId) {
                await handleNewSearch();
                return;
            }
            if (appState.pollTimer) {
                clearInterval(appState.pollTimer);
                appState.pollTimer = null;
            }
            appState.currentRunId = selectedId;
            appState.graphLayout.clear();
            let runObj = null;
            if (appState.backendOnline) {
                const res = await apiJson(`/api/runs/${selectedId}`);
                runObj = res.run;
            } else {
                runObj = window.SocialGraphDemoEngine.getRun(selectedId)?.run;
            }
            if (runObj?.config) applyRunConfigToForm(runObj.config);
            await refreshActiveRun();
            if (runObj?.status === 'running') startPolling();
        });

        els.startBtn.addEventListener('click', handleStart);
        els.pauseBtn.addEventListener('click', handlePauseResume);
        els.stopBtn.addEventListener('click', handleStop);
        els.newSearchBtn.addEventListener('click', handleNewSearch);
        els.deleteRunBtn.addEventListener('click', handleDeleteRun);
        els.deleteAllRunsBtn.addEventListener('click', handleDeleteAllRuns);

        els.profileSearch.addEventListener('input', debounce(refreshActiveRun, 180));
        els.profileStatus.addEventListener('change', refreshActiveRun);
        els.profileSort.addEventListener('change', refreshActiveRun);
        els.rescoreFromProfilesBtn.addEventListener('click', () => handleRescoreActiveRun(false));
        els.exportCsvBtn.addEventListener('click', () => handleExport('csv'));
        els.exportJsonBtn.addEventListener('click', () => handleExport('json'));
        els.exportMasterCsvBtn.addEventListener('click', () => handleMasterExport('csv'));
        els.exportMasterJsonBtn.addEventListener('click', () => handleMasterExport('json'));

        // Triage Queue Toolbar
        els.reviewSearchInput.addEventListener('input', debounce(refreshActiveRun, 180));
        els.reviewSortSelect.addEventListener('change', refreshActiveRun);
        els.approveAllReviewBtn.addEventListener('click', () => handleBulkReview('approved', null));
        els.approveHighReviewBtn.addEventListener('click', () => handleBulkReview('approved', 40));
        els.rejectAllReviewBtn.addEventListener('click', () => handleBulkReview('rejected', null));
        els.rescoreFromReviewBtn.addEventListener('click', () => handleRescoreActiveRun(false));

        // Graph interactions
        els.hideRejectedGraph.addEventListener('change', drawGraph);
        els.graphSearchInput?.addEventListener('input', debounce(() => {
            appState.graphSearch = els.graphSearchInput.value;
            drawGraph();
        }, 140));
        els.graphSearchInput?.addEventListener('keydown', (ev) => {
            if (ev.key === 'Enter' && !ev.isComposing) {
                ev.preventDefault();
                appState.graphSearch = els.graphSearchInput.value;
                focusGraphSearchNode();
            }
        });
        els.graphZoomInBtn?.addEventListener('click', () => zoomGraphBy(1.2));
        els.graphZoomOutBtn?.addEventListener('click', () => zoomGraphBy(0.82));
        els.exportGraphSvgBtn?.addEventListener('click', exportGraphSvg);
        els.exportGraphPngBtn?.addEventListener('click', exportGraphPng);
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
                if (pos && Math.hypot(mx - pos.x, my - pos.y) <= 11) { hit = n; break; }
            }
            if (hit) {
                els.graphTooltip.classList.remove('hidden');
                els.graphTooltip.style.left = `${Math.min(rect.width - 180, ev.clientX - rect.left + 12)}px`;
                els.graphTooltip.style.top = `${Math.max(8, ev.clientY - rect.top - 10)}px`;
                els.graphTooltip.innerHTML = `<strong class="mono">@${escapeHtml(hit.handle)}</strong> · Score ${hit.score} · Hubs ${hit.in_degree || 0}`;
            } else {
                els.graphTooltip.classList.add('hidden');
            }
        });
        els.graphCanvas.addEventListener('mouseleave', () => els.graphTooltip.classList.add('hidden'));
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
                    els.graphInspector.innerHTML = `<strong class="mono">@${escapeHtml(n.handle)}</strong> (${escapeHtml(n.display_name)}) · Score: <strong class="mono">${n.score}</strong> · Hub Links: <strong class="mono">${n.in_degree || 0}</strong> · <span class="status-tag status-${n.status}">${n.status}</span> · <a class="profile-link" href="${escapeHtml(safeUrl(n.profile_url))}" target="_blank" rel="noopener noreferrer">Open Profile</a>`;
                    return;
                }
            }
        });

        // Relationship Audit events
        els.auditModeSeg.querySelectorAll('.seg-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                els.auditModeSeg.querySelectorAll('.seg-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                appState.auditMode = btn.dataset.auditMode;
                els.auditExportPanel.classList.toggle('hidden', appState.auditMode !== 'export');
                els.auditLivePanel.classList.toggle('hidden', appState.auditMode !== 'live');
            });
        });

        els.auditSubTabs.querySelectorAll('.seg-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                els.auditSubTabs.querySelectorAll('.seg-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                appState.auditCat = btn.dataset.auditCat;
                renderAuditResults();
            });
        });

        bindMultiFileRead(els.auditFollowersFile, els.auditFollowersText);
        bindMultiFileRead(els.auditFollowingFile, els.auditFollowingText);
        els.runAuditCompareBtn.addEventListener('click', runCompareAudit);
        els.runAuditLiveBtn.addEventListener('click', runLiveAudit);
        els.auditSearchInput.addEventListener('input', debounce(renderAuditResults, 140));
        els.auditTagFilter.addEventListener('change', renderAuditResults);

        els.loadSampleAuditBtn.addEventListener('click', () => {
            // Switch back to Export Diff view if currently on Live tab
            els.auditModeSeg.querySelector('[data-audit-mode="export"]').click();
            els.auditPlatformSelect.value = 'instagram';
            els.auditFollowersText.value = JSON.stringify([
                { string_list_data: [{ value: 'ana.dev', timestamp: 1741200000 }] },
                { string_list_data: [{ value: 'mihai_iot', timestamp: 1741201000 }] },
                { string_list_data: [{ value: 'robotics.upb', timestamp: 1741202000 }] },
                { string_list_data: [{ value: 'fan_only_creator', timestamp: 1741203000 }] },
                { string_list_data: [{ value: 'student.hacker', timestamp: 1741204000 }] }
            ], null, 2);
            els.auditFollowingText.value = JSON.stringify({
                relationships_following: [
                    { title: 'ana.dev', string_list_data: [{ href: 'https://www.instagram.com/ana.dev', timestamp: 1741000000 }] },
                    { title: 'mihai_iot', string_list_data: [{ href: 'https://www.instagram.com/mihai_iot', timestamp: 1741001000 }] },
                    { string_list_data: [{ value: 'old_acquaintance', timestamp: 1740900000 }] },
                    { string_list_data: [{ value: 'ghost_profile99', timestamp: 1740800000 }] },
                    { title: 'nasa_official', string_list_data: [{ href: 'https://www.instagram.com/nasa_official', timestamp: 1740700000 }] }
                ]
            }, null, 2);
            els.auditIgnoreInput.value = 'nasa_official';
            runCompareAudit();
        });

        els.saveAuditSnapshotBtn.addEventListener('click', async () => {
            if (!appState.auditResult) return;
            const res = appState.auditResult;
            const label = appState.auditLastPayload?.label || `${res.platform}-audit`;
            try {
                if (appState.backendOnline) {
                    await apiJson('/api/audit/snapshots', {
                        method: 'POST',
                        body: JSON.stringify({ platform: res.platform, account_label: label, followers: res.raw_followers, following: res.raw_following })
                    });
                } else {
                    window.SocialGraphDemoEngine.saveSnapshot(res.platform, label, res.raw_followers, res.raw_following);
                }
                await refreshSnapshots();
                showToast(`Saved follower snapshot "${label}".`, 'success');
            } catch (err) {
                showToast(`Save snapshot failed: ${err.message}`, 'error');
            }
        });

        els.auditExportCsvBtn.addEventListener('click', () => {
            if (!appState.auditResult) return;
            const rows = getFilteredAuditRows();
            downloadTextFile(`relationship_${appState.auditCat}.csv`, window.SocialGraphDemoEngine.auditToCsv(rows, appState.auditCat), 'text/csv');
        });

        els.auditExportJsonBtn.addEventListener('click', () => {
            if (!appState.auditResult) return;
            const rows = getFilteredAuditRows();
            downloadTextFile(`relationship_${appState.auditCat}.json`, JSON.stringify(rows, null, 2), 'application/json');
        });

        // Deduplicator
        bindMultiFileRead(els.dedupeFileInput, els.dedupeTextInput);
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
        els.runDedupeBtn.addEventListener('click', runDeduplicate);
        els.dedupeExportCsvBtn.addEventListener('click', () => {
            if (!appState.dedupeResult) return;
            downloadTextFile('deduplicated_entities.csv', window.SocialGraphDemoEngine.toCsv(appState.dedupeResult.profiles), 'text/csv');
        });
        els.dedupeExportJsonBtn.addEventListener('click', () => {
            if (!appState.dedupeResult) return;
            downloadTextFile('deduplicated_entities.json', JSON.stringify(appState.dedupeResult.profiles, null, 2), 'application/json');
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
            try {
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
                showToast(`Added ${plat.toUpperCase()} credential slot "${label}".`, 'success');
            } catch (err) {
                showToast(`Could not add slot: ${err.message}`, 'error');
            }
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
            els.runtimeBadge.innerHTML = '<span class="status-dot dot-green"></span><span>LOCAL ENGINE</span>';
            appState.meta = await apiJson('/api/meta');
        } else {
            els.runtimeBadge.innerHTML = '<span class="status-dot dot-blue"></span><span>BROWSER DEMO</span>';
            appState.meta = window.SocialGraphDemoEngine.getMeta();
            if (els.vaultCallout) {
                els.vaultCallout.classList.add('callout-warn');
                els.vaultCallout.innerHTML = '<strong>Static Browser Demo (GitHub Pages):</strong> This hosted preview runs entirely in your browser with no backend server. Keys entered here are <strong>masked in temporary RAM only (<code>••••abcd</code>)</strong>, immediately discarded (never sent over the network or saved to <code>localStorage</code>), and cleared on reload. To run full authenticated Live API crawls (X, YouTube, Instagram, GitHub PAT) with persistent SQLite storage, clone the repository and run <code>python app.py</code> or <code>docker compose up</code> locally.';
            }
        }

        renderPresetOptions(appState.meta.presets[0]?.id || 'ai-ml');
        renderPlatformControls();
        applyPresetToForm(appState.presetId);
        updateControlButtons('idle');
        wireEvents();
        await Promise.all([refreshCredentials(), refreshSnapshots(), refreshRunHistory()]);
    }

    init();
})();
