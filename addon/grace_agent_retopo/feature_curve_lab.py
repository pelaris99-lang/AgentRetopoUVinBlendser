from __future__ import annotations

import json
import math
from collections import defaultdict, deque
from datetime import datetime
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree


LAB_COLLECTION = "AGRT Feature Curve Lab"
HIGH_POINT_MAT = "AGRT_Feature_HighCloud"
LOW_POINT_MAT = "AGRT_Feature_LowCloud"
PERSIST_POINT_MAT = "AGRT_Feature_PersistentCloud"
CURVE_MAT = "AGRT_Feature_Curve_Both"
HEAD_MAT = "AGRT_Feature_GuideHead"


def ensure_collection(name=LAB_COLLECTION):
    collection = bpy.data.collections.get(name)
    if collection is None:
        collection = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(collection)
    return collection


def ensure_material(name, color, emission_strength=0.8):
    material = bpy.data.materials.get(name)
    if material is None:
        material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = color
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = color
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.46
    return material


def _vector_to_list(vector):
    return [round(float(vector.x), 8), round(float(vector.y), 8), round(float(vector.z), 8)]


def store_feature_points(obj, points, text_name):
    payload = [
        {
            "co": _vector_to_list(point["co"]),
            "score": round(float(point.get("score", 0.0)), 6),
            "type": str(point.get("type", "unknown")),
        }
        for point in points
    ]
    text = bpy.data.texts.get(text_name)
    if text is None:
        text = bpy.data.texts.new(text_name)
    text.clear()
    text.write(json.dumps(payload, ensure_ascii=False))
    obj["agrt_feature_points_text"] = text.name
    obj["agrt_feature_points_count"] = len(payload)


def load_feature_points_from_text(text_name):
    text = bpy.data.texts.get(text_name)
    if text is None:
        return []
    try:
        raw = json.loads(text.as_string())
    except json.JSONDecodeError:
        return []
    points = []
    for item in raw:
        co = item.get("co")
        if not isinstance(co, list) or len(co) != 3:
            continue
        points.append(
            {
                "co": Vector((float(co[0]), float(co[1]), float(co[2]))),
                "score": float(item.get("score", 0.0)),
                "type": str(item.get("type", "unknown")),
            }
        )
    return points


def edge_face_map(mesh):
    mapping = {edge.index: [] for edge in mesh.edges}
    key_to_index = {tuple(sorted(edge.vertices)): edge.index for edge in mesh.edges}
    for polygon in mesh.polygons:
        for key in polygon.edge_keys:
            edge_index = key_to_index.get(tuple(sorted(key)))
            if edge_index is not None:
                mapping[edge_index].append(polygon.index)
    return mapping


def object_bounds(obj):
    points = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    min_v = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    max_v = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    return min_v, max_v, (max_v - min_v).length


def _world_normal(obj, normal):
    matrix = obj.matrix_world.to_3x3()
    result = matrix @ normal
    if result.length == 0:
        return Vector((0, 0, 1))
    return result.normalized()


def sample_feature_points(obj, *, angle_deg=40.0, include_boundaries=True):
    mesh = obj.data
    mesh.update(calc_edges=True)
    face_map = edge_face_map(mesh)
    angle_threshold = math.radians(float(angle_deg))
    world = obj.matrix_world
    points = []
    counts = {"angle": 0, "boundary": 0, "nonmanifold": 0}

    for edge in mesh.edges:
        faces = face_map.get(edge.index, [])
        feature_type = None
        angle = 0.0
        score = 0.0
        if len(faces) == 2:
            n0 = mesh.polygons[faces[0]].normal
            n1 = mesh.polygons[faces[1]].normal
            angle = n0.angle(n1, 0.0)
            if angle >= angle_threshold:
                feature_type = "angle"
                score = min(1.0, angle / math.pi)
        elif len(faces) == 1 and include_boundaries:
            feature_type = "boundary"
            score = 0.85
        elif len(faces) > 2:
            feature_type = "nonmanifold"
            score = 1.0

        if feature_type is None:
            continue

        v0 = mesh.vertices[edge.vertices[0]]
        v1 = mesh.vertices[edge.vertices[1]]
        co = world @ ((v0.co + v1.co) * 0.5)
        normal = Vector((0, 0, 1))
        if faces:
            normal = Vector((0, 0, 0))
            for face_index in faces:
                normal += _world_normal(obj, mesh.polygons[face_index].normal)
            if normal.length == 0:
                normal = _world_normal(obj, v0.normal + v1.normal)
            else:
                normal.normalize()

        counts[feature_type] += 1
        points.append(
            {
                "edge_index": edge.index,
                "vertices": tuple(edge.vertices),
                "co": co,
                "normal": normal,
                "type": feature_type,
                "angle_deg": math.degrees(angle),
                "score": float(score),
                "edge_length": float((world @ v0.co - world @ v1.co).length),
            }
        )

    points.sort(key=lambda item: (item["score"], item["edge_length"]), reverse=True)
    return {"object": obj.name, "angle_deg": float(angle_deg), "counts": counts, "points": points}


