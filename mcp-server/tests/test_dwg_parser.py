import ezdxf

from mcp_server import dwg_parser


def make_synthetic_dxf(path: str):
    doc = ezdxf.new(setup=True)
    msp = doc.modelspace()

    # Pipes: one LWPOLYLINE on layer PIPE_DN25 with total length 100 units (10 segments of 10 units)
    doc.layers.add("PIPE_DN25")
    points = [(i * 10.0, 0.0) for i in range(11)]  # 0..100 step 10
    msp.add_lwpolyline(points, dxfattribs={"layer": "PIPE_DN25"})

    # Blocks: SPRINKLER_HEAD inserted 5 times
    if "SPRINKLER_HEAD" not in doc.blocks:
        blk = doc.blocks.new(name="SPRINKLER_HEAD")
        # simple marker
        blk.add_circle((0, 0), radius=0.2)
    for i in range(5):
        msp.add_blockref("SPRINKLER_HEAD", (i * 2.0, 5.0))

    # Hatch: simple square on layer DRIP_ZONE (10x10 area)
    doc.layers.add("DRIP_ZONE")
    hatch = msp.add_hatch(color=2, dxfattribs={"layer": "DRIP_ZONE"})
    hatch.paths.add_polyline_path([(0, 0), (10, 0), (10, 10), (0, 10)], is_closed=True)

    doc.saveas(path)


def test_extract_entities(tmp_path):
    dxf_path = tmp_path / "sample.dxf"
    make_synthetic_dxf(str(dxf_path))

    summary = dwg_parser.read_drawing_summary(str(dxf_path))
    assert "PIPE_DN25" in summary["layers"]

    data = dwg_parser.extract_entities(str(dxf_path))

    # Check blocks
    blocks = {b["name"]: b for b in data["blocks"]["by_name"]}
    assert blocks["SPRINKLER_HEAD"]["count"] == 5

    # Check polyline length aggregation
    pipe_layers = {x["layer"]: x["total_length"] for x in data["polylines"]["by_layer"]}
    assert abs(pipe_layers.get("PIPE_DN25", 0.0) - 100.0) < 1e-6

    # Hatch present (area approximation may be None if unsupported)
    hatch_layers = {x["layer"] for x in data["hatches"]["by_layer"]}
    assert "DRIP_ZONE" in hatch_layers
