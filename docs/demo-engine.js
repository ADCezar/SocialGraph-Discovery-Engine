/* Browser fallback & static GitHub Pages engine:
   - Live ATProto Bluesky discovery + followers/following audit directly in browser
   - Live GitHub public REST discovery + followers/following audit directly in browser
   - Deterministic multi-platform Demo Simulator (X, YouTube, Instagram, Bluesky, GitHub)
   - Full client-side scoring, ambiguous-name Triage Queue, CSV/JSON Deduplicator & Relationship Audit */

(function () {
    const PLATFORMS = [
        {
            id: 'x',
            name: 'X',
            supports_live: true,
            requires_auth_live: true,
            supports_extra_id: false,
            extra_id_label: '',
            auth_hint: 'Official X API v2 Bearer Token (run Python/Docker backend for live API requests)'
        },
        {
            id: 'youtube',
            name: 'YouTube',
            supports_live: true,
            requires_auth_live: true,
            supports_extra_id: false,
            extra_id_label: '',
            auth_hint: 'Official YouTube Data API v3 Key (Demo runs here; full API runs in Python/Docker backend)'
        },
        {
            id: 'instagram',
            name: 'Instagram',
            supports_live: true,
            requires_auth_live: true,
            supports_extra_id: true,
            extra_id_label: 'IG Business User ID',
            auth_hint: 'Business Discovery API or upload official followers_1.json / following.json in Relationship Audit'
        },
        {
            id: 'bluesky',
            name: 'Bluesky',
            supports_live: true,
            requires_auth_live: false,
            supports_extra_id: false,
            extra_id_label: '',
            auth_hint: 'Public AT Protocol API — works live in browser and backend with zero keys'
        },
        {
            id: 'github',
            name: 'GitHub',
            supports_live: true,
            requires_auth_live: false,
            supports_extra_id: false,
            extra_id_label: '',
            auth_hint: 'Official GitHub REST API — 60 req/hr unauthenticated or 5k/hr with PAT in Vault'
        }
    ];

    const DEFAULT_AMBIGUOUS = ['alex', 'sam', 'jordan', 'taylor', 'chris', 'andrea', 'studio', 'bot', 'fanpage', 'news', 'community'];
    const DEFAULT_SUFFIXES = ['a', 'ia', 'ina', 'andra', 'tina', 'tv', 'bot', 'official'];

    const PRESETS = [
        {
            id: 'ai-ml',
            name: 'AI & Machine Learning',
            search_query: 'machine learning open source llm',
            seeds: { x: ['karpathy_lab', 'hf_hub_sim', 'ml_systems_ro'], youtube: ['AndrejKarpathy', '3blue1brown', 'TwoMinutePapers'], instagram: ['karpathy.lab', 'ml.systems.ro'], bluesky: ['natolambert.bsky.social', 'yann-lecun.bsky.social', 'jay.bsky.team'], github: ['torvalds', 'karpathy', 'rasbt'] },
            whitelist_keywords: ['machine learning', 'deep learning', 'ai', 'ml', 'llm', 'pytorch', 'transformers', 'nlp', 'computer vision', 'researcher', 'research', 'scientist', 'engineer', 'software', 'python', 'gpu', 'cuda', 'openai', 'anthropic', 'deepmind', 'models', 'agent', 'open source', 'neural', 'data science'],
            blacklist_keywords: ['giveaway', 'crypto scam', 'airdrop', 'follow4follow', 'parody', 'dropshipping'],
            target_domains: ['github.com', 'huggingface.co', 'arxiv.org', 'kaggle.com', 'substack.com'],
            ambiguous_tokens: DEFAULT_AMBIGUOUS,
            disambiguation_suffixes: DEFAULT_SUFFIXES
        },
        {
            id: 'hardware-iot',
            name: 'Embedded & IoT Hardware',
            search_query: 'esp32 embedded iot hardware pcb',
            seeds: { x: ['esp32_makers', 'pcb_workbench', 'iot_firmware'], youtube: ['AndreasSpiess', 'GreatScottLab', 'BenEater'], instagram: ['esp32.makers', 'pcb.workbench'], bluesky: ['adafruit.com', 'hackadayofficial.bsky.social', 'jennylist.bsky.social'], github: ['espressif', 'adafruit', 'micropython'] },
            whitelist_keywords: ['esp32', 'arduino', 'embedded', 'iot', 'firmware', 'pcb', 'stm32', 'soldering', 'sensor', 'robotics', 'hardware', 'mqtt', 'kicad', 'microcontroller', 'fpga', 'electronics', 'c++', 'linux', 'maker'],
            blacklist_keywords: ['giveaway', 'crypto scam', 'dropshipping', 'follow4follow', 'parody', 'spam'],
            target_domains: ['github.com', 'hackaday.io', 'wokwi.com', 'oshpark.com', 'youtube.com'],
            ambiguous_tokens: DEFAULT_AMBIGUOUS,
            disambiguation_suffixes: DEFAULT_SUFFIXES
        },
        {
            id: 'indie-dev',
            name: 'Indie Software & Open Source',
            search_query: 'open source developer fullstack systems',
            seeds: { x: ['systems_cli', 'backend_craft', 'web_perf_lab'], youtube: ['Fireship', 'Computerphile', 'ByteByteGo'], instagram: ['systems.cli', 'backend.craft'], bluesky: ['pfrazee.com', 'simonwillison.net'], github: ['tiangolo', 'pallets', 'mitsuhiko'] },
            whitelist_keywords: ['open source', 'developer', 'engineer', 'backend', 'python', 'rust', 'java', 'spring boot', 'postgresql', 'docker', 'linux', 'fullstack', 'cli', 'software', 'systems', 'compiler', 'kernel', 'typescript', 'go', 'c++', 'founder', 'maintainer'],
            blacklist_keywords: ['giveaway', 'crypto scam', 'airdrop', 'dropshipping', 'follow4follow', 'parody'],
            target_domains: ['github.com', 'gitlab.com', 'substack.com', 'dev.to'],
            ambiguous_tokens: DEFAULT_AMBIGUOUS,
            disambiguation_suffixes: DEFAULT_SUFFIXES
        },
        {
            id: 'robotics',
            name: 'Robotics & Mechatronics',
            search_query: 'robotics ros2 mechatronics autonomous',
            seeds: { x: ['ros2_control', 'ftc_chassis_lab', 'mechatronics_ro'], youtube: ['BostonDynamics', 'StuffMadeHere', 'JamesBruton'], instagram: ['ros2.control', 'ftc.chassis.lab'], bluesky: ['adafruit.com', 'jennylist.bsky.social', 'bsky.app'], github: ['ros2', 'gazebosim', 'FIRST-Tech-Challenge'] },
            whitelist_keywords: ['robotics', 'mechatronics', 'ros2', 'ftc', 'cad', 'actuator', 'control', 'kinematics', 'autonomous', 'slam', 'lidar', 'servo', 'ros', 'embedded', 'simulation', 'perception', 'engineer'],
            blacklist_keywords: ['giveaway', 'crypto scam', 'dropshipping', 'follow4follow', 'parody'],
            target_domains: ['github.com', 'hackaday.io', 'grabcad.com', 'youtube.com'],
            ambiguous_tokens: DEFAULT_AMBIGUOUS,
            disambiguation_suffixes: DEFAULT_SUFFIXES
        },
        {
            id: 'tech-creators',
            name: 'Technical Educators & Creators',
            search_query: 'coding tutorials software architecture creator',
            seeds: { x: ['dev_educators', 'algo_visuals', 'systems_digest'], youtube: ['3blue1brown', 'Fireship', 'Veritasium'], instagram: ['dev.educators', 'algo.visuals'], bluesky: ['simonwillison.net', 'bsky.app'], github: ['3b1b', 'TheAlgorithms', 'codecrafters-io'] },
            whitelist_keywords: ['tutorial', 'creator', 'engineering', 'educator', 'workshop', 'architecture', 'deep dive', 'youtube', 'newsletter', 'hackathon', 'coding', 'developer', 'author', 'speaker', 'open source', 'blog'],
            blacklist_keywords: ['giveaway', 'crypto scam', 'dropshipping', 'follow4follow', 'parody', 'clickbait'],
            target_domains: ['youtube.com', 'github.com', 'substack.com', 'medium.com'],
            ambiguous_tokens: DEFAULT_AMBIGUOUS,
            disambiguation_suffixes: DEFAULT_SUFFIXES
        },
        {
            id: 'custom',
            name: 'Custom Search & Rules',
            search_query: 'software engineering',
            seeds: { x: ['karpathy_lab'], youtube: ['Fireship'], instagram: ['karpathy.lab'], bluesky: ['bsky.app'], github: ['torvalds'] },
            whitelist_keywords: ['engineering', 'software', 'open source'],
            blacklist_keywords: ['giveaway', 'crypto scam', 'spam'],
            target_domains: ['github.com'],
            ambiguous_tokens: DEFAULT_AMBIGUOUS,
            disambiguation_suffixes: DEFAULT_SUFFIXES
        }
    ];

    const NODES = [
        ['karpathy_lab', 'Neural Systems Lab', 'Open source deep learning, pytorch kernels, and llm training notes.', 185000, 'https://github.com/karpathy_lab', ['hf_hub_sim', 'ml_systems_ro', 'arxiv_digest', 'alexia_ml', 'vision_craft']],
        ['hf_hub_sim', 'Open Weights Hub', 'Machine learning models, transformers benchmarks, and datasets.', 420000, 'https://huggingface.co/openhub', ['karpathy_lab', 'pytorch_notes', 'rag_builder', 'alex_builds']],
        ['ml_systems_ro', 'Applied ML Bucharest', 'Researcher building computer vision pipelines and nlp evaluators in python.', 14200, 'https://github.com/ml-systems-ro', ['karpathy_lab', 'smart_factory_ai', 'andrea_iot', 'jordan_tech']],
        ['arxiv_digest', 'ML Paper Tracker', 'Daily curated machine learning & llm research summaries.', 67400, 'https://arxiv.org/list/cs.LG', ['rag_builder', 'pytorch_notes', 'vision_craft']],
        ['pytorch_notes', 'PyTorch Compilers', 'Deep learning kernel optimization, autograd & open source tooling.', 54100, 'https://github.com/pytorch-notes', ['karpathy_lab', 'rag_builder', 'ml_systems_ro']],
        ['rag_builder', 'Retrieval Engineer', 'Building production llm retrieval agents and python data science workflows.', 9800, 'https://huggingface.co/rag', ['arxiv_digest', 'ml_systems_ro', 'clean_code_notes']],
        ['vision_craft', 'Vision AI Lab', 'Computer vision benchmarks, segmentation models, and pytorch demos.', 23900, 'https://github.com/vision-craft', ['smart_factory_ai', 'ros2_control', 'alexia_ml']],
        ['smart_factory_ai', 'Industrial ML Systems', 'Quality control classifiers, sensor anomaly detection, and tabular ml.', 6200, 'https://kaggle.com/smartfactory', ['ml_systems_ro', 'esp32_makers', 'sam_robotics']],
        ['alex_builds', 'Alex Builds', 'Sharing software experiments and robotics weekend notes.', 12400, 'https://alexbuilds.example.com', ['karpathy_lab', 'esp32_makers']],
        ['alexia_ml', 'Alexia Research Notes', 'Studying statistics, coding, and ai visual essays.', 4100, '', ['arxiv_digest', 'dev_educators']],
        ['jordan_tech', 'Jordan Tech Desk', 'Weekly gadget commentary, open source reviews, and hardware.', 18600, 'https://youtube.com/@jordantech', ['pcb_workbench', 'clean_code_notes']],
        ['andrea_iot', 'Andrea Workshops', 'Tinkering with sensors, smart home relays, and home automation.', 3200, '', ['esp32_makers', 'iot_firmware']],
        ['sam_robotics', 'Sam Prototyping', 'CAD sketches, 3D printing brackets, and microcontroller builds.', 5100, 'https://github.com/sam-proto', ['ftc_chassis_lab', 'mechatronics_ro']],
        ['chris_circuits', 'Chris Bench', 'Soldering LED controllers, testing drivers with a multimeter.', 2700, '', ['pcb_workbench', 'solder_bench']],
        ['christina_pcb', 'Christina Hardware', 'Learning KiCad routing and electronics breadboard labs.', 1950, '', ['pcb_workbench']],
        ['studio_ai_daily', 'Studio Visuals', 'Creative workflow tooling and digital product explorations.', 31000, '', ['dev_educators', 'algo_visuals']],
        ['esp32_makers', 'ESP32 Makers Collective', 'Embedded C++, arduino shields, mqtt telemetry, and iot edge firmware.', 44800, 'https://hackaday.io/esp32makers', ['pcb_workbench', 'iot_firmware', 'solder_bench', 'chris_circuits', 'andrea_iot']],
        ['pcb_workbench', 'KiCad & PCB Lab', 'Multi-layer pcb layout, hardware debugging, kicad open source templates.', 28900, 'https://oshpark.com/pcbworkbench', ['esp32_makers', 'stm32_drivers', 'wokwi_sims']],
        ['iot_firmware', 'Edge Firmware Guild', 'Embedded rust & C++ for esp32, stm32, and smart home mqtt nodes.', 16400, 'https://github.com/iot-firmware', ['esp32_makers', 'stm32_drivers', 'systems_cli']],
        ['stm32_drivers', 'Bare-Metal MCU', 'Writing DMA, SPI, I2C, and CAN drivers on stm32 and esp32 hardware.', 21300, 'https://github.com/stm32-drivers', ['pcb_workbench', 'ros2_control']],
        ['wokwi_sims', 'Circuit Sim Lab', 'Browser electronics simulation for esp32, arduino, sensors, and servos.', 39200, 'https://wokwi.com', ['esp32_makers', 'ftc_chassis_lab']],
        ['solder_bench', 'SMD Rework & Repair', 'Hands-on soldering, power bus wiring, LED driver repair, diagnostics.', 11700, 'https://youtube.com/@solderbench', ['pcb_workbench', 'chris_circuits']],
        ['systems_cli', 'Systems & CLI Craft', 'Linux daemons, bash tooling, rust, and python developer utilities.', 52000, 'https://github.com/systems-cli', ['backend_craft', 'web_perf_lab', 'iot_firmware']],
        ['backend_craft', 'Backend Architecture', 'Java spring boot, postgresql tuning, docker compose, and clean sql.', 38400, 'https://github.com/backend-craft', ['systems_cli', 'web_perf_lab', 'postgres_internals']],
        ['web_perf_lab', 'Web Performance & UI', 'Vanilla javascript, css animations, browser devtools, and open source apps.', 24600, 'https://dev.to/webperflab', ['clean_code_notes', 'dev_educators']],
        ['clean_code_notes', 'Software Design Notes', 'Fullstack engineering patterns, testing pipelines, docker, and git.', 29500, 'https://substack.com/@cleancodenotes', ['backend_craft', 'systems_cli']],
        ['postgres_internals', 'SQL & Storage Engine', 'PostgreSQL indexing, WAL durability, sqlite concurrency, backend systems.', 41800, 'https://github.com/postgres-internals', ['backend_craft', 'systems_cli']],
        ['ros2_control', 'ROS2 Navigation Stack', 'Autonomous robotics, lidar slam, kinematics, and ros2 control loops.', 33700, 'https://github.com/ros2-control', ['ftc_chassis_lab', 'mechatronics_ro', 'sam_robotics']],
        ['ftc_chassis_lab', 'Robotics Competition Lab', 'FTC drivetrain cad, linear slides, servo mechanisms, and control theory.', 15900, 'https://grabcad.com/ftclab', ['mechatronics_ro', 'ros2_control', 'wokwi_sims']],
        ['mechatronics_ro', 'UPB Mechatronics Club', 'Mechatronics, esp32 actuator control, ultrasonic safety, and robotics.', 8900, 'https://github.com/mechatronics-ro', ['ftc_chassis_lab', 'esp32_makers', 'ml_systems_ro']],
        ['dev_educators', 'Engineering Workshops', 'Technical creator covering hackathon architecture, tutorials, coding.', 76000, 'https://youtube.com/@deveducators', ['algo_visuals', 'systems_digest', 'studio_ai_daily']],
        ['algo_visuals', 'Algorithms Visualized', 'Interactive animations for graph traversal, sorting, and neural networks.', 112000, 'https://github.com/algovisuals', ['dev_educators', 'karpathy_lab']],
        ['systems_digest', 'Weekly Systems Newsletter', 'Deep dive essays on databases, distributed queues, and linux.', 49200, 'https://substack.com/@systemsdigest', ['backend_craft', 'postgres_internals']],
        ['crypto_airdrop_promo', 'Free Token Drops', 'Join our crypto scam giveaway and airdrop claim today! follow4follow.', 84000, '', ['parody_alerts_spam']],
        ['parody_alerts_spam', 'Bot Parody Deals', 'Dropshipping deals & spam giveaway bot links every hour!', 1500, '', []]
    ];

    function mapHandle(base, plat) {
        if (plat === 'instagram') return base.replace(/_/g, '.');
        if (plat === 'youtube') return base.split('_').map(s => s[0].toUpperCase() + s.slice(1)).join('');
        if (plat === 'bluesky') return `${base.replace(/_/g, '-')}.bsky.social`;
        if (plat === 'github') return base.replace(/_/g, '-');
        return base;
    }

    function profileUrl(handle, plat) {
        if (plat === 'x') return `https://x.com/${handle}`;
        if (plat === 'youtube') return `https://www.youtube.com/@${handle}`;
        if (plat === 'instagram') return `https://www.instagram.com/${handle}/`;
        if (plat === 'bluesky') return `https://bsky.app/profile/${handle}`;
        if (plat === 'github') return `https://github.com/${handle}`;
        return `https://x.com/${handle}`;
    }

    function normalizeHandle(raw) {
        let s = String(raw || '').trim();
        if (!s) return '';
        if (s.includes('://') || s.startsWith('www.')) {
            try {
                const u = new URL(s.includes('://') ? s : `https://${s}`);
                let p = u.pathname.replace(/^\/+|\/+$/g, '');
                if (p.startsWith('profile/')) p = p.slice(8);
                if (/^(_u|c|user|channel)\//.test(p)) p = p.split('/').slice(1).join('/');
                if (p) s = p.split('/')[0];
            } catch { /* ignore */ }
        } else {
            s = s.split('?')[0].split('#')[0].replace(/\/+$/, '');
        }
        return s.replace(/^@+/, '').trim().toLowerCase().replace(/[.,;:)]+$/, '');
    }

    function containsTerm(haystack, term) {
        if (!term) return false;
        if (/^[a-z0-9]/.test(term) && /[a-z0-9]$/.test(term)) {
            const esc = term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
            return new RegExp(`(?<![a-z0-9])${esc}(?![a-z0-9])`).test(haystack);
        }
        return haystack.includes(term);
    }

    function detectAmbiguities(name, handle, ambigList, suffixList) {
        if (!ambigList || !ambigList.length) return [];
        const splitCamel = `${name} ${handle}`.replace(/([a-z])([A-Z])/g, '$1 $2').toLowerCase();
        const tokens = splitCamel.match(/[a-z0-9]+/g) || [];
        const ambSet = new Set(ambigList.map(s => s.toLowerCase()));
        const sufSet = new Set(suffixList.map(s => s.toLowerCase()));
        const flags = [];
        for (const tok of tokens) {
            if (ambSet.has(tok)) {
                const lbl = `ambiguous token: ${tok}`;
                if (!flags.includes(lbl)) flags.push(lbl);
                continue;
            }
            for (const base of ambSet) {
                if (tok.length > base.length && tok.startsWith(base)) {
                    const rem = tok.slice(base.length);
                    if (sufSet.has(rem)) {
                        const lbl = `suffix variant: ${tok} (${base}+${rem})`;
                        if (!flags.includes(lbl)) flags.push(lbl);
                        break;
                    }
                }
            }
        }
        return flags;
    }

    function scoreProfile(prof, cfg) {
        const plat = (prof.platform || cfg.platform || 'x').toLowerCase();
        const norm = normalizeHandle(prof.handle);
        const name = String(prof.display_name || '').trim();
        const bio = String(prof.bio || '').trim();
        const ext = String(prof.external_url || '').trim();
        const followers = prof.followers == null || prof.followers === '' ? null : Number(prof.followers);

        const hay = `${norm} ${name} ${bio} ${ext}`.toLowerCase();
        const urlHay = `${ext} ${bio}`.toLowerCase();
        const hasDepth = prof.depth != null && prof.depth !== '' && !Number.isNaN(Number(prof.depth));
        const depth = hasDepth ? Number(prof.depth) : null;

        const wl = [...new Set((cfg.whitelist_keywords || []).map(s => s.trim().toLowerCase()).filter(Boolean))].filter(t => containsTerm(hay, t));
        const bl = [...new Set((cfg.blacklist_keywords || []).map(s => s.trim().toLowerCase()).filter(Boolean))].filter(t => containsTerm(hay, t));
        const doms = [...new Set((cfg.target_domains || []).map(s => s.trim().toLowerCase()).filter(Boolean))].filter(d => urlHay.includes(d));
        const flags = detectAmbiguities(name, norm, cfg.ambiguous_tokens || [], cfg.disambiguation_suffixes || []);

        let score = 0;
        const reasons = [];
        if (wl.length) {
            const pts = Math.min(66, wl.length * 22);
            score += pts;
            reasons.push(`+${pts} whitelist (${wl.slice(0, 4).join(', ')})`);
        }
        if (doms.length) {
            score += 15;
            reasons.push(`+15 target domain (${doms.join(', ')})`);
        } else if (ext.startsWith('http://') || ext.startsWith('https://')) {
            score += 8;
            reasons.push('+8 personal website');
        }
        if (followers != null && !Number.isNaN(followers)) {
            if (followers >= cfg.min_followers && followers <= cfg.max_followers) {
                score += 15;
                reasons.push(`+15 followers (${followers.toLocaleString()})`);
            } else {
                score -= 10;
                reasons.push('-10 followers outside range');
            }
        }
        if (depth !== null) {
            if (depth === 0) {
                score += 20;
                reasons.push('+20 explicit seed (depth 0)');
            } else if (depth === 1) {
                score += 10;
                reasons.push('+10 direct graph neighbor (depth 1)');
            }
        }
        if (bl.length) {
            const pen = cfg.hard_reject_blacklist ? 60 : 35 * bl.length;
            score -= pen;
            reasons.push(`-${pen} blacklist (${bl.join(', ')})`);
        }
        score = Math.max(0, Math.min(100, score));

        let status = 'rejected';
        const useAmbTriage = cfg.enable_ambiguity_triage !== false;
        if (bl.length && cfg.hard_reject_blacklist) {
            status = 'rejected';
            reasons.push('Hard-rejected by blacklist');
        } else if (useAmbTriage && flags.length && wl.length < 2 && score >= cfg.review_threshold) {
            status = 'review';
            reasons.push(`Needs Review (${flags[0]})`);
        } else if (score >= cfg.approve_threshold) {
            status = 'approved';
            reasons.push(`Auto-approved (score ${score} >= ${cfg.approve_threshold})`);
        } else if (score >= cfg.review_threshold) {
            status = 'review';
            reasons.push(`Borderline score (${score})`);
        } else {
            reasons.push(`Rejected (score ${score} < ${cfg.review_threshold})`);
        }

        return {
            platform: plat,
            handle: prof.handle.replace(/^@+/, '') || norm,
            normalized_handle: norm,
            display_name: name,
            bio,
            followers,
            external_url: ext,
            profile_url: prof.profile_url || profileUrl(norm, plat),
            depth: prof.depth || 0,
            discovered_from: prof.discovered_from || '',
            score,
            status,
            review_override: null,
            effective_status: status,
            matched_whitelist: wl,
            matched_blacklist: bl,
            matched_domains: doms,
            ambiguity_flags: flags,
            reasons
        };
    }

    const PLATFORM_DEMO_ALIASES = {
        youtube: {
            AndrejKarpathy: 'karpathy_lab',
            '3blue1brown': 'algo_visuals',
            TwoMinutePapers: 'arxiv_digest',
            AndreasSpiess: 'esp32_makers',
            GreatScottLab: 'pcb_workbench',
            BenEater: 'solder_bench',
            Fireship: 'web_perf_lab',
            Computerphile: 'systems_cli',
            ByteByteGo: 'backend_craft',
            BostonDynamics: 'ros2_control',
            StuffMadeHere: 'mechatronics_ro',
            JamesBruton: 'ftc_chassis_lab',
            Veritasium: 'dev_educators'
        },
        github: {
            torvalds: 'systems_cli',
            karpathy: 'karpathy_lab',
            rasbt: 'hf_hub_sim',
            espressif: 'esp32_makers',
            adafruit: 'pcb_workbench',
            micropython: 'iot_firmware',
            tiangolo: 'backend_craft',
            pallets: 'clean_code_notes',
            mitsuhiko: 'systems_cli',
            ros2: 'ros2_control',
            gazebosim: 'ftc_chassis_lab',
            'FIRST-Tech-Challenge': 'mechatronics_ro',
            '3b1b': 'algo_visuals',
            TheAlgorithms: 'dev_educators',
            'codecrafters-io': 'systems_digest'
        },
        bluesky: {
            'bsky.app': 'karpathy_lab',
            'huggingface.co': 'hf_hub_sim',
            'natolambert.bsky.social': 'karpathy_lab',
            'yann-lecun.bsky.social': 'hf_hub_sim',
            'jay.bsky.team': 'ml_systems_ro',
            'adafruit.com': 'esp32_makers',
            'hackaday.io': 'pcb_workbench',
            'hackadayofficial.bsky.social': 'pcb_workbench',
            'jennylist.bsky.social': 'iot_firmware',
            'pfrazee.com': 'systems_cli',
            'simonwillison.net': 'dev_educators',
            'openrobotics.org': 'ros2_control'
        }
    };

    function buildGraphForPlatform(plat) {
        const map = {};
        for (const [base, name, bio, followers, ext, nb] of NODES) {
            const h = mapHandle(base, plat);
            map[h.toLowerCase()] = {
                platform: plat,
                handle: h,
                display_name: name,
                bio,
                followers,
                external_url: ext,
                profile_url: profileUrl(h, plat),
                following: nb.map(n => mapHandle(n, plat))
            };
        }
        const aliases = PLATFORM_DEMO_ALIASES[plat];
        if (aliases) {
            for (const [alias, baseTarget] of Object.entries(aliases)) {
                const targetKey = mapHandle(baseTarget, plat).toLowerCase();
                if (map[targetKey] && !map[alias.toLowerCase()]) {
                    map[alias.toLowerCase()] = {
                        ...map[targetKey],
                        handle: alias,
                        profile_url: profileUrl(alias, plat)
                    };
                }
            }
        }
        return map;
    }

    function csvCell(val) {
        const s = val == null ? '' : String(val);
        const safe = /^[=+\-@\t\r]/.test(s) ? `'${s}` : s;
        return `"${safe.replace(/"/g, '""')}"`;
    }

    function profilesToCsv(profiles) {
        const head = 'platform,handle,display_name,score,status,followers,external_url,profile_url,matched_whitelist,ambiguity_flags,bio';
        const lines = profiles.map(p => [
            p.platform, p.handle, p.display_name, p.score, p.effective_status || p.status,
            p.followers ?? '', p.external_url || '', p.profile_url || '',
            (p.matched_whitelist || []).join(', '), (p.ambiguity_flags || []).join('; '), p.bio || ''
        ].map(csvCell).join(','));
        return `${head}\n${lines.join('\n')}\n`;
    }

    function auditToCsv(rows, category) {
        const head = 'category,platform,handle,profile_url,timestamp';
        const lines = rows.map(r => [
            category, r.platform || '', r.handle || '', r.profile_url || '', r.timestamp ?? ''
        ].map(csvCell).join(','));
        return `${head}\n${lines.join('\n')}\n`;
    }

    function parseCsv(text) {
        const rows = [];
        let row = [], val = '', inQuotes = false;
        for (let i = 0; i < text.length; i++) {
            const ch = text[i];
            if (inQuotes) {
                if (ch === '"' && text[i + 1] === '"') { val += '"'; i++; }
                else if (ch === '"') inQuotes = false;
                else val += ch;
            } else if (ch === '"') inQuotes = true;
            else if (ch === ',') { row.push(val); val = ''; }
            else if (ch === '\n' || ch === '\r') {
                if (ch === '\r' && text[i + 1] === '\n') i++;
                row.push(val);
                if (row.some(c => c.trim() !== '')) rows.push(row);
                row = []; val = '';
            } else val += ch;
        }
        if (val !== '' || row.length) {
            row.push(val);
            if (row.some(c => c.trim() !== '')) rows.push(row);
        }
        if (rows.length < 2) return [];
        const headers = rows[0].map(h => h.trim().toLowerCase());
        return rows.slice(1).map(cols => {
            const obj = {};
            headers.forEach((h, idx) => { obj[h] = (cols[idx] || '').trim(); });
            return obj;
        });
    }

    function clientDeduplicate(content, fmt, defaultPlat, cfg) {
        const trimmed = content.trim();
        const isJson = fmt === 'json' || (fmt === 'auto' && (trimmed.startsWith('[') || trimmed.startsWith('{')));
        let rawRows = [];
        if (isJson) {
            const parsed = JSON.parse(trimmed);
            if (parsed.relationships_following) {
                rawRows = parsed.relationships_following.flatMap(e => (e.string_list_data || []).map(x => ({ platform: 'instagram', handle: x.value || e.title || x.href, profile_url: x.href || '' })));
            } else {
                const arr = Array.isArray(parsed) ? parsed : (parsed.profiles || parsed.items || []);
                rawRows = arr.map(r => (typeof r === 'string' ? { platform: defaultPlat, handle: r } : r));
            }
        } else {
            rawRows = parseCsv(trimmed).map(r => ({
                platform: r.platform || r.network || defaultPlat,
                handle: r.handle || r.username || r['twitter profile url'] || r.profile_url || r.url || '',
                display_name: r.display_name || r.name || '',
                bio: r.bio || r.description || '',
                followers: r.followers || r['follower count'] || null,
                external_url: r.external_url || r['link url'] || r.website || '',
                profile_url: r.profile_url || r['twitter profile url'] || ''
            })).filter(r => r.handle);
        }

        const unique = new Map();
        for (const r of rawRows) {
            const plat = (r.platform || defaultPlat).toLowerCase();
            const norm = normalizeHandle(r.handle || r.profile_url);
            if (!norm) continue;
            const k = `${plat}::${norm}`;
            if (!unique.has(k)) unique.set(k, { ...r, platform: plat, handle: norm });
        }

        const scored = [...unique.values()].map(u => scoreProfile(u, cfg)).sort((a, b) => b.score - a.score);
        return {
            rows_read: rawRows.length,
            unique_count: scored.length,
            duplicates_removed: Math.max(0, rawRows.length - scored.length),
            approved_count: scored.filter(p => p.status === 'approved').length,
            review_count: scored.filter(p => p.status === 'review').length,
            rejected_count: scored.filter(p => p.status === 'rejected').length,
            profiles: scored
        };
    }

    // Relationship Audit Helpers (Client-side parity)
    function parseIgEntries(entries, plat) {
        const out = [];
        for (const entry of entries || []) {
            if (!entry || typeof entry !== 'object') continue;
            const title = String(entry.title || '').trim();
            const slist = entry.string_list_data;
            if (Array.isArray(slist) && slist.length) {
                for (const item of slist) {
                    const raw = String(item.value || title || item.href || '').trim();
                    const norm = normalizeHandle(raw || item.href || '');
                    if (norm) out.push({ platform: plat, handle: raw.replace(/^@+/, '') || norm, normalized_handle: norm, profile_url: profileUrl(norm, plat), timestamp: item.timestamp ?? null });
                }
            } else if (title) {
                const norm = normalizeHandle(title);
                if (norm) out.push({ platform: plat, handle: title, normalized_handle: norm, profile_url: profileUrl(norm, plat), timestamp: null });
            }
        }
        return out;
    }

    function dedupeSimple(rows, plat) {
        const map = new Map();
        for (const r of rows || []) {
            const norm = normalizeHandle(r.normalized_handle || r.handle || '');
            if (!norm || map.has(norm)) continue;
            map.set(norm, {
                platform: (r.platform || plat).toLowerCase(),
                handle: String(r.handle || norm).replace(/^@+/, '') || norm,
                normalized_handle: norm,
                profile_url: r.profile_url || profileUrl(norm, plat),
                timestamp: r.timestamp ?? null
            });
        }
        return [...map.values()];
    }

    const IG_RESERVED = new Set(['p', 'reel', 'reels', 'explore', 'accounts', 'stories', 'direct', 'about', 'legal', 'developer']);

    function extractJsonRows(parsed, plat) {
        if (!parsed) return [];
        if (parsed.relationships_following) return parseIgEntries(parsed.relationships_following, plat);
        if (parsed.relationships_followers) return parseIgEntries(parsed.relationships_followers, plat);
        let arr = parsed;
        if (!Array.isArray(arr) && typeof arr === 'object') {
            arr = parsed.followers || parsed.following || parsed.profiles || parsed.items || parsed.accounts || parsed.data || [];
        }
        if (!Array.isArray(arr)) return [];
        if (arr.length && typeof arr[0] === 'object' && ('string_list_data' in arr[0] || 'title' in arr[0])) {
            return parseIgEntries(arr, plat);
        }
        return arr.map(x => typeof x === 'string' ? { handle: x } : { handle: x.handle || x.username || x.value || x.profile_url || '' });
    }

    function parseConcatJsonChunks(text) {
        const chunks = [];
        let start = -1, depth = 0, inStr = false, esc = false;
        for (let i = 0; i < text.length; i++) {
            const ch = text[i];
            if (inStr) {
                if (esc) esc = false;
                else if (ch === '\\') esc = true;
                else if (ch === '"') inStr = false;
                continue;
            }
            if (ch === '"') { inStr = true; continue; }
            if (ch === '{' || ch === '[') {
                if (depth === 0) start = i;
                depth++;
            } else if (ch === '}' || ch === ']') {
                depth--;
                if (depth === 0 && start !== -1) {
                    chunks.push(JSON.parse(text.slice(start, i + 1)));
                    start = -1;
                }
            }
        }
        return chunks;
    }

    function parseHandleList(content, defaultPlat = 'instagram') {
        const text = String(content || '').trim();
        if (!text) return [];
        const plat = defaultPlat.toLowerCase();
        if (text.startsWith('<') || (/href=/i.test(text) && /instagram\.com\//i.test(text))) {
            const htmlRows = [];
            const re = /href=["']https?:\/\/(?:www\.)?instagram\.com\/(?:_u\/)?([A-Za-z0-9._]+)\/?(?:\?[^"']*)?["']/gi;
            let m;
            while ((m = re.exec(text)) !== null) {
                const seg = m[1].trim();
                const norm = normalizeHandle(seg);
                if (norm && !IG_RESERVED.has(norm)) htmlRows.push({ handle: seg });
            }
            if (htmlRows.length) return dedupeSimple(htmlRows, plat);
        }
        if (text.startsWith('{') || text.startsWith('[')) {
            let chunks;
            try {
                chunks = [JSON.parse(text)];
            } catch {
                chunks = parseConcatJsonChunks(text);
            }
            const merged = [];
            for (const c of chunks) merged.push(...extractJsonRows(c, plat));
            return dedupeSimple(merged, plat);
        }
        const lines = text.split(/\r?\n/).map(l => l.trim()).filter(Boolean);
        const hdr = new Set(lines[0].split(',').map(s => s.trim().toLowerCase()));
        if (lines.length > 1 && [...hdr].some(h => ['handle', 'username', 'user', 'account', 'profile_url', 'url', 'value'].includes(h))) {
            return dedupeSimple(parseCsv(text).map(r => ({
                handle: r.handle || r.username || r.user || r.account || r.profile_url || r.url || r.value || ''
            })).filter(r => r.handle && !hdr.has(r.handle.toLowerCase())), plat);
        }
        return dedupeSimple(lines.map(l => ({ handle: l.split(',')[0].trim().replace(/^"|"$/g, '') })), plat);
    }

    function compareRelationships(followersRows, followingRows, ignoreList = [], prevFollowersRows = null, platform = 'instagram') {
        const followers = dedupeSimple(followersRows, platform);
        const following = dedupeSimple(followingRows, platform);
        const ignoredSet = new Set((ignoreList || []).map(h => normalizeHandle(h)).filter(Boolean));
        const followersMap = new Map(followers.map(r => [r.normalized_handle, r]));
        const followingMap = new Map(following.map(r => [r.normalized_handle, r]));

        const mutualKeys = [...followingMap.keys()].filter(k => followersMap.has(k)).sort();
        const fansKeys = [...followersMap.keys()].filter(k => !followingMap.has(k)).sort();
        const notBackAll = [...followingMap.keys()].filter(k => !followersMap.has(k)).sort();
        const notBackKeys = notBackAll.filter(k => !ignoredSet.has(k));
        const ignoredKeys = notBackAll.filter(k => ignoredSet.has(k));

        let recentUnfollowers = [];
        let newFollowers = [];
        if (prevFollowersRows) {
            const prevClean = dedupeSimple(prevFollowersRows, platform);
            const prevMap = new Map(prevClean.map(r => [r.normalized_handle, r]));
            recentUnfollowers = [...prevMap.keys()].filter(k => !followersMap.has(k)).sort().map(k => prevMap.get(k));
            newFollowers = [...followersMap.keys()].filter(k => !prevMap.has(k)).sort().map(k => followersMap.get(k));
        }

        const ratio = following.length ? Math.round((mutualKeys.length / following.length) * 1000) / 10 : 0.0;
        return {
            platform,
            generated_at: Date.now() / 1000,
            stats: {
                followers_count: followers.length,
                following_count: following.length,
                mutuals_count: mutualKeys.length,
                not_following_back_count: notBackKeys.length,
                fans_only_count: fansKeys.length,
                ignored_count: ignoredKeys.length,
                follow_back_ratio: ratio,
                recent_unfollowers_count: recentUnfollowers.length,
                new_followers_count: newFollowers.length
            },
            not_following_back: notBackKeys.map(k => followingMap.get(k)),
            fans_only: fansKeys.map(k => followersMap.get(k)),
            mutuals: mutualKeys.map(k => followingMap.get(k)),
            ignored_matches: ignoredKeys.map(k => followingMap.get(k)),
            recent_unfollowers: recentUnfollowers,
            new_followers: newFollowers,
            raw_followers: followers,
            raw_following: following
        };
    }

    const SNAP_KEY = 'sg_audit_snapshots_v1';
    let memSnapshots = [];
    function readSnapshots() {
        try {
            const raw = localStorage.getItem(SNAP_KEY);
            return raw ? JSON.parse(raw) : [];
        } catch { return memSnapshots; }
    }
    function writeSnapshots(list) {
        memSnapshots = list;
        try { localStorage.setItem(SNAP_KEY, JSON.stringify(list)); } catch { /* ignore */ }
    }

    const state = { runs: new Map(), credentials: [], nextPid: 1 };
    function sleep(ms) { return new Promise(res => setTimeout(res, ms)); }

    async function fetchBlueskyProfile(handle) {
        const resp = await fetch(`https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile?actor=${encodeURIComponent(handle)}`);
        if (!resp.ok) return null;
        const d = await resp.json();
        const bio = d.description || '';
        const m = bio.match(/https?:\/\/[^\s"'<>)]+/);
        return { platform: 'bluesky', handle: d.handle, display_name: d.displayName || d.handle, bio, followers: d.followersCount, external_url: m ? m[0] : '', profile_url: `https://bsky.app/profile/${d.handle}` };
    }

    async function searchBlueskySeeds(query, limit = 5) {
        const q = String(query || 'open source ai').trim() || 'open source ai';
        const safeLimit = Math.max(1, Math.min(25, Number(limit) || 5));
        const resp = await fetch(`https://public.api.bsky.app/xrpc/app.bsky.actor.searchActors?q=${encodeURIComponent(q)}&limit=${safeLimit}`);
        if (!resp.ok) return [];
        const d = await resp.json();
        return (d.actors || []).map(a => a.handle).filter(Boolean).slice(0, safeLimit);
    }

    async function fetchBlueskyFollowing(handle, limit) {
        const safeLimit = Math.max(1, Math.min(50, Number(limit) || 12));
        const resp = await fetch(`https://public.api.bsky.app/xrpc/app.bsky.graph.getFollows?actor=${encodeURIComponent(handle)}&limit=${safeLimit}`);
        if (!resp.ok) return [];
        const d = await resp.json();
        return (d.follows || []).map(f => f.handle).filter(Boolean);
    }

    async function fetchBlueskyFollowers(handle, limit) {
        const safeLimit = Math.max(1, Math.min(100, Number(limit) || 80));
        const resp = await fetch(`https://public.api.bsky.app/xrpc/app.bsky.graph.getFollowers?actor=${encodeURIComponent(handle)}&limit=${safeLimit}`);
        if (!resp.ok) return [];
        const d = await resp.json();
        return (d.followers || []).map(f => f.handle).filter(Boolean);
    }

    const GH_HEADERS = { Accept: 'application/vnd.github+json' };

    function checkGitHubRateLimit(resp) {
        if (resp.status === 403 || resp.status === 429) {
            throw new Error('GitHub public rate limit (60 req/hr) reached — clone & run locally with a GitHub PAT in Vault for 5,000 req/hr.');
        }
    }

    async function searchGitHubSeeds(query, limit = 5) {
        const q = String(query || 'embedded esp32 python').trim() || 'embedded esp32 python';
        const safeLimit = Math.max(1, Math.min(20, Number(limit) || 5));
        const resp = await fetch(`https://api.github.com/search/users?q=${encodeURIComponent(q)}&per_page=${safeLimit}`, { headers: GH_HEADERS });
        checkGitHubRateLimit(resp);
        if (!resp.ok) return [];
        const d = await resp.json();
        return (d.items || []).map(u => u.login).filter(Boolean).slice(0, safeLimit);
    }

    async function fetchGitHubProfile(handle) {
        const norm = normalizeHandle(handle);
        if (!norm) return null;
        const resp = await fetch(`https://api.github.com/users/${encodeURIComponent(norm)}`, { headers: GH_HEADERS });
        checkGitHubRateLimit(resp);
        if (!resp.ok) return null;
        const d = await resp.json();
        let blog = String(d.blog || '').trim();
        if (blog && !/^https?:\/\//i.test(blog)) blog = `https://${blog}`;
        const bioParts = [];
        const rawBio = String(d.bio || '').trim();
        if (rawBio) bioParts.push(rawBio);
        const company = String(d.company || '').trim();
        if (company) bioParts.push(`Company: ${company}`);
        const location = String(d.location || '').trim();
        if (location) bioParts.push(`Location: ${location}`);
        if (typeof d.public_repos === 'number' && d.public_repos > 0) bioParts.push(`${d.public_repos} public repos`);
        return {
            platform: 'github',
            handle: d.login || norm,
            display_name: d.name || d.login || norm,
            bio: bioParts.join(' · '),
            followers: d.followers,
            external_url: blog,
            profile_url: d.html_url || `https://github.com/${norm}`
        };
    }

    async function fetchGitHubList(handle, edgeType, limit) {
        const perPage = Math.max(1, Math.min(100, limit || 12));
        const resp = await fetch(`https://api.github.com/users/${encodeURIComponent(handle)}/${edgeType}?per_page=${perPage}`, { headers: GH_HEADERS });
        checkGitHubRateLimit(resp);
        if (!resp.ok) throw new Error(`GitHub HTTP ${resp.status}`);
        const d = await resp.json();
        return Array.isArray(d) ? d.map(u => u.login).filter(Boolean) : [];
    }

    function addLog(rec, level, wid, msg) {
        rec.logs.push({ ts: Date.now() / 1000, level, worker_id: wid, message: msg });
        if (rec.logs.length > 200) rec.logs.shift();
    }

    function recomputeCounts(rec) {
        const list = [...rec.profiles.values()];
        rec.run.unique_profiles = list.length;
        rec.run.approved_count = list.filter(p => p.effective_status === 'approved').length;
        rec.run.review_count = list.filter(p => p.effective_status === 'review').length;
        rec.run.rejected_count = list.filter(p => p.effective_status === 'rejected').length;
    }

    async function launchBrowserWorkers(rec) {
        const cfg = rec.run.config;
        const demoGraph = buildGraphForPlatform(cfg.platform);
        const liveBsky = cfg.platform === 'bluesky' && cfg.mode === 'live';
        const liveGitHub = cfg.platform === 'github' && cfg.mode === 'live';
        const maxFollowing = Math.max(1, Math.min(50, Number(cfg.max_following_per_node) || 12));

        rec.run.status = 'running';
        addLog(rec, 'INFO', 'browser-orch', `Started ${cfg.platform.toUpperCase()} (${cfg.mode.toUpperCase()}) with ${cfg.workers} async worker(s).`);

        if (!rec.frontier.length && !rec.seenFrontier.size) {
            let seeds = (cfg.seed_handles && cfg.seed_handles.length) ? [...cfg.seed_handles] : [];
            if (!seeds.length && (liveBsky || liveGitHub)) {
                try {
                    seeds = liveBsky
                        ? await searchBlueskySeeds(cfg.search_query, 5)
                        : await searchGitHubSeeds(cfg.search_query, 5);
                    if (seeds.length) {
                        addLog(rec, 'INFO', 'browser-orch', `Seed search returned ${seeds.length} account(s): ${seeds.slice(0, 5).join(', ')}`);
                    }
                } catch (err) {
                    addLog(rec, 'WARN', 'browser-orch', `Seed search failed (${err.message}); falling back to preset seeds.`);
                }
            }
            if (!seeds.length) {
                seeds = PRESETS.find(p => p.id === cfg.preset_id)?.seeds[cfg.platform] || [Object.keys(demoGraph)[0]];
            }
            for (const s of seeds) {
                const n = normalizeHandle(s);
                if (n && !rec.seenFrontier.has(n)) {
                    rec.seenFrontier.add(n);
                    rec.frontier.push({ handle: s, norm: n, depth: 0, from: 'seed' });
                }
            }
        }

        rec.workers = Array.from({ length: cfg.workers }, (_, i) => ({
            worker_id: `worker-${i + 1}`, state: 'idle', current_handle: '', processed_count: 0, slot_label: liveBsky ? 'public-atproto' : (liveGitHub ? 'github-public' : 'browser-sim')
        }));
        let activeWorkers = cfg.workers;

        rec.workers.forEach(async (w) => {
            while (!rec.stopped) {
                while (rec.paused && !rec.stopped) { w.state = 'paused'; w.current_handle = ''; await sleep(100); }
                if (rec.stopped || rec.run.unique_profiles >= cfg.max_profiles) break;
                const item = rec.frontier.shift();
                if (!item) {
                    if (!rec.workers.some(other => other !== w && other.state === 'fetching')) break;
                    w.state = 'waiting';
                    await sleep(120);
                    continue;
                }
                w.state = 'fetching';
                w.current_handle = item.norm;
                try {
                    const raw = liveBsky
                        ? await fetchBlueskyProfile(item.handle)
                        : (liveGitHub ? await fetchGitHubProfile(item.handle) : (demoGraph[item.norm] || null));
                    rec.run.total_processed += 1;
                    if (raw) {
                        const scored = scoreProfile({ ...raw, depth: item.depth, discovered_from: item.from }, cfg);
                        if (!rec.profiles.has(scored.normalized_handle) && rec.run.unique_profiles < cfg.max_profiles) {
                            scored.id = state.nextPid++;
                            rec.profiles.set(scored.normalized_handle, scored);
                            recomputeCounts(rec);
                            w.processed_count += 1;
                            addLog(rec, 'INFO', w.worker_id, `Saved @${scored.normalized_handle} [score=${scored.score}, status=${scored.status}]`);
                            if (item.depth < cfg.max_depth) {
                                const neighbors = liveBsky
                                    ? await fetchBlueskyFollowing(item.handle, maxFollowing)
                                    : (liveGitHub
                                        ? await fetchGitHubList(item.norm, 'following', maxFollowing)
                                        : (demoGraph[item.norm]?.following || []).slice(0, maxFollowing));
                                for (const nb of neighbors) {
                                    const nbNorm = normalizeHandle(nb);
                                    if (!nbNorm || nbNorm === item.norm) continue;
                                    const ek = `${item.norm}->${nbNorm}`;
                                    if (!rec.edgeKeys.has(ek)) { rec.edgeKeys.add(ek); rec.edges.push({ source: item.norm, target: nbNorm }); }
                                    if (!rec.seenFrontier.has(nbNorm)) {
                                        rec.seenFrontier.add(nbNorm);
                                        rec.frontier.push({ handle: nb, norm: nbNorm, depth: item.depth + 1, from: item.norm });
                                    } else {
                                        rec.run.duplicates_skipped += 1;
                                    }
                                }
                            }
                        } else {
                            rec.run.duplicates_skipped += 1;
                        }
                    }
                } catch (err) {
                    addLog(rec, 'WARN', w.worker_id, `Failed @${item.norm}: ${err.message}`);
                }
                w.state = 'sleeping';
                await sleep(Math.max(40, 1000 * (cfg.interval_min + Math.random() * Math.max(0, cfg.interval_max - cfg.interval_min))));
            }
            w.state = 'stopped';
            w.current_handle = '';
            activeWorkers -= 1;
            if (activeWorkers === 0 && !rec.stopped && rec.run.status !== 'stopped') {
                rec.run.status = 'completed';
                addLog(rec, 'INFO', 'browser-orch', `Completed run: ${rec.run.unique_profiles} unique entities.`);
            }
        });
    }

    const CUSTOM_PRESET_KEY = 'sg_custom_presets_v1';
    let memCustomPresets = [];
    function readCustomPresets() {
        try {
            const raw = localStorage.getItem(CUSTOM_PRESET_KEY);
            return raw ? JSON.parse(raw) : [];
        } catch { return memCustomPresets; }
    }
    function writeCustomPresets(list) {
        memCustomPresets = list;
        try { localStorage.setItem(CUSTOM_PRESET_KEY, JSON.stringify(list)); } catch { /* ignore */ }
    }

    function computeInDegrees(edges) {
        const deg = new Map();
        const seenPairs = new Set();
        for (const e of edges || []) {
            const k = `${e.source}->${e.target}`;
            if (seenPairs.has(k)) continue;
            seenPairs.add(k);
            deg.set(e.target, (deg.get(e.target) || 0) + 1);
        }
        return deg;
    }

    window.SocialGraphDemoEngine = {
        getMeta() { return { platforms: PLATFORMS, presets: [...PRESETS, ...readCustomPresets()] }; },
        listCustomPresets() { return readCustomPresets(); },
        saveCustomPreset(preset) {
            const name = String(preset?.name || '').trim();
            if (!name) throw new Error('Preset name is required.');
            const list = readCustomPresets();
            const id = (preset.id && String(preset.id).startsWith('custom_'))
                ? preset.id
                : `custom_${name.toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 18)}_${Math.random().toString(16).slice(2, 6)}`;
            const entry = { ...preset, id, name, is_custom: true };
            const filtered = list.filter(p => p.id !== id);
            filtered.unshift(entry);
            writeCustomPresets(filtered);
            return entry;
        },
        deleteCustomPreset(id) {
            writeCustomPresets(readCustomPresets().filter(p => p.id !== id));
        },
        createRun(config, autoStart = true) {
            const id = `demo-${Math.random().toString(16).slice(2, 10)}`;
            const rec = {
                run: { id, platform: config.platform, mode: config.mode, preset_id: config.preset_id, status: 'idle', config, total_processed: 0, unique_profiles: 0, duplicates_skipped: 0, approved_count: 0, review_count: 0, rejected_count: 0 },
                profiles: new Map(), edges: [], edgeKeys: new Set(), frontier: [], seenFrontier: new Set(), logs: [], workers: [], paused: false, stopped: false
            };
            state.runs.set(id, rec);
            if (autoStart) launchBrowserWorkers(rec);
            return { run: rec.run, workers: rec.workers };
        },
        action(runId, act) {
            const rec = state.runs.get(runId);
            if (!rec) return null;
            if (act === 'pause') { rec.paused = true; rec.run.status = 'paused'; addLog(rec, 'INFO', 'browser-orch', 'Paused by user.'); }
            else if (act === 'resume') { rec.paused = false; rec.run.status = 'running'; addLog(rec, 'INFO', 'browser-orch', 'Resumed by user.'); }
            else if (act === 'stop') { rec.stopped = true; rec.paused = false; rec.run.status = 'stopped'; addLog(rec, 'WARN', 'browser-orch', 'Stopped by user.'); }
            return { run: rec.run, workers: rec.workers };
        },
        getRun(runId) {
            const rec = state.runs.get(runId);
            return rec ? { run: rec.run, workers: rec.workers } : null;
        },
        getProfiles(runId, statusFilter = '', search = '', sort = 'score_desc') {
            const rec = state.runs.get(runId);
            if (!rec) return [];
            const deg = computeInDegrees(rec.edges);
            let list = [...rec.profiles.values()].map(p => ({ ...p, in_degree: deg.get(p.normalized_handle) || 0 }));
            if (statusFilter) list = list.filter(p => p.effective_status === statusFilter);
            if (search.trim()) {
                const q = search.trim().toLowerCase();
                list = list.filter(p => p.handle.toLowerCase().includes(q) || p.display_name.toLowerCase().includes(q) || p.bio.toLowerCase().includes(q));
            }
            if (sort === 'followers_desc') list.sort((a, b) => (b.followers || 0) - (a.followers || 0));
            else if (sort === 'score_asc') list.sort((a, b) => a.score - b.score || (a.followers || 0) - (b.followers || 0));
            else if (sort === 'hub_desc') list.sort((a, b) => (b.in_degree || 0) - (a.in_degree || 0) || b.score - a.score);
            else if (sort === 'ambiguous_first') list.sort((a, b) => ((b.ambiguity_flags?.length ? 1 : 0) - (a.ambiguity_flags?.length ? 1 : 0)) || b.score - a.score);
            else if (sort === 'depth_asc') list.sort((a, b) => a.depth - b.depth || b.score - a.score);
            else if (sort === 'recent') list.sort((a, b) => b.id - a.id);
            else list.sort((a, b) => b.score - a.score || (b.followers || 0) - (a.followers || 0));
            return list;
        },
        listRuns() {
            return [...state.runs.values()].map(r => r.run).reverse();
        },
        deleteRun(runId) {
            const rec = state.runs.get(runId);
            if (!rec) return false;
            rec.stopped = true;
            rec.paused = false;
            state.runs.delete(runId);
            return true;
        },
        deleteAllRuns() {
            for (const rec of state.runs.values()) {
                rec.stopped = true;
                rec.paused = false;
            }
            const count = state.runs.size;
            state.runs.clear();
            return count;
        },
        getMasterProfiles(statusFilter = 'approved', platformFilter = '') {
            const map = new Map();
            let totalRows = 0;
            for (const rec of state.runs.values()) {
                const deg = computeInDegrees(rec.edges);
                for (const p of rec.profiles.values()) {
                    const eff = p.effective_status || p.status;
                    if (statusFilter && eff !== statusFilter) continue;
                    if (platformFilter && p.platform !== platformFilter) continue;
                    totalRows += 1;
                    const key = `${p.platform}::${p.normalized_handle}`;
                    const inDeg = deg.get(p.normalized_handle) || 0;
                    const prev = map.get(key);
                    if (!prev || p.score > prev.score) {
                        map.set(key, { ...p, in_degree: Math.max(inDeg, prev?.in_degree || 0), seen_in_runs: (prev?.seen_in_runs || 0) + 1 });
                    } else {
                        prev.seen_in_runs += 1;
                        prev.in_degree = Math.max(prev.in_degree || 0, inDeg);
                    }
                }
            }
            const profiles = [...map.values()].sort((a, b) => b.score - a.score || (b.followers || 0) - (a.followers || 0));
            return { runs_scanned: state.runs.size, total_rows: totalRows, unique_count: profiles.length, duplicates_merged: Math.max(0, totalRows - profiles.length), profiles };
        },
        reviewProfile(runId, pid, decision, addWl = '', addBl = '') {
            const rec = state.runs.get(runId);
            if (!rec) return null;
            for (const p of rec.profiles.values()) {
                if (p.id === pid) {
                    p.review_override = decision;
                    p.effective_status = decision;
                    recomputeCounts(rec);
                    if (addWl) addLog(rec, 'INFO', 'review', `Added '${addWl}' to whitelist rules.`);
                    if (addBl) addLog(rec, 'INFO', 'review', `Added '${addBl}' to blacklist rules.`);
                    return { profile: p, run: rec.run };
                }
            }
            return null;
        },
        bulkReview(runId, decision, { sourceStatus = 'review', minScore = null, search = '' } = {}) {
            const rec = state.runs.get(runId);
            if (!rec) return null;
            const q = String(search || '').trim().toLowerCase();
            let updatedCount = 0;
            for (const p of rec.profiles.values()) {
                const eff = p.effective_status || p.status;
                if (sourceStatus !== 'all' && eff !== sourceStatus) continue;
                if (minScore != null && p.score < minScore) continue;
                if (q && !(p.handle.toLowerCase().includes(q) || p.display_name.toLowerCase().includes(q) || p.bio.toLowerCase().includes(q))) continue;
                p.review_override = decision;
                p.effective_status = decision;
                updatedCount += 1;
            }
            recomputeCounts(rec);
            addLog(rec, 'INFO', 'review', `Bulk action: set ${updatedCount} profile(s) to '${decision}'.`);
            return { updated_count: updatedCount, run: rec.run };
        },
        rescoreRun(runId, config, clearOverrides = false) {
            const rec = state.runs.get(runId);
            if (!rec) return null;
            rec.run.config = { ...config };
            let count = 0;
            for (const [k, p] of rec.profiles.entries()) {
                const res = scoreProfile(p, config);
                res.id = p.id;
                res.discovered_from = p.discovered_from;
                res.review_override = clearOverrides ? null : p.review_override;
                res.effective_status = res.review_override || res.status;
                rec.profiles.set(k, res);
                count += 1;
            }
            recomputeCounts(rec);
            addLog(rec, 'INFO', 'scoring', `Re-scored ${count} cached profile(s): ${rec.run.approved_count} approved, ${rec.run.review_count} review, ${rec.run.rejected_count} rejected.`);
            return { rescored_count: count, run: rec.run };
        },
        getGraph(runId) {
            const rec = state.runs.get(runId);
            if (!rec) return { nodes: [], edges: [] };
            const deg = computeInDegrees(rec.edges);
            return {
                nodes: [...rec.profiles.values()].map(p => ({ id: p.normalized_handle, handle: p.handle, display_name: p.display_name || p.handle, status: p.effective_status, score: p.score, followers: p.followers, depth: p.depth, in_degree: deg.get(p.normalized_handle) || 0, platform: p.platform, profile_url: p.profile_url })),
                edges: rec.edges
            };
        },
        getLogs(runId) { return state.runs.get(runId)?.logs || []; },
        listCredentials(plat = '') { return plat ? state.credentials.filter(c => c.platform === plat) : state.credentials; },
        addCredential(platform, label, token, extraId) {
            const tail = token.length >= 4 ? token.slice(-4) : '****';
            const slot = { id: Math.random().toString(16).slice(2, 10), platform, label, token_masked: `••••${tail}`, extra_id: extraId || '', usage_count: 0, cooldown_until: 0, last_error: '' };
            state.credentials.push(slot);
            return slot;
        },
        deleteCredential(id) { state.credentials = state.credentials.filter(c => c.id !== id); },
        deduplicate: clientDeduplicate,
        toCsv: profilesToCsv,
        parseHandleList,
        compareAudit(followersContent, followingContent, ignoreList, snapId, platform) {
            const fRows = parseHandleList(followersContent, platform);
            const gRows = parseHandleList(followingContent, platform);
            const snap = snapId ? readSnapshots().find(s => s.id === snapId) : null;
            return compareRelationships(fRows, gRows, ignoreList, snap ? snap.followers : null, platform);
        },
        async runLiveAudit(platform, mode, handle, ignoreList, snapId) {
            const norm = normalizeHandle(handle);
            let followers = [], following = [];
            if (mode === 'live' && platform === 'bluesky') {
                [followers, following] = await Promise.all([fetchBlueskyFollowers(handle, 80), fetchBlueskyFollowing(handle, 80)]);
            } else if (mode === 'live' && platform === 'github') {
                [followers, following] = await Promise.all([fetchGitHubList(norm, 'followers', 80), fetchGitHubList(norm, 'following', 80)]);
            } else {
                const graph = buildGraphForPlatform(platform);
                const node = graph[norm];
                if (!node) throw new Error(`Demo handle '@${norm}' not found on ${platform}. Try one of the preset seeds (e.g. karpathy_lab).`);
                following = node.following || [];
                const folSet = new Set();
                const followingSet = new Set(following.map(h => normalizeHandle(h)));
                for (const cand of Object.values(graph)) {
                    const cn = normalizeHandle(cand.handle);
                    if (cn !== norm && (cand.following || []).some(x => normalizeHandle(x) === norm)) {
                        followers.push(cand.handle);
                        folSet.add(cn);
                    }
                }
                let extra = 0;
                for (const cand of Object.values(graph)) {
                    const cn = normalizeHandle(cand.handle);
                    if (cn !== norm && !folSet.has(cn) && !followingSet.has(cn)) {
                        followers.push(cand.handle);
                        folSet.add(cn);
                        if (++extra >= 3) break;
                    }
                }
            }
            const fRows = followers.map(h => ({ platform, handle: h, normalized_handle: normalizeHandle(h), profile_url: profileUrl(normalizeHandle(h), platform) }));
            const gRows = following.map(h => ({ platform, handle: h, normalized_handle: normalizeHandle(h), profile_url: profileUrl(normalizeHandle(h), platform) }));
            const snap = snapId ? readSnapshots().find(s => s.id === snapId) : null;
            return compareRelationships(fRows, gRows, ignoreList, snap ? snap.followers : null, platform);
        },
        listSnapshots() { return readSnapshots(); },
        saveSnapshot(platform, label, followers, following) {
            const list = readSnapshots();
            const snap = { id: Math.random().toString(16).slice(2, 10), platform, account_label: label, followers_count: followers.length, following_count: following.length, followers, following, created_at: Date.now() / 1000 };
            list.unshift(snap);
            writeSnapshots(list.slice(0, 15));
            return snap;
        },
        deleteSnapshot(id) { writeSnapshots(readSnapshots().filter(s => s.id !== id)); },
        auditToCsv
    };
})();