def build_low_proxy(obj, *, ratio=0.04):
    mesh_copy = obj.data.copy()
    proxy = obj.copy()
    proxy.data = mesh_copy
    proxy.name = f"AGRT_LOW_PROXY_{obj.name}"
    ensure_collection().objects.link(proxy)
    bpy.context.view_layer.objects.active = proxy
    proxy.select_set(True)
    modifier = proxy.modifiers.new("AGRT low-frequency decimate proxy", "DECIMATE")
    modifier.ratio = float(max(0.005, min(1.0, ratio)))
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    proxy["agrt_low_frequency_proxy"] = True
    proxy.hide_viewport = True
    proxy.hide_render = True
    return proxy


def match_persistent_points(high_points, low_points, *, radius):
    if not high_points or not low_points:
        return []

    tree = KDTree(len(high_points))
    for index, point in enumerate(high_points):
        tree.insert(point["co"], index)
    tree.balance()

    persistent = []
    for low in low_points:
        high_co, high_index, distance = tree.find(low["co"])
        if high_index is None or distance > radius:
            continue
        high = high_points[high_index]
        blended = high["co"] * 0.72 + low["co"] * 0.28
        persistent.append(
            {
                "co": blended,
                "low_co": low["co"],
                "high_co": high["co"],
                "normal": high["normal"],
                "distance": float(distance),
                "score": float((high["score"] + low["score"]) * 0.5),
                "type": low["type"],
                "low_edge_index": low["edge_index"],
                "low_vertices": low["vertices"],
                "high_edge_index": high["edge_index"],
            }
        )
    return persistent


def _component_edges(edges_by_vertex, edge_vertices):
    remaining = set(edge_vertices)
    components = []
    while remaining:
        start_edge = next(iter(remaining))
        queue = deque([start_edge])
        remaining.remove(start_edge)
        component = []
        while queue:
            edge_index = queue.popleft()
            component.append(edge_index)
            for vertex_index in edge_vertices[edge_index]:
                for neighbor_edge in edges_by_vertex[vertex_index]:
                    if neighbor_edge in remaining:
                        remaining.remove(neighbor_edge)
                        queue.append(neighbor_edge)
        components.append(component)
    return components


def _walk_component(component_edges, edge_vertices, point_by_edge):
    adjacency = defaultdict(list)
    for edge_index in component_edges:
        v0, v1 = edge_vertices[edge_index]
        adjacency[v0].append((edge_index, v1))
        adjacency[v1].append((edge_index, v0))

    endpoints = [vertex for vertex, neighbors in adjacency.items() if len(neighbors) == 1]
    start = endpoints[0] if endpoints else next(iter(adjacency))
    visited = set()
    current = start
    coords = []
    edge_order = []

    while True:
        candidates = [
            (edge_index, next_vertex)
            for edge_index, next_vertex in adjacency[current]
            if edge_index not in visited
        ]
        if not candidates:
            break
        candidates.sort(key=lambda item: point_by_edge[item[0]]["score"], reverse=True)
        edge_index, next_vertex = candidates[0]
        visited.add(edge_index)
        edge_order.append(edge_index)
        coords.append(point_by_edge[edge_index]["co"])
        current = next_vertex

    return coords, edge_order, not endpoints


