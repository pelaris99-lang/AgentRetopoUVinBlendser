from __future__ import annotations

import json
import math
from collections import Counter
from datetime import datetime
from pathlib import Path

import bpy
import mathutils

from .qa_render import render_views
from .retopo_runner import set_active


def edge_use_counts(mesh):
    counts = Counter()
    for polygon in mesh.polygons:
        for key in polygon.edge_keys:
            counts[tuple(sorted(key))] += 1
    return counts


def ensure_overlay_material(name, color):
    material = bpy.data.materials.get(name)
    if material is None:
        material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    nodes = material.node_tree.nodes
    principled = nodes.get("Principled BSDF")
    if principled:
        if "Base Color" in principled.inputs:
            principled.inputs["Base Color"].default_value = color
        if "Emission Color" in principled.inputs:
            principled.inputs["Emission Color"].default_value = color
        if "Emission Strength" in principled.inputs:
            principled.inputs["Emission Strength"].default_value = 3.0
    return material


def world_bbox_diagonal(obj):
    corners = [obj.matrix_world @ mathutils.Vector(corner) for corner in obj.bound_box]
    mins = mathutils.Vector((min(v.x for v in corners), min(v.y for v in corners), min(v.z for v in corners)))
    maxs = mathutils.Vector((max(v.x for v in corners), max(v.y for v in corners), max(v.z for v in corners)))
    return max((maxs - mins).length, 0.001)


def vertex_world_normal(obj, vertex_index):
    normal = obj.matrix_world.to_3x3() @ obj.data.vertices[vertex_index].normal
    if normal.length == 0:
        return normal
    normal.normalize()
    return normal


def create_edge_overlay(obj, edge_keys, name, material_name, color):
    mesh = obj.data
    diagonal = world_bbox_diagonal(obj)
    lift = diagonal * 0.003
    bevel_depth = max(diagonal * 0.0018, 0.0006)
    curve = bpy.data.curves.new(name + "Curve", type="CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 1
    curve.render_resolution_u = 1
    curve.bevel_depth = bevel_depth
    curve.bevel_resolution = 2
    curve.fill_mode = "FULL"

    for key in edge_keys:
        spline = curve.splines.new("POLY")
        spline.points.add(1)
        for point, vertex_index in zip(spline.points, key):
            co = obj.matrix_world @ mesh.vertices[vertex_index].co
            co = co + vertex_world_normal(obj, vertex_index) * lift
            point.co = (co.x, co.y, co.z, 1.0)

    overlay = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(overlay)
    overlay.data.materials.append(ensure_overlay_material(material_name, color))
    overlay.show_in_front = True
    return overlay


def sharp_edge_keys_by_angle(obj, angle_deg):
    set_active(obj)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.shade_smooth(keep_sharp_edges=True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="EDGE")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.set_sharpness_by_angle(angle=math.radians(angle_deg), extend=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    attr = obj.data.attributes.get("sharp_edge")
    if not attr:
        return []
    return [tuple(edge.vertices[:]) for edge, value in zip(obj.data.edges, attr.data) if value.value]


def build_uv_seam_overlays(obj, mark_boundary=True, sharp_angle_deg=None):
    overlays = []
    report_items = []
    mesh = obj.data
    counts = edge_use_counts(mesh)

    if mark_boundary:
        boundary_keys = [key for key, count in counts.items() if count == 1]
        overlay = create_edge_overlay(
            obj,
            boundary_keys,
            f"AGRT_UV_Boundary_{obj.name}",
            "AGRT_UV_Boundary_Red",
            (1.0, 0.05, 0.02, 1.0),
        )
        overlays.append(overlay)
        report_items.append({"type": "boundary_edges", "edge_count": len(boundary_keys), "object": overlay.name})

    if sharp_angle_deg is not None:
        sharp_keys = sharp_edge_keys_by_angle(obj, sharp_angle_deg)
        overlay = create_edge_overlay(
            obj,
            sharp_keys,
            f"AGRT_UV_Sharp_{int(sharp_angle_deg)}_{obj.name}",
            "AGRT_UV_Sharp_Blue",
            (0.05, 0.35, 1.0, 1.0),
        )
        overlays.append(overlay)
        report_items.append(
            {
                "type": "sharp_angle_edges",
                "angle_deg": sharp_angle_deg,
                "edge_count": len(sharp_keys),
                "object": overlay.name,
            }
        )

    return overlays, report_items


def generate_uv_seam_overlay(obj, output_dir, mark_boundary=True, sharp_angle_deg=45.0, resolution=1280):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    overlays, overlay_items = build_uv_seam_overlays(
        obj,
        mark_boundary=mark_boundary,
        sharp_angle_deg=sharp_angle_deg,
    )
    renders = render_views([obj] + overlays, output_dir / "renders", "uv_seam_overlay", resolution=resolution)
    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "blender_version": bpy.app.version_string,
        "blend": bpy.data.filepath,
        "object": obj.name,
        "overlays": overlay_items,
        "renders": renders,
    }
    report_path = output_dir / "uv_seam_overlay_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report, overlays
