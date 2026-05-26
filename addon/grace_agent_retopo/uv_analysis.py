from __future__ import annotations

from collections import Counter

from .mesh_analysis import mesh_stats


def _image_paths_from_material(material):
    images = []
    if not material or not material.use_nodes or not material.node_tree:
        return images
    for node in material.node_tree.nodes:
        if getattr(node, "type", None) == "TEX_IMAGE" and getattr(node, "image", None):
            image = node.image
            images.append(
                {
                    "name": image.name,
                    "filepath": image.filepath,
                    "source": image.source,
                    "size": list(image.size[:]) if hasattr(image, "size") else [],
                }
            )
    return images


def _material_info(obj):
    materials = []
    for index, slot in enumerate(obj.material_slots):
        material = slot.material
        materials.append(
            {
                "slot": index,
                "name": material.name if material else "",
                "use_nodes": bool(material and material.use_nodes),
                "images": _image_paths_from_material(material),
            }
        )
    return materials


def _uv_layer_info(mesh):
    active = mesh.uv_layers.active.name if mesh.uv_layers.active else ""
    return [
        {
            "name": layer.name,
            "active": layer.name == active,
            "data_count": len(layer.data),
        }
        for layer in mesh.uv_layers
    ]


def _material_face_counts(mesh):
    counts = Counter(poly.material_index for poly in mesh.polygons)
    return dict(sorted(counts.items()))


def recommend_uv_routes(stats, materials, uv_layers):
    role = stats.get("role", "unknown_dense_mesh")
    route_scores = stats.get("route_scores") or {}
    recommended = []
    risks = []

    if role == "organic_body" or route_scores.get("organic_body_score", 0) >= 0.7:
        recommended.append("template_uv_transfer_or_hidden_back_body_seams")
        risks.append("Body UV seams must avoid face/front hero areas and deformation-critical zones.")
    if route_scores.get("tube_score", 0) >= 0.55:
        recommended.append("tube_cylindrical_strip_unwrap")
        risks.append("Tube UV needs one hidden-side seam and monotonic ring order.")
    if route_scores.get("cloth_panel_score", 0) >= 0.55:
        recommended.append("cloth_panel_island_unwrap")
        risks.append("Cloth UV should reuse panel/hem/cuff/collar guides as island borders.")
    if route_scores.get("hard_edge_score", 0) >= 0.45:
        recommended.append("hard_surface_material_planar_unwrap")
        risks.append("Hard-surface UV should preserve material/part boundaries and bevel texel density.")
    if role == "hair_or_fiber_mass":
        recommended.append("hair_card_strip_uv")
        risks.append("Hair/card UV should preserve strip direction and avoid card fusion.")
    if route_scores.get("thin_shell_score", 0) >= 0.65:
        recommended.append("thin_shell_outer_inner_sidewall_unwrap")
        risks.append("Thin shell UV must keep outer, inner, and side-wall islands separated.")

    if not recommended:
        recommended.append("blender_angle_based_seams_then_unwrap_baseline")
        risks.append("Unknown class needs seam preview before unwrap.")

    if not uv_layers:
        risks.append("No existing UV map found; auto UV must create a new map.")
    if materials and all(not mat.get("images") for mat in materials):
        risks.append("Materials have no image texture evidence; texel-density target must be inferred.")

    return {
        "recommended_uv_routes": list(dict.fromkeys(recommended)),
        "uv_risks": list(dict.fromkeys(risks)),
    }


def uv_inventory_for_object(obj, detailed=False):
    stats = mesh_stats(obj, detailed=detailed)
    mesh = obj.data
    materials = _material_info(obj)
    uv_layers = _uv_layer_info(mesh)
    uv_plan = recommend_uv_routes(stats, materials, uv_layers)
    return {
        "name": obj.name,
        "type": obj.type,
        "mesh_name": mesh.name,
        "stats": stats,
        "uv_layers": uv_layers,
        "active_uv": mesh.uv_layers.active.name if mesh.uv_layers.active else "",
        "materials": materials,
        "material_face_counts": _material_face_counts(mesh),
        "has_uv": bool(uv_layers),
        "has_image_textures": any(mat.get("images") for mat in materials),
        "uv_plan": uv_plan,
    }


def analyze_uv_scene(context, selected_only=False, detailed=False):
    objects = context.selected_objects if selected_only else context.scene.objects
    meshes = [obj for obj in objects if obj.type == "MESH"]
    return [uv_inventory_for_object(obj, detailed=detailed) for obj in meshes]
