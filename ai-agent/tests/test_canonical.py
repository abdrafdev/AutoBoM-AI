from ai_agent.agent import _heuristic_map, to_canonical_schema


def test_canonical_counts_and_lengths_default_config():
    raw = {
        "blocks": {
            "by_name": [
                {"name": "SPRINKLER_HEAD", "count": 5, "locations": [{"x": 0, "y": 0}], "layers": ["0"]},
                {"name": "ELBOW_90", "count": 3, "locations": []},
                {"name": "TEE_EQUAL", "count": 2, "locations": []},
                {"name": "ENDCAP", "count": 4, "locations": []},
                {"name": "VALVE_BOX", "count": 1, "locations": [{"x": 0.0, "y": 0.0}]},
                {"name": "VALVE", "count": 2, "locations": [{"x": 0.5, "y": 0.5}, {"x": 10.0, "y": 10.0}]},
            ]
        },
        "polylines": {
            "by_layer": [
                {"layer": "PIPE_DN25", "total_length": 100.0},
                {"layer": "CABLE_MAIN", "total_length": 50.0},
            ]
        },
        "hatches": {
            "by_layer": [{"layer": "DRIP_ZONE"}],
            "details": [{"layer": "DRIP_ZONE", "area": 30.0, "perimeter": 40.0}],
        },
    }

    bom = _heuristic_map(raw)
    out = to_canonical_schema("demo.dxf", raw, bom)

    assert out["sprinkler_nozzles_count"] == 5
    # Only PIPE_* layers counted for pipes
    assert out["pipe_lengths_m"]["overall"] == 100.0
    assert out["pipe_lengths_m"]["by_diameter"]["dn25"] == 100.0

    # Block-derived counts
    assert out["elbows_count"] == 3
    assert out["tees_count"] == 2
    assert out["end_caps_count"] == 4

    # Cable length from matching layer name
    assert out["cable_length_m"] == 50.0

    # Valve box proximity: one near valve (0.5,0.5) within default radius 1.5
    assert out["valve_boxes"] == [{"id": "VB1", "valves_count": 1}]

    # Drip length: area/spacing = 30/0.3 = 100
    assert out["drip_hose_length_m"] == 100.0


def test_canonical_drip_fallback_to_perimeter():
    raw = {
        "blocks": {"by_name": []},
        "polylines": {"by_layer": []},
        "hatches": {
            "by_layer": [{"layer": "DRIP_ZONE"}],
            "details": [{"layer": "DRIP_ZONE", "perimeter": 25.0}],
        },
    }
    bom = _heuristic_map({"blocks": {"by_name": []}, "polylines": {"by_layer": []}, "hatches": {"by_layer": []}})
    out = to_canonical_schema("demo.dxf", raw, bom)
    assert out["drip_hose_length_m"] == 25.0
