from __future__ import annotations

from collections import Counter
from math import prod


def _round_tuple(values, digits=6):
    return tuple(round(float(value), digits) for value in values)


def _slot_name(slot):
    material = getattr(slot, "material", None)
    return material.name if material else ""


def _edge_manifold_counts(mesh):
    edge_use = Counter()
    for polygon in mesh.polygons:
        for key in polygon.edge_keys:
            edge_use[tuple(sorted(key))] += 1
    return {
        "boundary_edges": sum(1 for count in edge_use.values() if count == 1),
        "nonmanifold_edges": sum(1 for count in edge_use.values() if count > 2),
        "unused_edges": max(0, len(mesh.edges) - len(edge_use)),
    }


def mesh_stats(obj, detailed=False):
    mesh = obj.data
    polygon_sides = Counter(len(poly.vertices) for poly in mesh.polygons)
    dimensions = _round_tuple(obj.dimensions)
    shape_metrics = dimension_metrics(dimensions)
    local_corners = [corner[:] for corner in obj.bound_box]
    local_dimensions = _round_tuple(
        (
            max(corner[0] for corner in local_corners) - min(corner[0] for corner in local_corners),
            max(corner[1] for corner in local_corners) - min(corner[1] for corner in local_corners),
            max(corner[2] for corner in local_corners) - min(corner[2] for corner in local_corners),
        )
    )
    bbox_volume = float(prod(max(value, 1e-9) for value in obj.dimensions))
    faces = len(mesh.polygons)
    vertices = len(mesh.vertices)
    edges = len(mesh.edges)

    stats = {
        "name": obj.name,
        "type": obj.type,
        "mesh_name": mesh.name,
        "vertices": vertices,
        "edges": edges,
        "faces": faces,
        "triangles": polygon_sides.get(3, 0),
        "quads": polygon_sides.get(4, 0),
        "ngons": sum(count for sides, count in polygon_sides.items() if sides > 4),
        "dimensions": dimensions,
        "shape_metrics": shape_metrics,
        "local_dimensions": local_dimensions,
        "scale": _round_tuple(obj.scale),
        "bbox_volume": round(bbox_volume, 9),
        "face_density": round(faces / bbox_volume, 3) if bbox_volume else None,
        "materials": [_slot_name(slot) for slot in obj.material_slots],
        "polygon_sides": dict(sorted(polygon_sides.items())),
    }

    if detailed:
        stats.update(_edge_manifold_counts(mesh))

    stats["role"] = classify_mesh(stats)
    stats["route_scores"] = score_route_axes(stats)
    stats["recommended_routes"] = recommend_routes(stats)
    stats["target_quads"] = estimate_target_quads(stats)
    return stats


def dimension_metrics(dimensions):
    dims = [float(value) for value in dimensions if float(value) > 0]
    if not dims:
        return {
            "longest_axis": 0.0,
            "middle_axis": 0.0,
            "shortest_axis": 0.0,
            "elongation": 1.0,
            "thinness": 1.0,
            "flatness": 1.0,
        }
    sorted_dims = sorted(dims, reverse=True)
    longest = sorted_dims[0]
    middle = sorted_dims[1] if len(sorted_dims) > 1 else longest
    shortest = sorted_dims[-1]
    return {
        "longest_axis": round(longest, 6),
        "middle_axis": round(middle, 6),
        "shortest_axis": round(shortest, 6),
        "elongation": round(longest / max(shortest, 1e-9), 6),
        "thinness": round(shortest / max(longest, 1e-9), 6),
        "flatness": round(shortest / max(middle, 1e-9), 6),
    }


def classify_mesh(stats):
    name = stats["name"].lower()
    material_text = " ".join(stats.get("materials") or []).lower()
    text = f"{name} {material_text}"
    dims = list(stats.get("dimensions") or (0.0, 0.0, 0.0))
    max_dim = max(dims) if dims else 0.0
    min_dim = min(value for value in dims if value > 0) if any(dims) else 0.0
    shape = stats.get("shape_metrics") or dimension_metrics(dims)
    elongation = shape["elongation"]
    thinness = shape["thinness"]
    flatness = shape["flatness"]
    heightish = dims[1] == max_dim and dims[1] > max(dims[0], dims[2]) * 1.5

    if any(token in text for token in ("hair", "fur", "strand", "cards", "groom")):
        return "hair_or_fiber_mass"
    if any(token in text for token in ("belt", "gun", "cam", "shoe", "strap", "buckle", "armor")):
        return "hard_surface_or_accessory"
    if any(token in text for token in ("cloth", "shirt", "sleeve", "pants", "skirt", "fabric", "garment")):
        return "thin_cloth_or_garment"
    if heightish and stats["faces"] > 100000:
        return "organic_body"
    if elongation > 4.0 and thinness < 0.25 and flatness > 0.35:
        return "tubular_soft_or_cloth"
    if elongation > 3.0 and flatness < 0.35:
        return "thin_cloth_or_shell"
    if elongation > 4.0 and min_dim < 0.15 * max_dim:
        return "thin_accessory"
    if stats["triangles"] > stats["quads"] * 4:
        return "triangulated_scan_or_sculpt"
    return "unknown_dense_mesh"


