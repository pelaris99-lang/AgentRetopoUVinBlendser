from __future__ import annotations

import json
import math
import heapq
import sys
import time
from datetime import datetime
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree

from .mesh_analysis import mesh_stats
from .retopo_runner import apply_scale_on_duplicate, duplicate_source, set_active


DEFAULT_QR_PARENT = (
    "C:/Users/Siyuan Ouyang/OneDrive/SoftWare/BlenderPlugin/"
    "QuadRemesher/EN_QuadRemesher_1.3.1_Win_CNUS_Addon"
)

ROLE_LABELS = {
    "remesh_guide": "重拓扑引导",
    "uv_seam": "UV 切线",
    "both": "重拓扑 + UV",
    "reject": "废弃",
}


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
        self.the_input_object = None

    def report(self, level, message):
        self.messages.append({"level": sorted(level), "message": str(message)})


def _operator_exists(idname):
    group_name, operator_name = idname.split(".", 1)
    group = getattr(bpy.ops, group_name, None)
    if group is None:
        return False
    operator = getattr(group, operator_name, None)
    if operator is None:
        return False
    try:
        operator.get_rna_type()
    except Exception:
        return False
    return True


def load_quadremesher(addon_parent=DEFAULT_QR_PARENT):
    addon_parent = str(Path(addon_parent))
    load_report = {
        "addon_parent": addon_parent,
        "mode": "already_registered" if _operator_exists("qremesher.remesh") else "manual_register",
        "register_errors": [],
        "has_scene_props": hasattr(bpy.context.scene, "qremesher"),
    }
    if addon_parent and addon_parent not in sys.path:
        sys.path.insert(0, addon_parent)

    try:
        import QuadRemesher
        if not _operator_exists("qremesher.remesh"):
            try:
                QuadRemesher.RGI()
            except Exception as exc:
                load_report["register_errors"].append(f"icons:{type(exc).__name__}: {exc}")
            try:
                QuadRemesher.RCL(QuadRemesher.CL)
            except Exception as exc:
                load_report["register_errors"].append(f"classes:{type(exc).__name__}: {exc}")
        if not hasattr(bpy.types.Scene, "qremesher"):
            bpy.types.Scene.qremesher = bpy.props.PointerProperty(type=QuadRemesher.QRSettingsPropertyGroup)
        try:
            QuadRemesher.INA("io_scene_fbx")
        except Exception as exc:
            load_report["register_errors"].append(f"enable_fbx:{type(exc).__name__}: {exc}")
        import QuadRemesher.qr_operators as qr_operators
    except Exception as exc:
        load_report["register_errors"].append(f"import:{type(exc).__name__}: {exc}")
        raise RuntimeError("无法加载 QuadRemesher。请检查插件路径。") from exc

    load_report["has_scene_props"] = hasattr(bpy.context.scene, "qremesher")
    load_report["operator_exists"] = _operator_exists("qremesher.remesh")
    return qr_operators, load_report


def configure_quadremesher(
    *,
    target_count,
    adaptive_size,
    use_materials,
    use_normals,
    autodetect_hard_edges,
):
    props = bpy.context.scene.qremesher
    values = {
        "target_count": int(target_count),
        "adaptive_size": float(adaptive_size),
        "adapt_quad_count": True,
        "use_vertex_color": False,
        "use_materials": bool(use_materials),
        "use_normals": bool(use_normals),
        "autodetect_hard_edges": bool(autodetect_hard_edges),
        "symmetry_x": False,
        "symmetry_y": False,
        "symmetry_z": False,
    }
    for key, value in values.items():
        if hasattr(props, key):
            setattr(props, key, value)
    return {key: getattr(props, key) for key in values if hasattr(props, key)}


def run_headless_quadremesher(qr_operators, context, timeout):
    op = HeadlessOperator()
    started = time.time()
    qr_operators.doRemeshing_Start(op, context)
    progress = []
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

    while time.time() - started < float(timeout):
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


def ensure_material(name, color):
    material = bpy.data.materials.get(name)
    if material is None:
        material = bpy.data.materials.new(name)
    material.diffuse_color = color
    return material


def material_index(mesh, name, color):
    material = ensure_material(name, color)
    for index, slot in enumerate(mesh.materials):
        if slot and slot.name == material.name:
            return index
    mesh.materials.append(material)
    return len(mesh.materials) - 1


