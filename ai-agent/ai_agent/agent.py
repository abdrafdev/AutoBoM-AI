from __future__ import annotations

import json
import math
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from .config import DEFAULT_CONFIG
from .mcp_client import extract_entities_via_mcp

# Optional LLM
try:
    from openai import OpenAI  # type: ignore
except Exception:  # pragma: no cover
    OpenAI = None  # type: ignore

# Local parser import (prototype path)
try:
    from mcp_server.dwg_parser import read_drawing_summary, extract_entities
except Exception:  # pragma: no cover
    read_drawing_summary = None  # type: ignore
    extract_entities = None  # type: ignore


class BoMItem(BaseModel):
    category: str
    name: str
    count: float
    unit: str = "qty"
    source: Dict[str, Any] = Field(default_factory=dict)


class PipeLayer(BaseModel):
    layer: str
    length_m: float


class DripZone(BaseModel):
    layer: str
    area_m2: Optional[float] = None
    perimeter_m: Optional[float] = None


class BoM(BaseModel):
    metadata: Dict[str, Any]
    items: List[BoMItem]
    pipes: List[PipeLayer]
    drip_zones: List[DripZone]


def _heuristic_map(raw: Dict[str, Any]) -> BoM:
    """Map raw extracted entities to a simple irrigation BoM using heuristics."""
    items: List[BoMItem] = []

    # Blocks -> discrete items
    for blk in raw.get("blocks", {}).get("by_name", []):
        name_l = blk["name"].lower()
        cat = "unknown_block"
        label = blk["name"]
        if any(k in name_l for k in ["sprinkler", "spr", "head"]):
            cat = "sprinkler_head"
            label = "Sprinkler Head"
        elif "valve" in name_l:
            cat = "valve"
            label = "Valve"
        elif any(k in name_l for k in ["tee", "t-", "connector", "coupler", "elbow", "bend"]):
            cat = "fitting"
            label = "Fitting"
        items.append(
            BoMItem(
                category=cat,
                name=label,
                count=float(blk["count"]),
                unit="qty",
                source={"block_name": blk["name"], "layers": blk.get("layers", [])},
            )
        )

    # Polylines by layer -> pipes by diameter
    pipes: List[PipeLayer] = []
    for ent in raw.get("polylines", {}).get("by_layer", []):
        layer = ent["layer"]
        length = float(ent["total_length"])  # assume drawing units are meters
        pipes.append(PipeLayer(layer=layer, length_m=length))

        # Optionally also add as items by DN if present
        m = re.search(r"DN(\d+)", layer, re.IGNORECASE)
        if m:
            dn = m.group(1)
            items.append(
                BoMItem(
                    category="pipe",
                    name=f"Pipe DN{dn}",
                    count=length,
                    unit="m",
                    source={"layer": layer},
                )
            )

    # Hatches -> drip zones
    drips: List[DripZone] = []
    for ent in raw.get("hatches", {}).get("by_layer", []):
        drips.append(
            DripZone(
                layer=ent["layer"],
                area_m2=(ent.get("total_area") or None),
                perimeter_m=(ent.get("total_perimeter") or None),
            )
        )

    bom = BoM(
        metadata={
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source": "heuristic",
        },
        items=items,
        pipes=pipes,
        drip_zones=drips,
    )
    return bom