def smooth_path(coords, *, iterations=2, closed=False):
    if len(coords) < 3:
        return coords
    smoothed = [Vector(co) for co in coords]
    for _ in range(iterations):
        next_coords = []
        count = len(smoothed)
        limit = count if closed else count - 1
        if not closed:
            next_coords.append(smoothed[0])
        for index in range(limit):
            p0 = smoothed[index]
            p1 = smoothed[(index + 1) % count]
            next_coords.append(p0 * 0.75 + p1 * 0.25)
            next_coords.append(p0 * 0.25 + p1 * 0.75)
        if not closed:
            next_coords.append(smoothed[-1])
        smoothed = next_coords
    return smoothed


def trace_persistent_curves(low_obj, persistent_points, *, min_edges=6, min_length=0.0, max_curves=12):
    if not persistent_points:
        return []

    point_by_edge = {point["low_edge_index"]: point for point in persistent_points}
    edge_vertices = {point["low_edge_index"]: tuple(point["low_vertices"]) for point in persistent_points}
    edges_by_vertex = defaultdict(list)
    for edge_index, vertices in edge_vertices.items():
        for vertex_index in vertices:
            edges_by_vertex[vertex_index].append(edge_index)

    components = _component_edges(edges_by_vertex, edge_vertices)
    paths = []
    for component in components:
        if len(component) < min_edges:
            continue
        coords, edge_order, maybe_closed = _walk_component(component, edge_vertices, point_by_edge)
        if len(edge_order) < min_edges:
            continue
        closed = maybe_closed
        smoothed = smooth_path(coords, iterations=2, closed=closed)
        path_length = sum((smoothed[i] - smoothed[i - 1]).length for i in range(1, len(smoothed)))
        if path_length < min_length:
            continue
        paths.append(
            {
                "coords": smoothed,
                "edge_indices": edge_order,
                "source_edge_count": len(component),
                "path_edge_count": len(edge_order),
                "closed": bool(closed),
                "length": float(path_length),
                "role": "both" if closed else "remesh_guide",
            }
        )

    paths.sort(key=lambda item: (item["length"], item["source_edge_count"]), reverse=True)
    return paths[: int(max_curves)]


def _pick_visual_points(points, max_points):
    if len(points) <= max_points:
        return points
    by_score = sorted(points, key=lambda item: item.get("score", 0.0), reverse=True)
    return by_score[:max_points]


def create_point_cross_object(name, points, material, *, size, max_points=700):
    points = _pick_visual_points(points, max_points)
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 1
    curve.bevel_depth = max(size * 0.055, 0.00005)
    curve.bevel_resolution = 0
    axes = (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)))
    for point in points:
        co = point["co"]
        for axis in axes:
            spline = curve.splines.new("POLY")
            spline.points.add(1)
            start = co - axis * size
            end = co + axis * size
            spline.points[0].co = (start.x, start.y, start.z, 1.0)
            spline.points[1].co = (end.x, end.y, end.z, 1.0)
    curve.materials.append(material)
    obj = bpy.data.objects.new(name, curve)
    obj["agrt_feature_cloud"] = True
    obj["agrt_visualized_points"] = len(points)
    ensure_collection().objects.link(obj)
    return obj


def load_feature_points_from_cloud(obj):
    text_name = obj.get("agrt_feature_points_text")
    if text_name:
        points = load_feature_points_from_text(text_name)
        if points:
            return points

    if obj.type != "CURVE":
        return []
    centers = []
    splines = list(obj.data.splines)
    for index in range(0, len(splines), 3):
        group = splines[index : index + 3]
        if not group:
            continue
        samples = []
        for spline in group:
            if len(spline.points) < 2:
                continue
            p0 = obj.matrix_world @ Vector(spline.points[0].co[:3])
            p1 = obj.matrix_world @ Vector(spline.points[1].co[:3])
            samples.append((p0 + p1) * 0.5)
        if samples:
            center = Vector((0, 0, 0))
            for sample in samples:
                center += sample
            center /= len(samples)
            centers.append({"co": center, "score": 0.5, "type": "visual_cloud"})
    return centers