def edge_face_map(mesh):
    mapping = {edge.index: [] for edge in mesh.edges}
    key_to_index = {tuple(sorted(edge.vertices)): edge.index for edge in mesh.edges}
    for polygon in mesh.polygons:
        for key in polygon.edge_keys:
            edge_index = key_to_index.get(tuple(sorted(key)))
            if edge_index is not None:
                mapping[edge_index].append(polygon.index)
    return mapping


def ensure_sharp_edge_attr(mesh):
    attr = mesh.attributes.get("sharp_edge")
    if attr is None:
        try:
            attr = mesh.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
        except TypeError:
            attr = mesh.attributes.new(name="sharp_edge", type="BOOLEAN", domain="EDGE")
    return attr


def set_edge_sharp(mesh, edge_index, value=True):
    edge = mesh.edges[edge_index]
    if hasattr(edge, "use_edge_sharp"):
        edge.use_edge_sharp = bool(value)
    attr = ensure_sharp_edge_attr(mesh)
    attr.data[edge_index].value = bool(value)


def mark_edge(mesh, face_map, edge_index, material_slot, *, sharp=True, seam=False):
    edge = mesh.edges[edge_index]
    if seam:
        edge.use_seam = True
    if sharp:
        set_edge_sharp(mesh, edge_index, True)
    for face_index in face_map.get(edge_index, []):
        mesh.polygons[face_index].material_index = material_slot


def shade_smooth_for_normal_guidance(obj):
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    obj.data.update()


def mark_angle_edges(obj, angle_deg, *, material_slot):
    mesh = obj.data
    mesh.update(calc_edges=True)
    face_map = edge_face_map(mesh)
    threshold = math.radians(float(angle_deg))
    normals = [polygon.normal.copy() for polygon in mesh.polygons]
    marked = []
    for edge in mesh.edges:
        faces = face_map.get(edge.index, [])
        if len(faces) == 2:
            angle = normals[faces[0]].angle(normals[faces[1]], 0.0)
            if angle >= threshold:
                mark_edge(mesh, face_map, edge.index, material_slot, sharp=True, seam=False)
                marked.append(edge.index)
        elif len(faces) != 2:
            mark_edge(mesh, face_map, edge.index, material_slot, sharp=True, seam=True)
            marked.append(edge.index)
    mesh.update()
    return {
        "angle_deg": float(angle_deg),
        "marked_edges": len(marked),
        "marked_edge_ratio": round(len(marked) / max(1, len(mesh.edges)), 6),
    }


def iter_curve_splines_world(curve_obj):
    if curve_obj.type != "CURVE":
        return []
    splines = []
    for spline in curve_obj.data.splines:
        points = []
        if spline.type == "BEZIER":
            for point in spline.bezier_points:
                points.append(curve_obj.matrix_world @ point.co)
        else:
            for point in spline.points:
                co = point.co
                points.append(curve_obj.matrix_world @ Vector((co.x, co.y, co.z)))
        if len(points) >= 2:
            splines.append({"points": points, "closed": bool(getattr(spline, "use_cyclic_u", False))})
    return splines


def collect_feature_curves():
    curves = []
    for obj in bpy.data.objects:
        if obj.type != "CURVE" or not obj.name.startswith("AGRT_CURVE_"):
            continue
        if not bool(obj.get("agrt_curve_role_user_set", False)):
            continue
        role = str(obj.get("agrt_curve_role", "remesh_guide"))
        if role == "reject":
            continue
        splines = iter_curve_splines_world(obj)
        if not splines:
            continue
        curves.append(
            {
                "name": obj.name,
                "role": role,
                "state": str(obj.get("agrt_curve_state", "")),
                "closed_candidate": bool(obj.get("agrt_curve_closed_candidate", False)),
                "splines": splines,
            }
        )
    return curves


def build_edge_midpoint_tree(obj):
    mesh = obj.data
    matrix = obj.matrix_world
    tree = KDTree(len(mesh.edges))
    for edge in mesh.edges:
        v0 = mesh.vertices[edge.vertices[0]].co
        v1 = mesh.vertices[edge.vertices[1]].co
        tree.insert(matrix @ ((v0 + v1) * 0.5), edge.index)
    tree.balance()
    return tree


