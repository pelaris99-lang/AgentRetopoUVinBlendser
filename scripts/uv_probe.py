from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "addon"))

from grace_agent_retopo.retopo_runner import available_tools  # noqa: E402
from grace_agent_retopo.uv_analysis import analyze_uv_scene  # noqa: E402


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--object", action="append", dest="objects", default=[])
    parser.add_argument("--selected-only", action="store_true")
    parser.add_argument("--detailed", action="store_true")
    return parser.parse_args(argv)


def main():
    args = parse_args()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if args.objects:
        wanted = set(args.objects)
        for obj in bpy.context.scene.objects:
            obj.select_set(obj.name in wanted)
        args.selected_only = True

    objects = analyze_uv_scene(bpy.context, selected_only=args.selected_only, detailed=args.detailed)
    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "blender_version": bpy.app.version_string,
        "blend": bpy.data.filepath,
        "tools": available_tools(headless=True),
        "objects": objects,
        "summary": {
            "mesh_count": len(objects),
            "objects_with_uv": sum(1 for obj in objects if obj["has_uv"]),
            "objects_with_image_textures": sum(1 for obj in objects if obj["has_image_textures"]),
        },
    }
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"ok": True, "output": str(output), "mesh_count": len(objects)}))


if __name__ == "__main__":
    main()