def find_persistent_cloud():
    candidates = [
        obj
        for obj in bpy.data.objects
        if obj.get("agrt_feature_cloud") and obj.name.startswith("AGRT_PERSISTENT_FEATURE_CLOUD")
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda obj: int(obj.get("agrt_feature_points_count", obj.get("agrt_visualized_points", 0))))


def _poly_spline(curve_obj):
    if curve_obj.type != "CURVE":
        return None
    for spline in curve_obj.data.splines:
        if spline.type == "POLY":
            return spline
    return None


def curve_world_points(curve_obj):
    spline = _poly_spline(curve_obj)
    if spline is None:
        return []
    return [curve_obj.matrix_world @ Vector(point.co[:3]) for point in spline.points]


def append_world_points_to_curve(curve_obj, world_points):
    if not world_points:
        return 0
    spline = _poly_spline(curve_obj)
    if spline is None:
        return 0
    before = len(spline.points)
    spline.points.add(len(world_points))
    inv = curve_obj.matrix_world.inverted()
    for point, world_point in zip(spline.points[before:], world_points):
        local = inv @ world_point
        point.co = (local.x, local.y, local.z, 1.0)
    curve_obj.data.update_tag()
    return len(world_points)


def _head_world_location(head_obj):
    if head_obj is None:
        return None
    return head_obj.matrix_world.translation.copy()


def replace_curve_world_points(curve_obj, world_points):
    curve = curve_obj.data
    for spline in list(curve.splines):
        curve.splines.remove(spline)
    if not world_points:
        return 0
    spline = curve.splines.new("POLY")
    spline.points.add(len(world_points) - 1)
    inv = curve_obj.matrix_world.inverted()
    for point, world_point in zip(spline.points, world_points):
        local = inv @ world_point
        point.co = (local.x, local.y, local.z, 1.0)
    curve.update_tag()
    return len(world_points)


def pin_guide_head_as_next_point(curve_obj, head_obj):
    points = curve_world_points(curve_obj)
    if len(points) < 1:
        raise ValueError("Selected curve needs at least one point")
    head_location = _head_world_location(head_obj)
    if head_location is None:
        raise ValueError("Selected curve has no orange guide head")

    diagonal = _bounds_diagonal([*points, head_location])
    close_radius = max(diagonal * 0.0015, 0.00001)
    distance = (head_location - points[-1]).length
    appended = 0
    if distance > close_radius:
        appended = append_world_points_to_curve(curve_obj, [head_location])

    curve_obj["agrt_curve_state"] = "pinned_next" if appended else "needs_review"
    curve_obj["agrt_head_forced_next_target"] = True
    curve_obj["agrt_last_before_count"] = len(points)
    curve_obj["agrt_last_before_head"] = json.dumps(_vector_to_list(head_location))
    curve_obj["agrt_last_appended_points"] = appended
    curve_obj["agrt_can_undo_segment"] = appended > 0
    if head_obj is not None:
        head_obj.location = head_location
        head_obj["agrt_curve_state"] = curve_obj["agrt_curve_state"]
        head_obj["agrt_head_forced_next_target"] = True
        emphasize_guide_head(head_obj)

    return {
        "curve": curve_obj.name,
        "head": head_obj.name if head_obj else None,
        "forced_head_target": True,
        "appended_points": appended,
        "distance_from_previous_end": round(float(distance), 6),
        "state": curve_obj.get("agrt_curve_state"),
        "new_head_position": _vector_to_list(head_location),
    }


