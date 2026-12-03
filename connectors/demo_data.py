"""Deterministic synthetic multi-platform datasets for offline demo & test runs."""

from __future__ import annotations

from typing import Dict, List


_BLUEPRINT_NODES = [
    # Strong AI & ML cluster
    ("karpathy_lab", "Neural Systems Lab", "Open source deep learning, pytorch kernels, and llm training notes.", 185000, "https://github.com/karpathy_lab", ["hf_hub_sim", "ml_systems_ro", "arxiv_digest", "alexia_ml", "vision_craft"]),
    ("hf_hub_sim", "Open Weights Hub", "Machine learning models, transformers benchmarks, and datasets.", 420000, "https://huggingface.co/openhub", ["karpathy_lab", "pytorch_notes", "rag_builder", "alex_builds"]),
    ("ml_systems_ro", "Applied ML Bucharest", "Researcher building computer vision pipelines and nlp evaluators in python.", 14200, "https://github.com/ml-systems-ro", ["karpathy_lab", "smart_factory_ai", "andrea_iot", "jordan_tech"]),
    ("arxiv_digest", "ML Paper Tracker", "Daily curated machine learning & llm research summaries.", 67400, "https://arxiv.org/list/cs.LG", ["rag_builder", "pytorch_notes", "vision_craft"]),
    ("pytorch_notes", "PyTorch Compilers", "Deep learning kernel optimization, autograd & open source tooling.", 54100, "https://github.com/pytorch-notes", ["karpathy_lab", "rag_builder", "ml_systems_ro"]),
    ("rag_builder", "Retrieval Engineer", "Building production llm retrieval agents and python data science workflows.", 9800, "https://huggingface.co/rag", ["arxiv_digest", "ml_systems_ro", "clean_code_notes"]),
    ("vision_craft", "Vision AI Lab", "Computer vision benchmarks, segmentation models, and pytorch demos.", 23900, "https://github.com/vision-craft", ["smart_factory_ai", "ros2_control", "alexia_ml"]),
    ("smart_factory_ai", "Industrial ML Systems", "Quality control classifiers, sensor anomaly detection, and tabular ml.", 6200, "https://kaggle.com/smartfactory", ["ml_systems_ro", "esp32_makers", "sam_robotics"]),

    # Borderline / Ambiguous names (trigger Needs Review queue accurately)
    ("alex_builds", "Alex Builds", "Sharing software experiments and robotics weekend notes.", 12400, "https://alexbuilds.example.com", ["karpathy_lab", "esp32_makers"]),
    ("alexia_ml", "Alexia Research Notes", "Studying statistics, coding, and ai visual essays.", 4100, "", ["arxiv_digest", "dev_educators"]),
    ("jordan_tech", "Jordan Tech Desk", "Weekly gadget commentary, open source reviews, and hardware.", 18600, "https://youtube.com/@jordantech", ["pcb_workbench", "clean_code_notes"]),
    ("andrea_iot", "Andrea Workshops", "Tinkering with sensors, smart home relays, and home automation.", 3200, "", ["esp32_makers", "iot_firmware"]),
    ("sam_robotics", "Sam Prototyping", "CAD sketches, 3D printing brackets, and microcontroller builds.", 5100, "https://github.com/sam-proto", ["ftc_chassis_lab", "mechatronics_ro"]),
    ("chris_circuits", "Chris Bench", "Soldering LED controllers, testing drivers with a multimeter.", 2700, "", ["pcb_workbench", "solder_bench"]),
    ("christina_pcb", "Christina Hardware", "Learning KiCad routing and electronics breadboard labs.", 1950, "", ["pcb_workbench"]),
    ("studio_ai_daily", "Studio Visuals", "Creative workflow tooling and digital product explorations.", 31000, "", ["dev_educators", "algo_visuals"]),

    # Embedded & IoT cluster
    ("esp32_makers", "ESP32 Makers Collective", "Embedded C++, arduino shields, mqtt telemetry, and iot edge firmware.", 44800, "https://hackaday.io/esp32makers", ["pcb_workbench", "iot_firmware", "solder_bench", "chris_circuits", "andrea_iot"]),
    ("pcb_workbench", "KiCad & PCB Lab", "Multi-layer pcb layout, hardware debugging, kicad open source templates.", 28900, "https://oshpark.com/pcbworkbench", ["esp32_makers", "stm32_drivers", "wokwi_sims"]),
    ("iot_firmware", "Edge Firmware Guild", "Embedded rust & C++ for esp32, stm32, and smart home mqtt nodes.", 16400, "https://github.com/iot-firmware", ["esp32_makers", "stm32_drivers", "systems_cli"]),
    ("stm32_drivers", "Bare-Metal MCU", "Writing DMA, SPI, I2C, and CAN drivers on stm32 and esp32 hardware.", 21300, "https://github.com/stm32-drivers", ["pcb_workbench", "ros2_control"]),
    ("wokwi_sims", "Circuit Sim Lab", "Browser electronics simulation for esp32, arduino, sensors, and servos.", 39200, "https://wokwi.com", ["esp32_makers", "ftc_chassis_lab"]),
    ("solder_bench", "SMD Rework & Repair", "Hands-on soldering, power bus wiring, LED driver repair, diagnostics.", 11700, "https://youtube.com/@solderbench", ["pcb_workbench", "chris_circuits"]),

    # Indie Dev & Full-Stack cluster
    ("systems_cli", "Systems & CLI Craft", "Linux daemons, bash tooling, rust, and python developer utilities.", 52000, "https://github.com/systems-cli", ["backend_craft", "web_perf_lab", "iot_firmware"]),
    ("backend_craft", "Backend Architecture", "Java spring boot, postgresql tuning, docker compose, and clean sql.", 38400, "https://github.com/backend-craft", ["systems_cli", "web_perf_lab", "postgres_internals"]),
    ("web_perf_lab", "Web Performance & UI", "Vanilla javascript, css animations, browser devtools, and open source apps.", 24600, "https://dev.to/webperflab", ["clean_code_notes", "dev_educators"]),
    ("clean_code_notes", "Software Design Notes", "Fullstack engineering patterns, testing pipelines, docker, and git.", 29500, "https://substack.com/@cleancodenotes", ["backend_craft", "systems_cli"]),
    ("postgres_internals", "SQL & Storage Engine", "PostgreSQL indexing, WAL durability, sqlite concurrency, backend systems.", 41800, "https://github.com/postgres-internals", ["backend_craft", "systems_cli"]),

    # Robotics & Mechatronics cluster
    ("ros2_control", "ROS2 Navigation Stack", "Autonomous robotics, lidar slam, kinematics, and ros2 control loops.", 33700, "https://github.com/ros2-control", ["ftc_chassis_lab", "mechatronics_ro", "sam_robotics"]),
    ("ftc_chassis_lab", "Robotics Competition Lab", "FTC drivetrain cad, linear slides, servo mechanisms, and control theory.", 15900, "https://grabcad.com/ftclab", ["mechatronics_ro", "ros2_control", "wokwi_sims"]),
    ("mechatronics_ro", "UPB Mechatronics Club", "Mechatronics, esp32 actuator control, ultrasonic safety, and robotics.", 8900, "https://github.com/mechatronics-ro", ["ftc_chassis_lab", "esp32_makers", "ml_systems_ro"]),

    # Technical Educators
    ("dev_educators", "Engineering Workshops", "Technical creator covering hackathon architecture, tutorials, coding.", 76000, "https://youtube.com/@deveducators", ["algo_visuals", "systems_digest", "studio_ai_daily"]),
    ("algo_visuals", "Algorithms Visualized", "Interactive animations for graph traversal, sorting, and neural networks.", 112000, "https://github.com/algovisuals", ["dev_educators", "karpathy_lab"]),
    ("systems_digest", "Weekly Systems Newsletter", "Deep dive essays on databases, distributed queues, and linux.", 49200, "https://substack.com/@systemsdigest", ["backend_craft", "postgres_internals"]),

    # Blacklisted / Noise accounts (verify filtering & Hard Reject)
    ("crypto_airdrop_promo", "Free Token Drops", "Join our crypto scam giveaway and airdrop claim today! follow4follow.", 84000, "", ["parody_alerts_spam"]),
    ("parody_alerts_spam", "Bot Parody Deals", "Dropshipping deals & spam giveaway bot links every hour!", 1500, "", []),
    ("tiny_inactive_test", "Empty Test Account", "Just browsing online.", 4, "", []),
]