def build_surface_graph(obj):
    mesh = obj.data
    mesh.update(calc_edges=True)
    matrix = obj.matrix_world
    vertices = [matrix @ vertex.co for vertex in mesh.vertices]
    vertex_tree = KDTree(len(vertices))
    for index, co in enumerate(vertices):
        vertex_tree.insert(co, index)
    vertex_tree.balance()

    adjacency = [[] for _ in vertices]
    edge_by_vertices = {}
    total_length = 0.0
    for edge in mesh.edges:
        v0, v1 = int(edge.vertices[0]), int(edge.vertices[1])
        length = max((vertices[v0] - vertices[v1]).length, 0.000001)
        adjacency[v0].append((v1, edge.index, length))
        adjacency[v1].append((v0, edge.index, length))
        edge_by_vertices[tuple(sorted((v0, v1)))] = edge.index
        total_length += length

    return {
        "vertices": vertices,
        "vertex_tree": vertex_tree,
        "adjacency": adjacency,
        "edge_by_vertices": edge_by_vertices,
        "avg_edge_length": total_length / max(1, len(mesh.edges)),
    }


def nearest_surface_vertex(obj, graph, world_point):
    try:
        local_point = obj.matrix_world.inverted() @ world_point
        found, _location, _normal, face_index = obj.closest_point_on_mesh(local_point)
        if found and face_index >= 0:
            polygon = obj.data.polygons[face_index]
            return min(
                polygon.vertices,
                key=lambda vertex_index: (graph["vertices"][vertex_index] - world_point).length,
            )
    except Exception:
        pass
    nearest = graph["vertex_tree"].find(world_point)
    if nearest:
        return int(nearest[1])
    return None


def _point_segment_distance(point, start, end):
    segment = end - start
    length_sq = segment.length_squared
    if length_sq <= 0.0:
        return (point - start).length
    t = max(0.0, min(1.0, (point - start).dot(segment) / length_sq))
    closest = start + segment * t
    return (point - closest).length


def solve_surface_vertex_path(graph, start_index, end_index, guide_start, guide_end, *, radius):
    if start_index is None or end_index is None:
        return [], {"success": False, "reason": "missing_projected_vertex", "visited": 0}
    if start_index == end_index:
        return [start_index], {"success": True, "visited": 1, "path_vertices": 1}

    vertices = graph["vertices"]
    adjacency = graph["adjacency"]
    avg_edge = max(float(graph["avg_edge_length"]), 0.000001)
    corridor = max(float(radius), avg_edge * 4.0)
    max_visited = max(2000, min(45000, len(vertices) * 2))
    best = {start_index: 0.0}
    previous = {}
    heap = [((vertices[start_index] - vertices[end_index]).length, 0.0, start_index)]
    visited = set()

    while heap and len(visited) < max_visited:
        _priority, cost, current = heapq.heappop(heap)
        if current in visited:
            continue
        visited.add(current)
        if current == end_index:
            path = [current]
            while path[-1] in previous:
                path.append(previous[path[-1]])
            path.reverse()
            return path, {
                "success": True,
                "visited": len(visited),
                "path_vertices": len(path),
                "corridor_radius": round(float(corridor), 6),
            }

        for neighbor, _edge_index, edge_length in adjacency[current]:
            if neighbor in visited:
                continue
            mid = (vertices[current] + vertices[neighbor]) * 0.5
            deviation = _point_segment_distance(mid, guide_start, guide_end)
            # Keep the path on the mesh while making large off-curve shortcuts expensive.
            deviation_penalty = ((deviation / corridor) ** 2) * avg_edge * 2.0
            next_cost = cost + edge_length + deviation_penalty
            if next_cost >= best.get(neighbor, float("inf")):
                continue
            best[neighbor] = next_cost
            previous[neighbor] = current
            heuristic = (vertices[neighbor] - vertices[end_index]).length
            heapq.heappush(heap, (next_cost + heuristic, next_cost, neighbor))

    return [], {
        "success": False,
        "reason": "search_exhausted",
        "visited": len(visited),
        "corridor_radius": round(float(corridor), 6),
    }


def _edges_from_vertex_path(graph, vertex_path):
    edges = []
    for start, end in zip(vertex_path, vertex_path[1:]):
        edge_index = graph["edge_by_vertices"].get(tuple(sorted((start, end))))
        if edge_index is not None:
            edges.append(edge_index)
    return edges


def _nearest_edges_for_segment(edge_tree, start, end, radius):
    distance = (end - start).length
    samples = max(1, min(12, math.ceil(distance / max(radius, 0.0001))))
    edges = set()
    for sample_index in range(samples + 1):
        point = start.lerp(end, sample_index / samples)
        found = edge_tree.find_range(point, radius)
        if not found:
            nearest = edge_tree.find(point)
            if nearest:
                found = [nearest]
        for _co, edge_index, _dist in found:
            edges.add(edge_index)
    return edges