def complete_curve(curve_obj, head_obj=None, *, close=False):
    spline = _poly_spline(curve_obj)
    if spline is None or len(spline.points) < 2:
        raise ValueError("Selected curve needs at least two points")

    points = curve_world_points(curve_obj)
    spline.use_cyclic_u = bool(close)
    curve_obj.data.update_tag()
    curve_obj["agrt_curve_finished"] = True
    curve_obj["agrt_curve_closed_user"] = bool(close)
    curve_obj["agrt_curve_closed_candidate"] = bool(close or curve_obj.get("agrt_curve_closed_candidate", False))
    curve_obj["agrt_curve_state"] = "finished_closed" if close else "finished_open"
    curve_obj["agrt_can_undo_segment"] = False
    curve_obj["agrt_head_forced_next_target"] = False

    if head_obj is not None:
        head_obj["agrt_curve_state"] = curve_obj["agrt_curve_state"]
        head_obj["agrt_curve_finished"] = True
        head_obj["agrt_head_forced_next_target"] = False
        head_obj.hide_render = True
        emphasize_guide_head(head_obj)

    return {
        "curve": curve_obj.name,
        "head": head_obj.name if head_obj else None,
        "action": "close" if close else "finish",
        "point_count": len(points),
        "closed": bool(close),
        "state": curve_obj.get("agrt_curve_state"),
    }


def find_feature_curve_and_head(context):
    active = context.object
    selected = list(context.selected_objects)

    curve = None
    if active and active.get("agrt_feature_curve"):
        curve = active
    if curve is None and active and active.get("agrt_guide_head"):
        parent = active.get("agrt_parent_curve")
        curve = bpy.data.objects.get(parent) if parent else None
    if curve is None:
        curve = next((obj for obj in selected if obj.get("agrt_feature_curve")), None)

    if curve is None:
        return None, None

    head = next(
        (
            obj
            for obj in selected
            if obj.get("agrt_guide_head") and obj.get("agrt_parent_curve") == curve.name
        ),
        None,
    )
    if head is None:
        head = next(
            (
                obj
                for obj in bpy.data.objects
                if obj.get("agrt_guide_head") and obj.get("agrt_parent_curve") == curve.name
            ),
            None,
        )
    return curve, head


def find_first_curve_and_head():
    curves = sorted(
        [obj for obj in bpy.data.objects if obj.get("agrt_feature_curve")],
        key=lambda obj: obj.name,
    )
    for curve in curves:
        head = next(
            (
                obj
                for obj in bpy.data.objects
                if obj.get("agrt_guide_head") and obj.get("agrt_parent_curve") == curve.name
            ),
            None,
        )
        if head is not None:
            return curve, head
    return None, None


def emphasize_guide_head(head_obj):
    if head_obj is None:
        return
    head_obj.show_in_front = True
    head_obj.show_name = True
    head_obj.hide_viewport = False
    head_obj.hide_render = False
    max_scale = max(float(value) for value in head_obj.scale)
    if max_scale < 1.8:
        head_obj.scale = (1.8, 1.8, 1.8)


def _bounds_diagonal(points):
    if not points:
        return 1.0
    min_v = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    max_v = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    return max((max_v - min_v).length, 0.0001)


def _nearest_existing_distance(point, existing_points):
    if not existing_points:
        return 999999.0
    return min((point - existing).length for existing in existing_points)


