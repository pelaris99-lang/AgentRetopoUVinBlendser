from __future__ import annotations

import argparse
import json
import math
import sys
import time
from datetime import datetime
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "addon"))

from grace_agent_retopo.mesh_analysis import mesh_stats  # noqa: E402
from grace_agent_retopo.qa_render import render_views  # noqa: E402
from grace_agent_retopo.retopo_runner import apply_scale_on_duplicate, duplicate_source, set_active  # noqa: E402

DEFAULT_QR_PARENT = (
    "C:/Users/Siyuan Ouyang/OneDrive/SoftWare/BlenderPlugin/"
    "QuadRemesher/EN_QuadRemesher_1.3.1_Win_CNUS_Addon"
)


class HeadlessOperator:
    def __init__(self):
        self.messages = []
        self.remeshProcess = None
        self.IsRemeshing = False
        self.retopoFilename = ""
        self.progressFilename = ""
        self.Aborted = False
        self.StartRemeshingTime = 0
        self.timer = None

    def report(self, level, message):
        self.messages.append({"level": sorted(level), "message": str(message)})


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--addon-parent", default=DEFAULT_QR_PARENT)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--object")
    parser.add_argument("--target-count", type=int, default=1000)
    parser.add_argument("--adaptive-size", type=float, default=50.0)
    parser.add_argument("--use-normals", action="store_true")
    parser.add_argument("--use-materials", action="store_true")
    parser.add_argument("--disable-auto-hard-edges", action="store_true")
    parser.add_argument("--shade-smooth", action="store_true")
    parser.add_argument("--mark-sharp-angle-deg", type=float)
    parser.add_argument("--shade-smooth-by-angle-deg", type=float)
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--render-qa", action="store_true")
    return parser.parse_args(argv)


def load_quadremesher(addon_parent):
    sys.path.insert(0, addon_parent)
    load_report = {
        "addon_parent": addon_parent,
        "mode": "manual_headless_register",
        "register_errors": [],
        "has_scene_props": False,
    }
    try:
        import QuadRemesher
        QuadRemesher.RGI()
        QuadRemesher.RCL(QuadRemesher.CL)
        if not hasattr(bpy.types.Scene, "qremesher"):
            bpy.types.Scene.qremesher = bpy.props.PointerProperty(type=QuadRemesher.QRSettingsPropertyGroup)
        try:
            QuadRemesher.INA("io_scene_fbx")
        except Exception as exc:
            load_report["register_errors"].append(f"enable_fbx:{type(exc).__name__}: {exc}")
    except Exception as exc:
        load_report["register_errors"].append(f"{type(exc).__name__}: {exc}")
    load_report["has_scene_props"] = hasattr(bpy.context.scene, "qremesher")
    import QuadRemesher.qr_operators as qr_operators

    return qr_operators, load_report


def ensure_smoke_mesh():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, location=(0, 0, 0))
    obj = bpy.context.object
    obj.name = "AGRT_QR_SmokeSphere"
    return obj


def select_input_object(name):
    if name:
        obj = bpy.data.objects.get(name)
        if obj is None:
            raise ValueError(f"Object not found: {name}")
        working = duplicate_source(obj, suffix="_QRTEST")
        applied = apply_scale_on_duplicate(working)
        set_active(working)
        return working, [applied] if applied else []
    obj = ensure_smoke_mesh()
    set_active(obj)
    return obj, []


def count_sharp_edges(obj):
    mesh = obj.data
    attr = mesh.attributes.get("sharp_edge")
    if attr and attr.domain == "EDGE" and attr.data_type == "BOOLEAN":
        return sum(1 for item in attr.data if item.value)
    return sum(1 for edge in mesh.edges if getattr(edge, "use_edge_sharp", False))


def apply_feature_guidance(obj, args):
    report = {
        "shade_smooth": bool(args.shade_smooth),
        "mark_sharp_angle_deg": args.mark_sharp_angle_deg,
        "shade_smooth_by_angle_deg": args.shade_smooth_by_angle_deg,
        "sharp_edges_before": count_sharp_edges(obj),
        "sharp_edges_after": None,
        "sharp_edge_ratio_after": None,
        "polygons_smooth_after": None,
        "actions": [],
    }
    set_active(obj)
    bpy.ops.object.mode_set(mode="OBJECT")

    if args.shade_smooth or args.use_normals or args.shade_smooth_by_angle_deg is not None:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        set_active(obj)
        bpy.ops.object.shade_smooth(keep_sharp_edges=True)
        report["actions"].append("shade_smooth_keep_sharp")

    if args.shade_smooth_by_angle_deg is not None:
        bpy.ops.object.shade_smooth_by_angle(
            angle=math.radians(args.shade_smooth_by_angle_deg),
            keep_sharp_edges=False,
        )
        report["actions"].append("shade_smooth_by_angle")

    if args.mark_sharp_angle_deg is not None:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="EDGE")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.set_sharpness_by_angle(
            angle=math.radians(args.mark_sharp_angle_deg),
            extend=False,
        )
        bpy.ops.object.mode_set(mode="OBJECT")
        report["actions"].append("set_sharpness_by_angle")

    obj.data.update()
    sharp_after = count_sharp_edges(obj)
    report["sharp_edges_after"] = sharp_after
    report["sharp_edge_ratio_after"] = round(sharp_after / max(1, len(obj.data.edges)), 6)
    if obj.data.polygons:
        report["polygons_smooth_after"] = sum(1 for poly in obj.data.polygons if poly.use_smooth)
    return report


