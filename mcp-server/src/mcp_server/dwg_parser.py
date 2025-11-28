from __future__ import annotations

import math
import os
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

import ezdxf
from ezdxf.entities import Hatch, LWPolyline


def _load_doc(path: str):
    """Load DXF using ezdxf with recovery fallback."""
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    try:
        return ezdxf.readfile(path)
    except ezdxf.DXFStructureError:
        doc, auditor = ezdxf.recover.readfile(path)
        if auditor.has_errors:
            # Still usable for many cases
            pass
        return doc


def _bbox_update(bbox: Dict[str, float], x: float, y: float):
    if bbox.get("xmin") is None:
        bbox.update({"xmin": x, "ymin": y, "xmax": x, "ymax": y})
    else:
        bbox["xmin"] = min(bbox["xmin"], x)
        bbox["ymin"] = min(bbox["ymin"], y)
        bbox["xmax"] = max(bbox["xmax"], x)
        bbox["ymax"] = max(bbox["ymax"], y)


def _lwpolyline_length(pl: LWPolyline) -> float:
    """Compute LWPOLYLINE length including bulge arcs.

    Returns length in drawing units.
    """
    pts = list(pl.get_points("xyb"))  # [(x, y, bulge), ...]
    if len(pts) < 2:
        return 0.0
    length = 0.0
    for i in range(len(pts) - 1):
        x1, y1, b = pts[i]
        x2, y2, _ = pts[i + 1]
        length += _segment_length_with_bulge((x1, y1), (x2, y2), b)
    if pl.closed:
        x1, y1, b = pts[-1]
        x2, y2, _ = pts[0]
        length += _segment_length_with_bulge((x1, y1), (x2, y2), b)
    return length


def _segment_length_with_bulge(p1: Tuple[float, float], p2: Tuple[float, float], bulge: float) -> float:
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    chord = math.hypot(dx, dy)
    if abs(bulge) < 1e-12:
        return chord
    theta = 4.0 * math.atan(abs(bulge))  # central angle
    if theta == 0:
        return chord
    radius = chord / (2.0 * math.sin(theta / 2.0))
    return radius * theta


def _approx_polygon_area_perimeter(points: List[Tuple[float, float]]) -> Tuple[float, float]:
    """Shoelace for area and linear sum for perimeter. Points must be closed (first!=last OK)."""
    if len(points) < 3:
        return 0.0, 0.0
    area = 0.0
    perim = 0.0
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        area += x1 * y2 - x2 * y1
        perim += math.hypot(x2 - x1, y2 - y1)
    return abs(area) * 0.5, perim


def _hatch_main_poly_points(hatch: Hatch) -> Optional[List[Tuple[float, float]]]:
    """Attempt to extract a simple polyline boundary from the first hatch path.

    Note: This is a best-effort approximation and supports only polyline-like paths.
    """
    try:
        # ezdxf hatch path APIs vary across versions; support common cases.
        if not hatch.paths:
            return None
        path = hatch.paths[0]
        # Path as polyline (bulged) if available
        if hasattr(path, "polyline_path") and path.polyline_path is not None:
            verts = [(v.x, v.y) for v in path.polyline_path.vertices]
            return verts
        # Edge-based path fallback: handle simple line edges
        if hasattr(path, "edges") and path.edges:
            verts: List[Tuple[float, float]] = []
            for e in path.edges:  # type: ignore[attr-defined]
                et = e.__class__.__name__.lower()
                if et == "lineedge":
                    p1 = (e.start.x, e.start.y)
                    p2 = (e.end.x, e.end.y)
                    if not verts:
                        verts.append(p1)
                    verts.append(p2)
                else:
                    # Skip arcs/ellipses/splines in prototype
                    return None
            if len(verts) >= 3:
                return verts
        return None
    except Exception:
        return None


