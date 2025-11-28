from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from dotenv import load_dotenv

from .agent import build_bom_from_file, to_canonical_schema
from .config import load_config
from .mcp_client import extract_entities_via_mcp


def _write_canonical_csvs(payload: dict, base_prefix: Path) -> None:
    """Write CSVs beside the JSON canonical payload using a base prefix.

    Creates three files:
      - <base>_summary.csv (one row, flattened metrics including dynamic DN columns)
      - <base>_pipe_by_diameter.csv (diameter,length_m rows)
      - <base>_valve_boxes.csv (id,valves_count rows)
    """
    base = base_prefix
    base.parent.mkdir(parents=True, exist_ok=True)

    # 1) Summary CSV (single row) with dynamic diameter columns
    summary_path = base.with_name(base.name + "_summary.csv")
    pipe = payload.get("pipe_lengths_m", {})
    by_diam = pipe.get("by_diameter", {}) or {}

    headers = [
        "project_name",
        "sprinkler_nozzles_count",
        "pipe_overall_m",
        "elbows_count",
        "tees_count",
        "end_caps_count",
        "cable_length_m",
        "drip_hose_length_m",
    ]
    diam_headers = [f"pipe_{k}_m" for k in sorted(by_diam.keys())]
    headers_all = headers + diam_headers

    row = {
        "project_name": payload.get("project_name"),
        "sprinkler_nozzles_count": payload.get("sprinkler_nozzles_count", 0),
        "pipe_overall_m": pipe.get("overall", 0.0),
        "elbows_count": payload.get("elbows_count", 0),
        "tees_count": payload.get("tees_count", 0),
        "end_caps_count": payload.get("end_caps_count", 0),
        "cable_length_m": payload.get("cable_length_m", 0.0),
        "drip_hose_length_m": payload.get("drip_hose_length_m", 0.0),
    }
    for k in sorted(by_diam.keys()):
        row[f"pipe_{k}_m"] = by_diam[k]

    with summary_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=headers_all)
        w.writeheader()
        w.writerow(row)

    # 2) Pipe-by-diameter CSV (normalized)
    pipes_path = base.with_name(base.name + "_pipe_by_diameter.csv")
    with pipes_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["diameter", "length_m"])
        w.writeheader()
        for k in sorted(by_diam.keys()):
            w.writerow({"diameter": k, "length_m": by_diam[k]})

    # 3) Valve boxes CSV
    vb_path = base.with_name(base.name + "_valve_boxes.csv")
    with vb_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "valves_count"])
        w.writeheader()
        for vb in payload.get("valve_boxes", []):
            w.writerow({"id": vb.get("id"), "valves_count": vb.get("valves_count", 0)})


def main() -> None:
    load_dotenv()
    ap = argparse.ArgumentParser(description="AutoBoM AI Agent: generate BoM from DXF")
    ap.add_argument("--file", required=True, help="Path to input DXF file")
    ap.add_argument("--out", default=str(Path("data") / "output_bom.json"), help="Output JSON path")
    ap.add_argument("--no-llm", action="store_true", help="Disable LLM; use heuristic mapping only")
    ap.add_argument("--mcp", action="store_true", help="Call the MCP server over stdio instead of in-process parser")
    ap.add_argument("--config", help="Path to JSON config overriding naming rules and spacing")
    ap.add_argument("--format", choices=["canonical", "bom"], default="canonical", help="Output format")
    ap.add_argument("--csv", action="store_true", help="Also export CSV files (canonical format only)")
    args = ap.parse_args()

    # Build BoM (Pydantic model) regardless; canonical formatter may use it
    bom = build_bom_from_file(args.file, prefer_llm=not args.no_llm, use_mcp=args.mcp)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if args.format == "canonical":
        cfg = load_config(args.config)
        # Need raw entities for canonical derivations
        raw = extract_entities_via_mcp(args.file) if args.mcp else None
        if raw is None:
            # Use in-process if available; else fallback to MCP
            try:
                from mcp_server.dwg_parser import extract_entities as _extract

                raw = _extract(args.file)  # type: ignore
            except Exception:
                raw = extract_entities_via_mcp(args.file)
        payload = to_canonical_schema(args.file, raw, bom, config=cfg)
        if args.csv:
            base = out_path.with_suffix("")
            _write_canonical_csvs(payload, base)
    else:
        payload = bom.model_dump()

    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if args.format == "canonical" and args.csv:
        print(f"Wrote {args.format} to {out_path} and CSVs with base '{out_path.with_suffix('').name}_*.csv'")
    else:
        print(f"Wrote {args.format} to {out_path}")