def grow_curve_segment(curve_obj, head_obj, persistent_points, *, search_radius_ratio=0.03, max_steps=5):
    curve_points = curve_world_points(curve_obj)
    if len(curve_points) < 2:
        raise ValueError("Selected curve needs at least two points")
    if not persistent_points:
        raise ValueError("No persistent feature points found")

    cloud_points = [point["co"] for point in persistent_points]
    diagonal = _bounds_diagonal([*cloud_points, *curve_points])
    search_radius = max(diagonal * float(search_radius_ratio), diagonal * 0.004)
    close_radius = max(search_radius * 0.18, diagonal * 0.001)
    head_location = _head_world_location(head_obj) if head_obj else curve_points[-1].copy()
    before_count = len(curve_points)
    before_head = head_location.copy()
    appended = []
    manual_correction_added = False
    forced_head_target = False

    if (head_location - curve_points[-1]).length > close_radius:
        appended.append(head_location)
        curve_points.append(head_location)
        manual_correction_added = True
        forced_head_target = True

    current = curve_points[-1]
    previous = curve_points[-2]
    tangent = current - previous
    if tangent.length == 0:
        tangent = Vector((0, 0, 1))
    else:
        tangent.normalize()

    used_points = list(curve_points)
    growth_scores = []
    grown_points = []
    for _ in range(int(max_steps)):
        candidates = []
        for point in persistent_points:
            co = point["co"]
            distance = (co - current).length
            if distance <= close_radius or distance > search_radius:
                continue
            if _nearest_existing_distance(co, used_points) < close_radius:
                continue
            direction = co - current
            if direction.length == 0:
                continue
            direction.normalize()
            alignment = direction.dot(tangent)
            if alignment < -0.2:
                continue
            distance_score = 1.0 - min(distance / search_radius, 1.0)
            score = distance_score * 0.45 + max(alignment, 0.0) * 0.42 + float(point.get("score", 0.0)) * 0.13
            candidates.append((score, alignment, distance, co, point))

        if not candidates:
            break

        candidates.sort(key=lambda item: item[0], reverse=True)
        score, alignment, distance, next_point, source_point = candidates[0]
        grown_points.append(next_point)
        used_points.append(next_point)
        growth_scores.append(float(score))
        new_tangent = next_point - current
        if new_tangent.length > 0:
            new_tangent.normalize()
            tangent = (tangent * 0.45 + new_tangent * 0.55).normalized()
        current = next_point

    appended.extend(grown_points)
    append_world_points_to_curve(curve_obj, appended)

    if head_obj and appended:
        head_obj.location = appended[-1]
        head_obj["agrt_curve_state"] = "needs_review"
        head_obj["agrt_last_growth_steps"] = len(grown_points)

    confidence = sum(growth_scores) / len(growth_scores) if growth_scores else 0.0
    curve_obj["agrt_curve_state"] = "needs_review" if grown_points else "needs_correction"
    curve_obj["agrt_last_growth_confidence"] = round(confidence, 6)
    curve_obj["agrt_last_growth_steps"] = len(grown_points)
    curve_obj["agrt_manual_correction_added"] = manual_correction_added
    curve_obj["agrt_head_forced_next_target"] = forced_head_target
    curve_obj["agrt_last_before_count"] = before_count
    curve_obj["agrt_last_before_head"] = json.dumps(_vector_to_list(before_head))
    curve_obj["agrt_last_appended_points"] = len(appended)
    curve_obj["agrt_can_undo_segment"] = len(appended) > 0

    return {
        "curve": curve_obj.name,
        "head": head_obj.name if head_obj else None,
        "search_radius": float(search_radius),
        "close_radius": float(close_radius),
        "manual_correction_added": bool(manual_correction_added),
        "forced_head_target": bool(forced_head_target),
        "grown_points": len(grown_points),
        "appended_points": len(appended),
        "confidence": round(float(confidence), 6),
        "state": curve_obj.get("agrt_curve_state"),
        "new_head_position": _vector_to_list(head_obj.location if head_obj else current),
    }


def undo_last_curve_segment(curve_obj, head_obj):
    before_count = int(curve_obj.get("agrt_last_before_count", 0))
    appended = int(curve_obj.get("agrt_last_appended_points", 0))
    if before_count <= 1 or appended <= 0:
        raise ValueError("No growth segment to undo")

    points = curve_world_points(curve_obj)
    if len(points) <= before_count:
        raise ValueError("The curve does not contain an undoable growth segment")

    replace_curve_world_points(curve_obj, points[:before_count])
    before_head_text = curve_obj.get("agrt_last_before_head", "")
    if head_obj is not None and before_head_text:
        try:
            before_head = json.loads(before_head_text)
            if isinstance(before_head, list) and len(before_head) == 3:
                head_obj.location = Vector((float(before_head[0]), float(before_head[1]), float(before_head[2])))
        except json.JSONDecodeError:
            pass

    curve_obj["agrt_curve_state"] = "needs_review"
    curve_obj["agrt_last_growth_steps"] = 0
    curve_obj["agrt_last_growth_confidence"] = 0.0
    curve_obj["agrt_last_appended_points"] = 0
    curve_obj["agrt_can_undo_segment"] = False
    if head_obj is not None:
        head_obj["agrt_curve_state"] = "needs_review"
        emphasize_guide_head(head_obj)

    return {
        "curve": curve_obj.name,
        "head": head_obj.name if head_obj else None,
        "removed_points": appended,
        "remaining_points": before_count,
        "state": curve_obj.get("agrt_curve_state"),
    }


