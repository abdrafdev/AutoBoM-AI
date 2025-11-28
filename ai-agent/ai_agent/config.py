from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

DEFAULT_CONFIG: Dict[str, Any] = {
    "patterns": {
        # block name contains any of these tokens (case-insensitive)
        "sprinkler_blocks": ["SPRINKLER", "SPR", "HEAD"],
        "elbow_blocks": ["ELBOW"],
        "tee_blocks": ["TEE", "T-"],
        "end_cap_blocks": ["CAP", "ENDCAP"],
        "valve_blocks": ["VALVE"],
        "valve_box_blocks": ["VALVE_BOX", "VALVE BOX", "VALVE_CHAMBER", "VALVE CHAMBER", "CHAMBER"],
    },
    # Layers used for pipes typically include diameter info like DN25
    "pipe_layer_prefix": "PIPE",
    "diameter_regex": r"DN(\d+)",
    # Cable layers: sum polylines
    "cable_layers": ["CABLE", "WIRE", "LV"],
    # Drip estimation: length ≈ area / spacing
    "drip_line_spacing_m": 0.30,
    # Distance to associate valves with nearest valve box
    "valve_box_match_radius_m": 1.5,
}


def load_config(path: str | None) -> Dict[str, Any]:
    if not path:
        return DEFAULT_CONFIG
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(path)
    text = p.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except Exception as e:  # pragma: no cover
        raise ValueError(f"Invalid JSON in config file {path}: {e}")
    # Shallow-merge user config over defaults
    merged = DEFAULT_CONFIG.copy()
    for k, v in data.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = {**merged[k], **v}
        else:
            merged[k] = v
    return merged