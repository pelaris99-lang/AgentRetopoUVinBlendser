from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "addon"))

from grace_agent_retopo.uv_overlay import generate_uv_seam_overlay  # noqa: E402


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--object", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--mark-boundary", action="store_true")
    parser.add_argument("--mark-sharp-angle-deg", type=float)
    parser.add_argument("--resolution", type=int, default=1280)
    return parser.parse_args(argv)


def main():
    args = parse_args()
    obj = bpy.data.objects.get(args.object)
    if obj is None:
        raise ValueError(f"Object not found: {args.object}")

    report, overlays = generate_uv_seam_overlay(
        obj,
        args.output_dir,
        mark_boundary=args.mark_boundary,
        sharp_angle_deg=args.mark_sharp_angle_deg,
        resolution=args.resolution,
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(args.output_dir) / "uv_seam_overlay.blend"))
    print(json.dumps({"ok": True, "output": str(Path(args.output_dir) / "uv_seam_overlay_report.json"), "overlay_count": len(overlays)}))


if __name__ == "__main__":
    main()
