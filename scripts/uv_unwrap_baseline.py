from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "addon"))

from grace_agent_retopo.qa_render import render_views  # noqa: E402
from grace_agent_retopo.retopo_runner import set_active  # noqa: E402


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--object", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--angle-seam-deg", type=float, default=60.0)
    parser.add_argument("--margin", type=float, default=0.003)
    parser.add_argument("--resolution", type=int, default=1280)
    return parser.parse_args(argv)


def edge_face_map(mesh):
    mapping = defaultdict(list)
    for polygon in mesh.polygons:
        for edge_key in polygon.edge_keys:
            mapping[tuple(sorted(edge_key))].append(polygon.index)
    return mapping


def mark_boundary_and_angle_seams(obj, angle_deg):
    mesh = obj.data
    mesh.update(calc_edges=True)
    mapping = edge_face_map(mesh)
    edge_lookup = {tuple(sorted(edge.vertices[:])): edge for edge in mesh.edges}
    boundary_count = 0
    angle_count = 0
    for edge in mesh.edges:
        edge.use_seam = False

    for key, polygon_indices in mapping.items():
        edge = edge_lookup.get(key)
        if edge is None:
            continue
        if len(polygon_indices) == 1:
            edge.use_seam = True
            boundary_count += 1
        elif len(polygon_indices) == 2:
            angle = mesh.polygons[polygon_indices[0]].normal.angle(mesh.polygons[polygon_indices[1]].normal, 0.0)
            if math.degrees(angle) >= angle_deg:
                edge.use_seam = True
                angle_count += 1

    return {"boundary_seams": boundary_count, "angle_seams": angle_count, "total_seams": boundary_count + angle_count}


def unwrap_object(obj, margin):
    set_active(obj)
    bpy.ops.object.mode_set(mode="OBJECT")
    if not obj.data.uv_layers:
        obj.data.uv_layers.new(name="AGRT_BaselineUV")
    else:
        obj.data.uv_layers.active = obj.data.uv_layers[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    result = bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")
    return list(result)


def uv_stats(obj):
    layer = obj.data.uv_layers.active
    if not layer:
        return {"has_uv": False}
    coords = [loop.uv.copy() for loop in layer.data]
    if not coords:
        return {"has_uv": True, "uv_count": 0}
    min_u = min(co.x for co in coords)
    max_u = max(co.x for co in coords)
    min_v = min(co.y for co in coords)
    max_v = max(co.y for co in coords)
    outside = sum(1 for co in coords if co.x < 0 or co.x > 1 or co.y < 0 or co.y > 1)
    return {
        "has_uv": True,
        "active_uv": layer.name,
        "uv_count": len(coords),
        "bounds": [round(min_u, 6), round(min_v, 6), round(max_u, 6), round(max_v, 6)],
        "outside_0_1_ratio": round(outside / max(len(coords), 1), 6),
    }


def ensure_checker_material(obj, scale=18.0):
    material = bpy.data.materials.get("AGRT_UV_Checker")
    if material is None:
        material = bpy.data.materials.new("AGRT_UV_Checker")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    checker = nodes.new("ShaderNodeTexChecker")
    texcoord = nodes.new("ShaderNodeTexCoord")
    checker.inputs["Scale"].default_value = scale
    checker.inputs["Color1"].default_value = (0.05, 0.05, 0.05, 1.0)
    checker.inputs["Color2"].default_value = (0.9, 0.9, 0.85, 1.0)
    links.new(texcoord.outputs["UV"], checker.inputs["Vector"])
    links.new(checker.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

    obj.data.materials.clear()
    obj.data.materials.append(material)


def main():
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    obj = bpy.data.objects.get(args.object)
    if obj is None:
        raise ValueError(f"Object not found: {args.object}")

    seam_counts = mark_boundary_and_angle_seams(obj, args.angle_seam_deg)
    unwrap_result = unwrap_object(obj, args.margin)
    stats = uv_stats(obj)
    ensure_checker_material(obj)
    renders = render_views([obj], output_dir / "renders", "uv_checker", resolution=args.resolution)
    blend_path = output_dir / "uv_baseline_candidate.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "blender_version": bpy.app.version_string,
        "blend": bpy.data.filepath,
        "object": obj.name,
        "angle_seam_deg": args.angle_seam_deg,
        "margin": args.margin,
        "seams": seam_counts,
        "unwrap_result": unwrap_result,
        "uv_stats": stats,
        "renders": renders,
        "candidate_blend": str(blend_path),
    }
    report_path = output_dir / "uv_unwrap_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"ok": True, "output": str(report_path), "seams": seam_counts, "uv_stats": stats}))


if __name__ == "__main__":
    main()
