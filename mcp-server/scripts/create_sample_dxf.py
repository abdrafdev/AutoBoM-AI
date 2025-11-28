import argparse
import ezdxf


def create_sample(path: str):
    doc = ezdxf.new(setup=True)
    msp = doc.modelspace()

    # Pipes: chain of 10x 10-unit segments (total 100)
    if "PIPE_DN25" not in doc.layers:
        doc.layers.add("PIPE_DN25")
    points = [(i * 10.0, 0.0) for i in range(11)]
    msp.add_lwpolyline(points, dxfattribs={"layer": "PIPE_DN25"})

    # Block def and inserts
    if "SPRINKLER_HEAD" not in doc.blocks:
        blk = doc.blocks.new(name="SPRINKLER_HEAD")
        blk.add_circle((0, 0), radius=0.2)
    for i in range(5):
        msp.add_blockref("SPRINKLER_HEAD", (i * 2.0, 5.0))

    # Hatch drip zone: 10x10 square
    if "DRIP_ZONE" not in doc.layers:
        doc.layers.add("DRIP_ZONE")
    hatch = msp.add_hatch(color=3, dxfattribs={"layer": "DRIP_ZONE"})
    hatch.paths.add_polyline_path([(0, 0), (10, 0), (10, 10), (0, 10)], is_closed=True)

    doc.saveas(path)
    print(f"Wrote sample DXF to {path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", help="Output DXF path, e.g., ..\\data\\sample.dxf")
    args = ap.parse_args()
    create_sample(args.out)