def read_drawing_summary(file_path: str) -> Dict[str, Any]:
    """Return basic summary: layers, entity counts, and approximate 2D extents.

    Extents are computed from LWPOLYLINE vertices and INSERT insertion points.
    """
    doc = _load_doc(file_path)
    msp = doc.modelspace()

    layers = sorted([layer.dxf.name for layer in doc.layers])

    counts = defaultdict(int)
    for e in msp:
        counts[e.dxftype()] += 1

    bbox: Dict[str, Optional[float]] = {"xmin": None, "ymin": None, "xmax": None, "ymax": None}
    # INSERT points
    for ins in msp.query("INSERT"):
        p = ins.dxf.insert  # Vec3
        _bbox_update(bbox, float(p.x), float(p.y))
    # LWPOLYLINE vertices
    for pl in msp.query("LWPOLYLINE"):
        for x, y, _b in pl.get_points("xyb"):
            _bbox_update(bbox, float(x), float(y))

    # Coerce None to 0 only if all are None
    if bbox["xmin"] is None:
        bbox = {}
    return {
        "layers": layers,
        "entity_counts": dict(counts),
        "extents": bbox,
    }


def extract_entities(
    file_path: str,
    entity_types: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Extract blocks (INSERT), polylines (LWPOLYLINE), and hatches (HATCH).

    Returns a structured dict suitable for downstream AI interpretation.
    """
    doc = _load_doc(file_path)
    msp = doc.modelspace()
    entity_types = entity_types or ["INSERT", "LWPOLYLINE", "HATCH"]

    out: Dict[str, Any] = {}

    if "INSERT" in entity_types:
        by_name: Dict[str, Dict[str, Any]] = {}
        for ins in msp.query("INSERT"):
            name = ins.dxf.name
            loc = ins.dxf.insert
            entry = by_name.setdefault(
                name,
                {"name": name, "count": 0, "locations": [], "layers": set()},
            )
            entry["count"] += 1
            entry["locations"].append({"x": float(loc.x), "y": float(loc.y)})
            entry["layers"].add(ins.dxf.layer)
        # Convert layer sets to sorted lists
        for v in by_name.values():
            v["layers"] = sorted(v["layers"])  # type: ignore[assignment]
        out["blocks"] = {
            "by_name": sorted(by_name.values(), key=lambda d: d["name"]),
            "total": sum(v["count"] for v in by_name.values()),
        }

    if "LWPOLYLINE" in entity_types:
        by_layer_len: Dict[str, float] = defaultdict(float)
        details: List[Dict[str, Any]] = []
        for pl in msp.query("LWPOLYLINE"):
            length = _lwpolyline_length(pl)
            layer = pl.dxf.layer
            by_layer_len[layer] += length
            details.append({
                "layer": layer,
                "closed": bool(pl.closed),
                "length": float(length),
            })
        out["polylines"] = {
            "by_layer": [
                {"layer": k, "total_length": float(v)} for k, v in sorted(by_layer_len.items())
            ],
            "details": details,
        }

    if "HATCH" in entity_types:
        by_layer_area: Dict[str, float] = defaultdict(float)
        by_layer_perim: Dict[str, float] = defaultdict(float)
        layers_seen: set[str] = set()
        details_h: List[Dict[str, Any]] = []
        for h in msp.query("HATCH"):
            layer = h.dxf.layer
            layers_seen.add(layer)
            pts = _hatch_main_poly_points(h)
            area, perim = (0.0, 0.0)
            if pts:
                area, perim = _approx_polygon_area_perimeter(pts)
                by_layer_area[layer] += area
                by_layer_perim[layer] += perim
            details_h.append({
                "layer": layer,
                "area": float(area) if area else None,
                "perimeter": float(perim) if perim else None,
            })
        union_layers = set(by_layer_area.keys()) | set(by_layer_perim.keys()) | layers_seen
        out["hatches"] = {
            "by_layer": [
                {
                    "layer": k,
                    "total_area": float(by_layer_area.get(k, 0.0)) or None,
                    "total_perimeter": float(by_layer_perim.get(k, 0.0)) or None,
                }
                for k in sorted(union_layers)
            ],
            "details": details_h,
            "note": "Hatch geometry is approximated and supports only simple polyline boundaries.",
        }

    return out
