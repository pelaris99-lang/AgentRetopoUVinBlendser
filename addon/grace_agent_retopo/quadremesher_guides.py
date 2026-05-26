from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path

import bpy


GUIDE_COLLECTION = "AGRT Manual QuadRemesher Guides"
NEUTRAL_MAT = "AGRT_Guide_Neutral"
PRESERVE_MAT = "AGRT_Guide_Preserve_Candidate"
BOUNDARY_MAT = "AGRT_Guide_Boundary_Candidate"
ANGLE_LINE_MAT = "AGRT_Guide_Angle_Lines"
BOUNDARY_LINE_MAT = "AGRT_Guide_Boundary_Lines"


def ensure_material(name, color):
    material = bpy.data.materials.get(name)
    if material is None:
        material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    nodes = material.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = color
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = color
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = 0.6
    return material


def ensure_collection(name=GUIDE_COLLECTION):
    collection = bpy.data.collections.get(name)
    if collection is None:
        collection = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(collection)
    return collection


def duplicate_for_guides(obj):
    mesh_copy = obj.data.copy()
    mesh_copy.name = f"{obj.data.name}_AGRT_GUIDE"
    guide = obj.copy()
    guide.data = mesh_copy
    guide.name = f"AGRT_GUIDE_{obj.name}"
    ensure_collection().objects.link(guide)
    guide["agrt_manual_guide_stage"] = True
    guide["agrt_source_object"] = obj.name
    return guide


def edge_face_map(mesh):
    mapping = {edge.index: [] for edge in mesh.edges}
    key_to_index = {tuple(sorted(edge.vertices)): edge.index for edge in mesh.edges}
    for polygon in mesh.polygons:
        for key in polygon.edge_keys:
            edge_index = key_to_index.get(tuple(sorted(key)))
            if edge_index is not None:
                mapping[edge_index].append(polygon.index)
    return mapping


def mark_edge(edge, *, seam=True, sharp=True):
    if seam:
        edge.use_seam = True
    if sharp and hasattr(edge, "use_edge_sharp"):
        edge.use_edge_sharp = True


def create_edge_line_object(guide, edge_indices, name, material, bevel_depth, offset):
    if not edge_indices:
        return None
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 1
    curve.bevel_depth = bevel_depth
    curve.bevel_resolution = 1
    for edge_index in edge_indices:
        edge = guide.data.edges[edge_index]
        spline = curve.splines.new("POLY")
        spline.points.add(1)
        for point, vertex_index in zip(spline.points, edge.vertices):
            vertex = guide.data.vertices[vertex_index]
            co = vertex.co + vertex.normal * offset
            point.co = (co.x, co.y, co.z, 1.0)
    curve.materials.append(material)
    obj = bpy.data.objects.new(name, curve)
    obj.matrix_world = guide.matrix_world.copy()
    obj["agrt_visible_guide_lines"] = True
    obj["agrt_source_guide_object"] = guide.name
    ensure_collection().objects.link(obj)
    return obj


def prepare_quadremesher_guides(
    obj,
    output_dir,
    *,
    angle_deg=45.0,
    include_boundaries=True,
):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    guide = duplicate_for_guides(obj)
    mesh = guide.data
    mesh.update(calc_edges=True)

    neutral = ensure_material(NEUTRAL_MAT, (0.55, 0.58, 0.62, 1.0))
    preserve = ensure_material(PRESERVE_MAT, (1.0, 0.32, 0.18, 1.0))
    boundary = ensure_material(BOUNDARY_MAT, (0.2, 0.7, 1.0, 1.0))
    angle_line_mat = ensure_material(ANGLE_LINE_MAT, (1.0, 0.08, 0.02, 1.0))
    boundary_line_mat = ensure_material(BOUNDARY_LINE_MAT, (0.0, 0.45, 1.0, 1.0))
    mesh.materials.clear()
    mesh.materials.append(neutral)
    mesh.materials.append(preserve)
    mesh.materials.append(boundary)
    for polygon in mesh.polygons:
        polygon.material_index = 0

    face_map = edge_face_map(mesh)
    angle_threshold = math.radians(float(angle_deg))
    marked_by_angle = []
    marked_boundaries = []
    marked_nonmanifold = []

    normals = [polygon.normal.copy() for polygon in mesh.polygons]
    for edge in mesh.edges:
        faces = face_map.get(edge.index, [])
        if len(faces) == 2:
            angle = normals[faces[0]].angle(normals[faces[1]], 0.0)
            if angle >= angle_threshold:
                mark_edge(edge)
                marked_by_angle.append(edge.index)
                for face_index in faces:
                    mesh.polygons[face_index].material_index = 1
        elif len(faces) == 1 and include_boundaries:
            mark_edge(edge)
            marked_boundaries.append(edge.index)
            mesh.polygons[faces[0]].material_index = 2
        elif len(faces) > 2:
            mark_edge(edge)
            marked_nonmanifold.append(edge.index)
            for face_index in faces:
                mesh.polygons[face_index].material_index = 1

    mesh.update()
    guide.show_wire = True
    guide.show_in_front = True

    bevel_depth = max(max(float(value) for value in guide.dimensions) * 0.0025, 0.0005)
    line_offset = max(max(float(value) for value in guide.dimensions) * 0.01, 0.001)
    angle_lines = create_edge_line_object(
        guide,
        marked_by_angle + marked_nonmanifold,
        f"AGRT_GUIDE_LINES_{obj.name}",
        angle_line_mat,
        bevel_depth,
        line_offset,
    )
    boundary_lines = create_edge_line_object(
        guide,
        marked_boundaries,
        f"AGRT_BOUNDARY_LINES_{obj.name}",
        boundary_line_mat,
        bevel_depth,
        line_offset,
    )

    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "source_object": obj.name,
        "guide_object": guide.name,
        "angle_deg": float(angle_deg),
        "include_boundaries": bool(include_boundaries),
        "counts": {
            "candidate_angle_edges": len(marked_by_angle),
            "candidate_boundary_edges": len(marked_boundaries),
            "candidate_nonmanifold_edges": len(marked_nonmanifold),
            "guide_faces": len(mesh.polygons),
            "guide_edges": len(mesh.edges),
        },
        "manual_stage": {
            "edit_object": guide.name,
            "visible_line_objects": [
                line.name for line in (angle_lines, boundary_lines) if line is not None
            ],
            "intended_edits": [
                "Keep important orange/red turn faces and sharp/seam edges.",
                "Remove guide marks from noisy wrinkle chatter that should not constrain flow.",
                "Add seam/sharp marks on semantic boundaries such as cuffs, panel borders, folds, and hard transitions.",
                "Assign AGRT_Guide_Preserve_Candidate material to faces that QuadRemesher should respect as a guide region.",
            ],
            "next_step": "Run retopo on the guide object with QuadRemesher material and normal guidance enabled.",
        },
    }
    report_path = output_dir / "quadremesher_manual_guide_stage.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return guide, report
