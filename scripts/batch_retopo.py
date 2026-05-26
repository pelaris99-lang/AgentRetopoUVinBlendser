from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "addon"))

from grace_agent_retopo.mesh_analysis import mesh_stats  # noqa: E402
from grace_agent_retopo.qa_render import render_views  # noqa: E402
from grace_agent_retopo.retopo_runner import (  # noqa: E402
    apply_scale_on_duplicate,
    available_tools,
    duplicate_source,
    run_strategy,
    run_voxel_remesh,
)
from grace_agent_retopo.strategy import build_strategies  # noqa: E402


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--quality", choices=["draft", "balanced", "high"], default="draft")
    parser.add_argument("--object", action="append", dest="objects", default=[])
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--repair-manifold", action="store_true")
    parser.add_argument("--merge-threshold", type=float, default=1e-6)
    parser.add_argument("--voxel-fallback", action="store_true")
    parser.add_argument("--voxel-only", action="store_true")
    parser.add_argument("--voxel-divisions", type=float, default=80)
    parser.add_argument("--voxel-size", type=float)
    parser.add_argument("--render-qa", action="store_true")
    return parser.parse_args(argv)


def selected_meshes(names):
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if names:
        wanted = set(names)
        meshes = [obj for obj in meshes if obj.name in wanted]
    return meshes


def main():
    args = parse_args()
    execute = bool(args.execute and not args.dry_run)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    meshes = selected_meshes(args.objects)
    stats = [mesh_stats(obj, detailed=False) for obj in meshes]
    tools = available_tools(headless=True)
    plans = build_strategies(stats, tools=tools, quality=args.quality)
    if args.repair_manifold:
        for plan in plans:
            plan["preprocess"].append({"step": "repair_nonmanifold", "enabled": True})
            plan["remesher"]["repair_nonmanifold"] = True
            plan["remesher"]["merge_threshold"] = args.merge_threshold
    if args.voxel_fallback or args.voxel_only:
        for plan in plans:
            plan["remesher"]["voxel_divisions"] = args.voxel_divisions
            if args.voxel_size:
                plan["remesher"]["voxel_size"] = args.voxel_size

    if args.voxel_fallback:
        for plan in plans:
            plan["fallbacks"] = [
                {
                    "step": "voxel_then_quadriflow",
                    "enabled": True,
                    "reason": "Explicit run flag accepted lossy manifold fallback.",
                }
            ]
            plan["remesher"]["voxel_fallback"] = True

    if args.voxel_only:
        results = []
        result_objects = []
        for obj, plan in zip(meshes, plans):
            working = duplicate_source(obj, suffix="_VOXEL")
            preflight = []
            applied = apply_scale_on_duplicate(working)
            if applied:
                preflight.append(applied)
            voxel_info = run_voxel_remesh(working, plan["remesher"])
            result = {
                "source": obj.name,
                "mode": "voxel_only",
                "preflight": preflight,
                "voxel": voxel_info,
                "success": voxel_info.get("success", False),
                "result_object": working.name if voxel_info.get("success") else None,
            }
            if voxel_info.get("success"):
                result["result_stats"] = mesh_stats(working, detailed=False)
                result_objects.append(working)
            else:
                bpy.data.objects.remove(working, do_unlink=True)
            results.append(result)

        renders = {}
        if args.render_qa and result_objects:
            renders = render_views(result_objects, output_dir / "renders", "voxel_result")

        report = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "blender_version": bpy.app.version_string,
            "blend": bpy.data.filepath,
            "quality": args.quality,
            "execute": True,
            "mode": "voxel_only",
            "tools": tools,
            "input_meshes": stats,
            "plans": plans,
            "results": results,
            "renders": renders,
        }
        report_path = output_dir / "voxel_report.json"
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        if result_objects:
            bpy.ops.wm.save_as_mainfile(filepath=str(output_dir / "voxel_candidate.blend"))
        print(json.dumps({"ok": True, "mode": "voxel_only", "output": str(report_path), "mesh_count": len(meshes)}))
        return

    results = []
    result_objects = []
    for obj, plan in zip(meshes, plans):
        run = run_strategy(obj, plan, execute=execute)
        results.append(run)
        result_name = run.get("result_object")
        if run.get("success") and result_name and bpy.data.objects.get(result_name):
            result_objects.append(bpy.data.objects[result_name])

    renders = {}
    if execute and args.render_qa and result_objects:
        renders = render_views(result_objects, output_dir / "renders", "batch_result")

    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "blender_version": bpy.app.version_string,
        "blend": bpy.data.filepath,
        "quality": args.quality,
        "execute": execute,
        "tools": tools,
        "input_meshes": stats,
        "plans": plans,
        "results": results,
        "renders": renders,
    }

    report_path = output_dir / ("batch_report.json" if execute else "dry_run_plan.json")
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if execute and result_objects:
        bpy.ops.wm.save_as_mainfile(filepath=str(output_dir / "candidate.blend"))
    print(json.dumps({"ok": True, "execute": execute, "output": str(report_path), "mesh_count": len(meshes)}))


if __name__ == "__main__":
    main()