def _llm_map(raw: Dict[str, Any]) -> Optional[BoM]:
    """Optionally use an LLM to map raw entities to a BoM. Returns None on failure."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or OpenAI is None:
        return None

    client = OpenAI()
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    prompt = (
        "You are generating a Bill of Materials for garden irrigation from CAD extraction. "
        "Map block names to categories (sprinkler_head, valve, fitting), and layers with DN to pipes. "
        "Respect units: counts are qty, lengths are meters. Return strictly JSON with keys items, pipes, drip_zones."
    )

    try:
        resp = client.chat.completions.create(
            model=model,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(raw)},
            ],
            temperature=0.0,
        )
        text = resp.choices[0].message.content  # type: ignore[attr-defined]
        data = json.loads(text)
        # Merge minimal metadata
        bom = BoM(
            metadata={
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "source": f"openai:{model}",
            },
            items=[BoMItem(**it) for it in data.get("items", [])],
            pipes=[PipeLayer(**p) for p in data.get("pipes", [])],
            drip_zones=[DripZone(**d) for d in data.get("drip_zones", [])],
        )
        return bom
    except Exception:
        return None


def _match_any(name: str, tokens: List[str]) -> bool:
    """Case-insensitive substring match for any token in name."""
    nl = name.lower()
    return any(tok.lower() in nl for tok in tokens)


def _distance(p1: Dict[str, float], p2: Dict[str, float]) -> float:
    """Euclidean distance between two XY dicts (expects keys x,y)."""
    return math.hypot(p1["x"] - p2["x"], p1["y"] - p2["y"])  # type: ignore[arg-type]


def build_bom_from_file(file_path: str, prefer_llm: bool = True, use_mcp: bool = False) -> BoM:
    """Extract entities then produce a BoM via LLM (optional) or heuristics.

    Args:
        file_path: Path to DXF file (DWG converted to DXF).
        prefer_llm: If True and OPENAI_API_KEY available, attempt LLM mapping first.
        use_mcp: If True, call the MCP server over stdio; else import parser in-process.
    """
    # Choose backend for extraction
    if use_mcp:
        raw = extract_entities_via_mcp(file_path)
    else:
        if extract_entities is None:
            raise RuntimeError("Parser not available; ensure mcp-server package is installed in the same venv or use --mcp.")
        raw = extract_entities(file_path)

    if prefer_llm:
        llm_bom = _llm_map(raw)
        if llm_bom is not None:
            return llm_bom
    return _heuristic_map(raw)


def to_canonical_schema(
    file_path: str,
    raw: Dict[str, Any],
    bom: BoM,
    *,
    config: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Convert raw extraction + BoM into the canonical spec JSON.

    This aggregates counts/lengths and applies configuration for naming patterns
    and parameters (DN regex, drip spacing, cable layers, proximity radius).
    """
    cfg = config or DEFAULT_CONFIG
    patterns = cfg["patterns"]

    # Sprinklers: prefer heuristic category; fallback to raw names
    sprinkler_nozzles = sum(i.count for i in bom.items if i.category == "sprinkler_head")
    if sprinkler_nozzles == 0:
        for blk in raw.get("blocks", {}).get("by_name", []):
            if _match_any(blk["name"], patterns["sprinkler_blocks"]):
                sprinkler_nozzles += float(blk.get("count", 0))

    # Pipe lengths by layer
    overall_len = 0.0
    by_diameter: Dict[str, float] = {}
    dn_re = re.compile(cfg.get("diameter_regex", r"DN(\d+)"), re.IGNORECASE)
    pipe_prefix = str(cfg.get("pipe_layer_prefix", "PIPE")).lower()
    for rec in raw.get("polylines", {}).get("by_layer", []):
        layer = str(rec["layer"])  # ensure str
        if pipe_prefix and pipe_prefix not in layer.lower():
            continue
        length = float(rec.get("total_length", 0.0))
        overall_len += length
        m = dn_re.search(layer)
        if m:
            key = f"dn{m.group(1)}".lower()
            by_diameter[key] = by_diameter.get(key, 0.0) + length

    # Cable length: sum specified layers
    cable_len = 0.0
    cable_tokens = [t.lower() for t in cfg.get("cable_layers", [])]
    for rec in raw.get("polylines", {}).get("by_layer", []):
        layer = rec["layer"].lower()
        if any(tok in layer for tok in cable_tokens):
            cable_len += float(rec.get("total_length", 0.0))

    # Elbows / Tees / End caps
    elbows = tees = end_caps = 0.0
    for blk in raw.get("blocks", {}).get("by_name", []):
        name = blk["name"]
        cnt = float(blk.get("count", 0))
        if _match_any(name, patterns["elbow_blocks"]):
            elbows += cnt
        if _match_any(name, patterns["tee_blocks"]):
            tees += cnt
        if _match_any(name, patterns["end_cap_blocks"]):
            end_caps += cnt

    # Valve boxes and valves per box (proximity)
    boxes = []
    valves = []
    for blk in raw.get("blocks", {}).get("by_name", []):
        name = blk["name"]
        if _match_any(name, patterns["valve_box_blocks"]):
            for loc in blk.get("locations", []):
                boxes.append(loc)
        # Exclude valve boxes from valve matches to avoid double counting
        if (not _match_any(name, patterns["valve_box_blocks"])) and _match_any(name, patterns["valve_blocks"]):
            for loc in blk.get("locations", []):
                valves.append(loc)
    radius = float(cfg.get("valve_box_match_radius_m", 1.5))
    valve_boxes = []
    for i, box in enumerate(boxes, start=1):
        count = 0
        for v in valves:
            if _distance(box, v) <= radius:
                count += 1
        valve_boxes.append({"id": f"VB{i}", "valves_count": count})

    # Drip hose length ≈ sum(area)/spacing; fallback to perimeter sum
    spacing = float(cfg.get("drip_line_spacing_m", 0.30))
    total_area = 0.0
    total_perim = 0.0
    for h in raw.get("hatches", {}).get("details", []):
        a = h.get("area")
        p = h.get("perimeter")
        if isinstance(a, (int, float)):
            total_area += float(a)
        if isinstance(p, (int, float)):
            total_perim += float(p)
    drip_len = (total_area / spacing) if total_area > 0 else total_perim

    return {
        "project_name": Path(file_path).stem,
        "sprinkler_nozzles_count": float(sprinkler_nozzles),
        "pipe_lengths_m": {
            "overall": overall_len,
            "by_diameter": by_diameter,
        },
        "elbows_count": elbows,
        "tees_count": tees,
        "end_caps_count": end_caps,
        "cable_length_m": cable_len,
        "valve_boxes": valve_boxes,
        "drip_hose_length_m": drip_len,
    }