def create_curve_objects(paths, material, head_material, *, bevel_depth, head_size, center, visual_offset):
    collection = ensure_collection()
    objects = []
    for index, path in enumerate(paths, start=1):
        name = f"AGRT_CURVE_{index:03d}_{path['role'].upper()}"
        curve = bpy.data.curves.new(name, type="CURVE")
        curve.dimensions = "3D"
        curve.resolution_u = 3
        curve.bevel_depth = bevel_depth
        curve.bevel_resolution = 2
        spline = curve.splines.new("POLY")
        spline.points.add(len(path["coords"]) - 1)
        for point, co in zip(spline.points, path["coords"]):
            direction = co - center
            if direction.length == 0:
                direction = Vector((0, 0, 1))
            else:
                direction.normalize()
            display_co = co + direction * visual_offset
            point.co = (display_co.x, display_co.y, display_co.z, 1.0)
        curve.materials.append(material)
        obj = bpy.data.objects.new(name, curve)
        obj["agrt_feature_curve"] = True
        obj["agrt_curve_role"] = path["role"]
        obj["agrt_curve_role_user_set"] = False
        obj["agrt_curve_state"] = "seeded"
        obj["agrt_curve_closed_candidate"] = path["closed"]
        obj["agrt_curve_source_edges"] = path["source_edge_count"]
        obj["agrt_curve_visual_offset"] = float(visual_offset)
        collection.objects.link(obj)
        objects.append(obj)

        end_direction = path["coords"][-1] - center
        if end_direction.length == 0:
            end_direction = Vector((0, 0, 1))
        else:
            end_direction.normalize()
        end = path["coords"][-1] + end_direction * visual_offset
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6, radius=head_size, location=end)
        head = bpy.context.object
        head.name = f"AGRT_GUIDE_HEAD_{index:03d}"
        head.data.name = f"{head.name}_mesh"
        head.data.materials.append(head_material)
        head["agrt_guide_head"] = True
        head["agrt_parent_curve"] = obj.name
        head["agrt_curve_state"] = "needs_review"
        head["agrt_manual_next_step"] = "移动这个橙色头，告诉插件下一段应该往哪里走。"
        emphasize_guide_head(head)
        if head.name not in collection.objects:
            collection.objects.link(head)
        objects.append(head)
    return objects


