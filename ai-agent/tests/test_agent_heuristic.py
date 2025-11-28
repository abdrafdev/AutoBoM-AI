from ai_agent.agent import _heuristic_map


def test_heuristic_map_basic():
    raw = {
        "blocks": {
            "by_name": [
                {"name": "SPRINKLER_HEAD", "count": 3, "layers": ["0"]},
                {"name": "MAIN_VALVE", "count": 1, "layers": ["VALVES"]},
            ]
        },
        "polylines": {
            "by_layer": [
                {"layer": "PIPE_DN25", "total_length": 42.0},
                {"layer": "PIPE_MISC", "total_length": 10.0},
            ]
        },
        "hatches": {"by_layer": [{"layer": "DRIP_ZONE"}]},
    }
    bom = _heuristic_map(raw)
    assert any(i.category == "sprinkler_head" and i.count == 3 for i in bom.items)
    assert any(p.layer == "PIPE_DN25" and p.length_m == 42.0 for p in bom.pipes)
    assert any(d.layer == "DRIP_ZONE" for d in bom.drip_zones)