def _platform_handle(base_handle: str, platform: str) -> str:
    if platform == "instagram":
        return base_handle.replace("_", ".")
    if platform == "youtube":
        parts = [p.capitalize() for p in base_handle.split("_")]
        return "".join(parts)
    if platform == "bluesky":
        return f"{base_handle.replace('_', '-')}.bsky.social"
    if platform == "github":
        return base_handle.replace("_", "-")
    return base_handle


def _profile_url(handle: str, platform: str) -> str:
    if platform == "x":
        return f"https://x.com/{handle}"
    if platform == "youtube":
        return f"https://www.youtube.com/@{handle}"
    if platform == "instagram":
        return f"https://www.instagram.com/{handle}/"
    if platform == "bluesky":
        return f"https://bsky.app/profile/{handle}"
    if platform == "github":
        return f"https://github.com/{handle}"
    return f"https://x.com/{handle}"


def build_platform_demo_graph(platform: str) -> Dict[str, Dict]:
    """Generate a rich platform-specific graph from the shared multi-niche topology."""
    plat = platform.lower().strip()
    graph: Dict[str, Dict] = {}

    # Also register preset aliases cleanly so all preset seed names resolve reliably
    alias_map = {
        "AndrejKarpathy": "karpathy_lab",
        "3blue1brown": "algo_visuals",
        "TwoMinutePapers": "arxiv_digest",
        "AndreasSpiess": "esp32_makers",
        "GreatScottLab": "pcb_workbench",
        "BenEater": "solder_bench",
        "Fireship": "web_perf_lab",
        "Computerphile": "systems_cli",
        "ByteByteGo": "backend_craft",
        "BostonDynamics": "ros2_control",
        "StuffMadeHere": "mechatronics_ro",
        "JamesBruton": "ftc_chassis_lab",
        "Veritasium": "dev_educators",
        "DeepLearningLab": "karpathy_lab",
        "AppliedMLStudio": "ml_systems_ro",
        "NeuralSystems": "vision_craft",
        "EmbeddedLabNotes": "esp32_makers",
        "SensorHardwareTV": "pcb_workbench",
        "SolderBench": "solder_bench",
        "SystemsCraft": "systems_cli",
        "CodeArchNotes": "clean_code_notes",
        "BackendForge": "backend_craft",
        "MechatronicsLab": "mechatronics_ro",
        "AutonomousRover": "ros2_control",
        "CADRobotics": "ftc_chassis_lab",
        "AppliedSystems": "dev_educators",
        "ByteDiagrams": "algo_visuals",
        "HardwareExplained": "pcb_workbench",
        "ai.research.daily": "karpathy_lab",
        "ml_engineering_hub": "ml_systems_ro",
        "vision_models": "vision_craft",
        "esp32.workbench": "esp32_makers",
        "pcb_prototyping": "pcb_workbench",
        "iot_sensors": "iot_firmware",
        "clean.code.notes": "clean_code_notes",
        "devops_workbench": "systems_cli",
        "indie_builder": "backend_craft",
        "ftc.build.log": "ftc_chassis_lab",
        "robotics_cad": "ros2_control",
        "servo_kinematics": "mechatronics_ro",
        "tech.diagrams": "algo_visuals",
        "cs_visual_notes": "dev_educators",
        "devtools_hub": "systems_digest",
        # GitHub preset seeds
        "torvalds": "systems_cli",
        "karpathy": "karpathy_lab",
        "rasbt": "hf_hub_sim",
        "espressif": "esp32_makers",
        "adafruit": "pcb_workbench",
        "micropython": "iot_firmware",
        "tiangolo": "backend_craft",
        "pallets": "clean_code_notes",
        "mitsuhiko": "systems_cli",
        "ros2": "ros2_control",
        "gazebosim": "ftc_chassis_lab",
        "FIRST-Tech-Challenge": "mechatronics_ro",
        "3b1b": "algo_visuals",
        "TheAlgorithms": "dev_educators",
        "codecrafters-io": "systems_digest",
        # Bluesky preset seeds
        "bsky.app": "karpathy_lab",
        "huggingface.co": "hf_hub_sim",
        "natolambert.bsky.social": "karpathy_lab",
        "yann-lecun.bsky.social": "hf_hub_sim",
        "jay.bsky.team": "ml_systems_ro",
        "adafruit.com": "esp32_makers",
        "hackaday.io": "pcb_workbench",
        "hackadayofficial.bsky.social": "pcb_workbench",
        "jennylist.bsky.social": "iot_firmware",
        "pfrazee.com": "systems_cli",
        "simonwillison.net": "dev_educators",
        "openrobotics.org": "ros2_control",
    }

    for base_h, name, bio, followers, ext_url, neighbors in _BLUEPRINT_NODES:
        h = _platform_handle(base_h, plat)
        mapped_neighbors = [_platform_handle(n, plat) for n in neighbors]
        graph[h.lower()] = {
            "platform": plat,
            "handle": h,
            "display_name": name,
            "bio": bio,
            "followers": followers,
            "following_count": len(mapped_neighbors),
            "external_url": ext_url,
            "profile_url": _profile_url(h, plat),
            "following": mapped_neighbors,
        }

    # Add lookup aliases pointing into mapped handles
    for alias, base_target in alias_map.items():
        mapped_target = _platform_handle(base_target, plat).lower()
        if mapped_target in graph and alias.lower() not in graph:
            clone = dict(graph[mapped_target])
            clone["handle"] = alias
            clone["profile_url"] = _profile_url(alias, plat)
            graph[alias.lower()] = clone

    return graph