def build_feature_curve_lab(
    source_obj,
    output_dir,
    *,
    low_obj=None,
    high_angle_deg=35.0,
    low_angle_deg=42.0,
    persistence_radius_ratio=0.018,
    low_proxy_ratio=0.04,
    max_curves=12,
    max_visual_points=700,
    create_curves=True,
):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    min_v, max_v, diagonal = object_bounds(source_obj)
    center = (min_v + max_v) * 0.5
    radius = max(diagonal * float(persistence_radius_ratio), 0.0001)
    created_low_proxy = False
    if low_obj is None:
        low_obj = build_low_proxy(source_obj, ratio=low_proxy_ratio)
        created_low_proxy = True

    high = sample_feature_points(source_obj, angle_deg=high_angle_deg, include_boundaries=True)
    low = sample_feature_points(low_obj, angle_deg=low_angle_deg, include_boundaries=True)
    persistent = match_persistent_points(high["points"], low["points"], radius=radius)
    paths = []
    if create_curves:
        paths = trace_persistent_curves(
            low_obj,
            persistent,
            min_length=diagonal * 0.012,
            max_curves=max_curves,
        )

    high_mat = ensure_material(HIGH_POINT_MAT, (1.0, 0.18, 0.38, 1.0), 1.2)
    low_mat = ensure_material(LOW_POINT_MAT, (0.12, 0.45, 1.0, 1.0), 1.0)
    persist_mat = ensure_material(PERSIST_POINT_MAT, (0.2, 1.0, 0.42, 1.0), 1.4)
    curve_mat = ensure_material(CURVE_MAT, (1.0, 0.86, 0.16, 1.0), 1.8)
    head_mat = ensure_material(HEAD_MAT, (1.0, 0.56, 0.1, 1.0), 1.4)

    point_size = max(diagonal * 0.0025, 0.0005)
    line_width = max(diagonal * 0.0024, 0.0005)
    head_size = max(diagonal * 0.0042, 0.0008)
    visual_offset = max(diagonal * 0.006, 0.0008)

    high_cloud = create_point_cross_object(
        f"AGRT_HIGH_FEATURE_CLOUD_{source_obj.name}",
        high["points"],
        high_mat,
        size=point_size,
        max_points=max_visual_points,
    )
    low_cloud = create_point_cross_object(
        f"AGRT_LOW_FEATURE_CLOUD_{low_obj.name}",
        low["points"],
        low_mat,
        size=point_size * 1.15,
        max_points=max_visual_points,
    )
    persistent_cloud = create_point_cross_object(
        f"AGRT_PERSISTENT_FEATURE_CLOUD_{source_obj.name}",
        persistent,
        persist_mat,
        size=point_size * 1.35,
        max_points=max_visual_points,
    )
    store_feature_points(high_cloud, _pick_visual_points(high["points"], max_visual_points), f"AGRT_HIGH_FEATURE_POINTS_{source_obj.name}")
    store_feature_points(low_cloud, _pick_visual_points(low["points"], max_visual_points), f"AGRT_LOW_FEATURE_POINTS_{low_obj.name}")
    store_feature_points(persistent_cloud, _pick_visual_points(persistent, max_visual_points), f"AGRT_PERSISTENT_FEATURE_POINTS_{source_obj.name}")
    objects = [high_cloud, low_cloud, persistent_cloud]
    if create_curves:
        objects.extend(
            create_curve_objects(
                paths,
                curve_mat,
                head_mat,
                bevel_depth=line_width,
                head_size=head_size,
                center=center,
                visual_offset=visual_offset,
            )
        )

    for obj in objects:
        obj.show_in_front = True

    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "source_object": source_obj.name,
        "low_object": low_obj.name,
        "low_proxy_created": created_low_proxy,
        "high_angle_deg": float(high_angle_deg),
        "low_angle_deg": float(low_angle_deg),
        "persistence_radius": float(radius),
        "persistence_radius_ratio": float(persistence_radius_ratio),
        "counts": {
            "high_feature_points": len(high["points"]),
            "low_feature_points": len(low["points"]),
            "persistent_points": len(persistent),
            "candidate_curves": len(paths),
        },
        "stage": "cloud_sampling_and_curve_proposal" if create_curves else "cloud_sampling_only",
        "filters": {
            "min_curve_length": float(diagonal * 0.012),
            "preview_curve_offset": float(visual_offset),
        },
        "feature_counts": {
            "high": high["counts"],
            "low": low["counts"],
        },
        "curves": [
            {
                "name": f"AGRT_CURVE_{index:03d}_{path['role'].upper()}",
                "role": path["role"],
                "closed_candidate": path["closed"],
                "source_edge_count": path["source_edge_count"],
                "path_edge_count": path["path_edge_count"],
                "smoothed_points": len(path["coords"]),
                "length": round(path["length"], 6),
                "guide_head": f"AGRT_GUIDE_HEAD_{index:03d}",
            }
            for index, path in enumerate(paths, start=1)
        ],
        "manual_checkpoint": {
            "edit_objects": [
                f"AGRT_CURVE_{index:03d}_{path['role'].upper()}"
                for index, path in enumerate(paths, start=1)
            ],
            "guide_heads": [f"AGRT_GUIDE_HEAD_{index:03d}" for index in range(1, len(paths) + 1)],
            "roles": ["remesh_guide", "uv_seam", "both", "reject"],
            "next_actions": [
                "Move a guide head when the next growth direction is wrong.",
                "Change agrt_curve_role on each curve to remesh_guide, uv_seam, both, or reject.",
                "Keep persistent green points as the accepted large-structure field; ignore isolated high-frequency red chatter.",
                "Use accepted curves as QuadRemesher material/normal guides and later as UV seam candidates.",
            ],
        },
    }
    report_path = output_dir / "feature_curve_lab_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report, objects