def project_spline_to_surface_edges(obj, graph, edge_tree, points, *, closed, radius):
    if len(points) < 2:
        return set(), {
            "segments": 0,
            "surface_path_edges": 0,
            "fallback_edges": 0,
            "path_failures": 0,
            "projected_vertices": 0,
        }

    projected = [nearest_surface_vertex(obj, graph, point) for point in points]
    anchors = []
    for point, vertex_index in zip(points, projected):
        if vertex_index is None:
            continue
        if anchors and anchors[-1]["vertex"] == vertex_index:
            continue
        anchors.append({"point": point, "vertex": vertex_index})

    if len(anchors) < 2:
        fallback = set()
        for start, end in zip(points, points[1:]):
            fallback.update(_nearest_edges_for_segment(edge_tree, start, end, radius))
        return fallback, {
            "segments": max(0, len(points) - 1),
            "surface_path_edges": 0,
            "fallback_edges": len(fallback),
            "path_failures": 1 if fallback else 0,
            "projected_vertices": len({index for index in projected if index is not None}),
        }

    pairs = list(zip(range(len(anchors) - 1), range(1, len(anchors))))
    if closed and anchors[0]["vertex"] != anchors[-1]["vertex"]:
        pairs.append((len(anchors) - 1, 0))

    marked_edges = set()
    surface_edges = set()
    fallback_edges = set()
    failures = 0
    for start_i, end_i in pairs:
        start_vertex = anchors[start_i]["vertex"]
        end_vertex = anchors[end_i]["vertex"]
        guide_start = anchors[start_i]["point"]
        guide_end = anchors[end_i]["point"]
        vertex_path, path_report = solve_surface_vertex_path(
            graph,
            start_vertex,
            end_vertex,
            guide_start,
            guide_end,
            radius=radius,
        )
        segment_edges = _edges_from_vertex_path(graph, vertex_path)
        if segment_edges:
            surface_edges.update(segment_edges)
            marked_edges.update(segment_edges)
        else:
            failures += 1
            fallback = _nearest_edges_for_segment(edge_tree, guide_start, guide_end, radius)
            fallback_edges.update(fallback)
            marked_edges.update(fallback)

    return marked_edges, {
        "segments": len(pairs),
        "surface_path_edges": len(surface_edges),
        "fallback_edges": len(fallback_edges),
        "path_failures": failures,
        "projected_vertices": len({index for index in projected if index is not None}),
    }


def apply_feature_curves_to_mesh(obj, *, radius_ratio, use_uv_seams=True):
    curves = collect_feature_curves()
    mesh = obj.data
    if not curves:
        return {
            "enabled": True,
            "curve_count": 0,
            "marked_edges": 0,
            "curves": [],
            "note": "场景中还没有可用的 AGRT_CURVE_* 引导线。",
        }

    face_map = edge_face_map(mesh)
    remesh_slot = material_index(mesh, "AGRT_QR_RemeshGuide", (1.0, 0.24, 0.08, 1.0))
    seam_slot = material_index(mesh, "AGRT_QR_UVSeam", (0.05, 0.45, 1.0, 1.0))
    both_slot = material_index(mesh, "AGRT_QR_Both", (1.0, 0.8, 0.08, 1.0))
    edge_tree = build_edge_midpoint_tree(obj)
    surface_graph = build_surface_graph(obj)
    radius = max(max(float(value) for value in obj.dimensions) * float(radius_ratio), 0.0001)
    marked_edges = set()
    curve_reports = []

    for curve in curves:
        role = curve["role"]
        slot = both_slot if role == "both" else seam_slot if role == "uv_seam" else remesh_slot
        sharp = role in {"remesh_guide", "both"}
        seam = bool(use_uv_seams and role in {"uv_seam", "both"})
        curve_marked = set()
        point_count = 0
        segment_count = 0
        surface_path_edges = 0
        fallback_edges = 0
        path_failures = 0
        projected_vertices = 0
        for spline_data in curve["splines"]:
            points = spline_data["points"]
            closed = bool(spline_data.get("closed") or curve.get("closed_candidate"))
            point_count += len(points)
            spline_edges, spline_report = project_spline_to_surface_edges(
                obj,
                surface_graph,
                edge_tree,
                points,
                closed=closed,
                radius=radius,
            )
            segment_count += int(spline_report["segments"])
            surface_path_edges += int(spline_report["surface_path_edges"])
            fallback_edges += int(spline_report["fallback_edges"])
            path_failures += int(spline_report["path_failures"])
            projected_vertices += int(spline_report["projected_vertices"])
            for edge_index in spline_edges:
                mark_edge(mesh, face_map, edge_index, slot, sharp=sharp, seam=seam)
                curve_marked.add(edge_index)
                marked_edges.add(edge_index)
        curve_reports.append(
            {
                "name": curve["name"],
                "role": role,
                "role_label": ROLE_LABELS.get(role, role),
                "state": curve["state"],
                "projection_method": "surface_adjacency_path",
                "point_count": point_count,
                "segment_count": segment_count,
                "projected_vertices": projected_vertices,
                "surface_path_edges": surface_path_edges,
                "fallback_edges": fallback_edges,
                "path_failures": path_failures,
                "marked_edges": len(curve_marked),
            }
        )

    mesh.update()
    return {
        "enabled": True,
        "radius_ratio": float(radius_ratio),
        "radius_world": radius,
        "projection_method": "surface_adjacency_path",
        "average_surface_edge_length": round(float(surface_graph["avg_edge_length"]), 6),
        "curve_count": len(curves),
        "marked_edges": len(marked_edges),
        "marked_edge_ratio": round(len(marked_edges) / max(1, len(mesh.edges)), 6),
        "curves": curve_reports,
    }


