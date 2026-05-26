from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "addon"))

from grace_agent_retopo.mesh_analysis import mesh_stats  # noqa: E402
from grace_agent_retopo.retopo_runner import apply_scale_on_duplicate, duplicate_source, set_active  # noqa: E402


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--object", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--angles", nargs="+", type=float, default=[20, 25, 30, 35, 45, 60])
    return parser.parse_args(argv)


def count_sharp_edges(obj):
    mesh = obj.data
    attr = mesh.attributes.get("sharp_edge")
    if attr and attr.domain == "EDGE" and attr.data_type == "BOOLEAN":
        return sum(1 for item in attr.data if item.value)
    return sum(1 for edge in mesh.edges if getattr(edge, "use_edge_sharp", False))


def mark_by_angle(obj, angle_deg):
    set_active(obj)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.shade_smooth(keep_sharp_edges=True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="EDGE")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.set_sharpness_by_angle(angle=math.radians(angle_deg), extend=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    obj.data.update()


def main():
    args = parse_args()
    source = bpy.data.objects.get(args.object)
    if source is None:
        raise ValueError(f"Object not found: {args.object}")

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)

    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "blender_version": bpy.app.version_string,
        "blend": bpy.data.filepath,
        "object": args.object,
        "angles": [],
    }

    for angle in args.angles:
        working = duplicate_source(source, suffix=f"_FEATURE_{int(angle)}")
        applied = apply_scale_on_duplicate(working)
        mark_by_angle(working, angle)
        stats = mesh_stats(working, detailed=False)
        sharp_edges = count_sharp_edges(working)
        report["angles"].append(
            {
                "angle_deg": angle,
                "preflight": ["apply_scale"] if applied else [],
                "edges": stats["edges"],
                "faces": stats["faces"],
                "sharp_edges": sharp_edges,
                "sharp_edge_ratio": round(sharp_edges / max(1, stats["edges"]), 6),
                "smooth_faces": sum(1 for poly in working.data.polygons if poly.use_smooth),
            }
        )
        bpy.data.objects.remove(working, do_unlink=True)

    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"ok": True, "output": str(output)}))


if __name__ == "__main__":
    main()