def score_route_axes(stats):
    shape = stats.get("shape_metrics") or dimension_metrics(stats.get("dimensions") or ())
    role = stats.get("role") or "unknown_dense_mesh"
    faces = max(int(stats.get("faces") or 0), 1)
    triangles = int(stats.get("triangles") or 0)
    materials = stats.get("materials") or []
    boundary_edges = int(stats.get("boundary_edges") or 0)
    nonmanifold_edges = int(stats.get("nonmanifold_edges") or 0)

    elongation = shape["elongation"]
    thinness = shape["thinness"]
    flatness = shape["flatness"]
    tri_ratio = triangles / faces
    boundary_ratio = boundary_edges / max(int(stats.get("edges") or 1), 1)
    nonmanifold_ratio = nonmanifold_edges / max(int(stats.get("edges") or 1), 1)

    hard_tokens = ("hard", "metal", "armor", "buckle", "gun", "shoe", "strap")
    text = f"{stats.get('name', '')} {' '.join(materials)}".lower()
    hard_hint = any(token in text for token in hard_tokens)
    cloth_hint = role in {"thin_cloth_or_garment", "thin_cloth_or_shell", "tubular_soft_or_cloth"}

    return {
        "hard_edge_score": round(min(1.0, (0.45 if hard_hint else 0.0) + (0.25 if role == "hard_surface_or_accessory" else 0.0) + (0.3 if len(materials) > 1 else 0.0)), 3),
        "thin_shell_score": round(min(1.0, (1.0 - thinness) * 0.8 + (0.2 if flatness < 0.35 else 0.0)), 3),
        "tube_score": round(min(1.0, max(0.0, (elongation - 2.5) / 4.0) + (0.25 if flatness > 0.35 else 0.0)), 3),
        "cloth_panel_score": round(min(1.0, (0.45 if cloth_hint else 0.0) + (0.25 if boundary_ratio > 0.0001 else 0.0) + (0.2 if flatness < 0.65 else 0.0) + (0.1 if len(materials) > 0 else 0.0)), 3),
        "organic_body_score": round(min(1.0, 0.75 if role == "organic_body" else 0.0), 3),
        "scan_noise_score": round(min(1.0, tri_ratio * 2.0 + nonmanifold_ratio * 50.0), 3),
        "open_boundary_importance": round(min(1.0, boundary_ratio * 1200.0), 3),
    }


def recommend_routes(stats):
    scores = score_route_axes(stats)
    role = stats.get("role") or "unknown_dense_mesh"
    routes = []

    if role == "organic_body" or scores["organic_body_score"] >= 0.7:
        routes.append("template_transfer_or_quadremesher_organic")
    if scores["tube_score"] >= 0.55:
        routes.append("tube_ring_sweep")
    if scores["cloth_panel_score"] >= 0.55:
        routes.append("retopo_planes_or_panel_segmentation")
    if scores["hard_edge_score"] >= 0.45:
        routes.append("guided_quadremesher_hard_surface")
    if scores["thin_shell_score"] >= 0.65 and scores["hard_edge_score"] >= 0.35:
        routes.append("thin_shell_side_separation")
    if scores["scan_noise_score"] >= 0.25:
        routes.append("proxy_cleanup_then_remesh")

    routes.append("quadremesher_baseline")
    routes.append("easypatch_local_repair")
    return list(dict.fromkeys(routes))


def estimate_target_quads(stats, quality="balanced"):
    faces = max(int(stats.get("faces") or 0), 1)
    role = stats.get("role") or classify_mesh(stats)
    quality_factor = {
        "draft": 0.5,
        "balanced": 1.0,
        "high": 1.6,
    }.get(quality, 1.0)

    if role == "organic_body":
        base = _clamp(int(faces * 0.018), 18000, 90000)
    elif role == "hair_or_fiber_mass":
        base = _clamp(int(faces * 0.012), 12000, 50000)
    elif role == "hard_surface_or_accessory":
        base = _clamp(int(faces * 0.03), 5000, 70000)
    elif role in {"thin_accessory", "thin_cloth_or_shell"}:
        base = _clamp(int(faces * 0.02), 3000, 30000)
    elif role in {"thin_cloth_or_garment", "tubular_soft_or_cloth"}:
        base = _clamp(int(faces * 0.025), 8000, 70000)
    else:
        base = _clamp(int(faces * 0.02), 8000, 60000)

    return int(_clamp(base * quality_factor, 1000, 150000))


def _clamp(value, minimum, maximum):
    return max(minimum, min(maximum, int(value)))


def analyze_scene(context, selected_only=False, detailed=False):
    objects = context.selected_objects if selected_only else context.scene.objects
    meshes = [obj for obj in objects if obj.type == "MESH"]
    return [mesh_stats(obj, detailed=detailed) for obj in meshes]