def run_guided_quadremesher(
    source_obj,
    output_dir,
    *,
    addon_parent=DEFAULT_QR_PARENT,
    target_count=20000,
    adaptive_size=70.0,
    guide_angle_deg=45.0,
    apply_curves=True,
    curve_radius_ratio=0.006,
    use_materials=True,
    use_normals=True,
    autodetect_hard_edges=True,
    timeout=240.0,
):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    qr_operators, load_report = load_quadremesher(addon_parent)

    working = duplicate_source(source_obj, suffix="_AGRT_QR_INPUT")
    working.name = f"AGRT_QR_INPUT_{source_obj.name}"
    working.data.name = f"{source_obj.data.name}_AGRT_QR_INPUT"
    working["agrt_source_object"] = source_obj.name
    working["agrt_remesh_stage"] = "quadremesher_input"
    preflight = []
    applied = apply_scale_on_duplicate(working)
    if applied:
        preflight.append(applied)
    if use_normals:
        shade_smooth_for_normal_guidance(working)
        preflight.append("shade_smooth_for_normal_guidance")

    angle_slot = material_index(working.data, "AGRT_QR_AngleGuide", (1.0, 0.12, 0.02, 1.0))
    angle_guidance = mark_angle_edges(working, guide_angle_deg, material_slot=angle_slot)
    curve_guidance = (
        apply_feature_curves_to_mesh(
            working,
            radius_ratio=float(curve_radius_ratio),
            use_uv_seams=True,
        )
        if apply_curves
        else {"enabled": False, "curve_count": 0, "marked_edges": 0, "curves": []}
    )

    settings = configure_quadremesher(
        target_count=target_count,
        adaptive_size=adaptive_size,
        use_materials=use_materials,
        use_normals=use_normals,
        autodetect_hard_edges=autodetect_hard_edges,
    )

    before_objects = set(bpy.data.objects.keys())
    set_active(working)
    run = run_headless_quadremesher(qr_operators, bpy.context, timeout)
    after_objects = set(bpy.data.objects.keys())
    new_names = sorted(after_objects - before_objects)
    result_obj = bpy.context.object if run.get("success") and bpy.context.object else None
    if result_obj is not None and result_obj.name == working.name:
        result_obj = None
    if result_obj is None and new_names:
        result_obj = bpy.data.objects.get(new_names[-1])

    result_stats = None
    if result_obj is not None:
        result_obj.name = f"AGRT_QR_RESULT_{source_obj.name}"
        result_obj["agrt_source_object"] = source_obj.name
        result_obj["agrt_remesh_stage"] = "quadremesher_result"
        result_stats = mesh_stats(result_obj, detailed=False)

    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "blend": bpy.data.filepath,
        "source_object": source_obj.name,
        "working_object": working.name,
        "result_object": result_obj.name if result_obj else None,
        "load": load_report,
        "preflight": preflight,
        "source_stats": mesh_stats(source_obj, detailed=False),
        "working_stats": mesh_stats(working, detailed=False),
        "result_stats": result_stats,
        "angle_guidance": angle_guidance,
        "curve_guidance": curve_guidance,
        "settings": settings,
        "run": run,
    }
    report_path = output_dir / "guided_quadremesher_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report, working, result_obj