def configure_quadremesher(target_count, adaptive_size, use_normals, use_materials, autodetect_hard_edges):
    props = bpy.context.scene.qremesher
    props.target_count = int(target_count)
    props.adaptive_size = float(adaptive_size)
    props.adapt_quad_count = True
    props.use_vertex_color = False
    props.use_materials = bool(use_materials)
    props.use_normals = bool(use_normals)
    props.autodetect_hard_edges = bool(autodetect_hard_edges)
    props.symmetry_x = False
    props.symmetry_y = False
    props.symmetry_z = False
    return {
        "target_count": props.target_count,
        "adaptive_size": props.adaptive_size,
        "adapt_quad_count": props.adapt_quad_count,
        "use_vertex_color": props.use_vertex_color,
        "use_materials": props.use_materials,
        "use_normals": props.use_normals,
        "autodetect_hard_edges": props.autodetect_hard_edges,
        "symmetry_x": props.symmetry_x,
        "symmetry_y": props.symmetry_y,
        "symmetry_z": props.symmetry_z,
    }


def run_headless_quadremesher(qr_operators, context, timeout):
    op = HeadlessOperator()
    qr_operators.doRemeshing_Start(op, context)
    progress = []
    started = time.time()
    success = False
    if not op.IsRemeshing:
        return {
            "success": False,
            "seconds": round(time.time() - started, 3),
            "messages": op.messages,
            "progress": progress,
            "error": "remeshing_did_not_start",
            "retopo_file": op.retopoFilename,
            "progress_file": op.progressFilename,
        }

    while time.time() - started < timeout:
        value, text = qr_operators.update_progress_bar(op)
        progress.append({"seconds": round(time.time() - started, 3), "value": value, "text": text})
        if value == 2:
            qr_operators.doRemeshing_Finish(op, context)
            success = True
            break
        if value < 0 and value not in (-10, -11):
            break
        time.sleep(0.5)

    if not success and op.remeshProcess is not None and op.remeshProcess.poll() is None:
        try:
            op.remeshProcess.terminate()
        except Exception:
            pass

    return {
        "success": success,
        "seconds": round(time.time() - started, 3),
        "messages": op.messages,
        "progress": progress[-20:],
        "retopo_file": op.retopoFilename,
        "progress_file": op.progressFilename,
        "process_returncode": None if op.remeshProcess is None else op.remeshProcess.poll(),
    }


def main():
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    qr_operators, load_report = load_quadremesher(args.addon_parent)
    input_obj, preflight = select_input_object(args.object)
    feature_guidance = apply_feature_guidance(input_obj, args)
    source_stats = mesh_stats(input_obj, detailed=False)
    settings = configure_quadremesher(
        args.target_count,
        args.adaptive_size,
        args.use_normals,
        args.use_materials,
        not args.disable_auto_hard_edges,
    )

    run = run_headless_quadremesher(qr_operators, bpy.context, args.timeout)
    result_obj = bpy.context.object if run["success"] else None
    result_stats = mesh_stats(result_obj, detailed=False) if result_obj else None

    renders = {}
    if args.render_qa and result_obj:
        renders = render_views([result_obj], output_dir / "renders", "quadremesher_result")

    if result_obj:
        bpy.ops.wm.save_as_mainfile(filepath=str(output_dir / "quadremesher_candidate.blend"))

    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "blender_version": bpy.app.version_string,
        "blend": bpy.data.filepath,
        "load": load_report,
        "input_object": input_obj.name,
        "preflight": preflight,
        "feature_guidance": feature_guidance,
        "source_stats": source_stats,
        "settings": settings,
        "run": run,
        "result_object": result_obj.name if result_obj else None,
        "result_stats": result_stats,
        "renders": renders,
    }
    report_path = output_dir / "quadremesher_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"ok": True, "success": run["success"], "output": str(report_path)}))


if __name__ == "__main__":
    main()
