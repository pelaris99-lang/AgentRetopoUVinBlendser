from __future__ import annotations

from .mesh_analysis import estimate_target_quads


def build_strategy(stats, tools=None, quality="balanced"):
    tools = tools or {}
    target_quads = estimate_target_quads(stats, quality=quality)
    role = stats.get("role", "unknown_dense_mesh")
    route_scores = stats.get("route_scores") or {}
    recommended_routes = stats.get("recommended_routes") or []
    guide_materials = any(str(name).startswith("AGRT_Guide_") for name in stats.get("materials") or [])
    prefer_quadremesher = bool(tools.get("quadremesher")) and not tools.get("headless")
    hard_guided = (
        guide_materials
        or role in {"hard_surface_or_accessory", "thin_accessory"}
        or route_scores.get("hard_edge_score", 0) >= 0.45
    )
    cloth_guided = role in {"thin_cloth_or_garment", "thin_cloth_or_shell", "tubular_soft_or_cloth"}

    if prefer_quadremesher:
        remesher = {
            "method": "quadremesher",
            "operator": "qremesher.remesh",
            "target_count": target_quads,
            "adaptive_size": 70 if cloth_guided else 50,
            "adapt_quad_count": True,
            "use_materials": guide_materials or hard_guided or cloth_guided,
            "use_normals": guide_materials or hard_guided,
            "autodetect_hard_edges": hard_guided or role == "unknown_dense_mesh",
        }
    else:
        remesher = {
            "method": "quadriflow",
            "operator": "object.quadriflow_remesh",
            "mode": "FACES",
            "target_faces": target_quads,
            "use_preserve_sharp": role != "organic_body",
            "use_preserve_boundary": hard_guided or cloth_guided,
            "preserve_attributes": False,
            "smooth_normals": True,
            "seed": 0,
        }

    return {
        "object_name": stats["name"],
        "source_faces": stats["faces"],
        "source_vertices": stats["vertices"],
        "role": role,
        "route_scores": route_scores,
        "recommended_routes": recommended_routes,
        "quality": quality,
        "target_quads": target_quads,
        "remesher": remesher,
        "preprocess": [
            {
                "step": "manual_quadremesher_guidance",
                "enabled": prefer_quadremesher,
                "operator": "grace_agent_retopo.prepare_qr_guides",
                "human_stage": True,
                "reason": "Agent marks candidate sharp, boundary, and turn-face guides; human cleans semantic mistakes before the guided remesh.",
                "expected_manual_edits": [
                    "keep true cuffs, panels, folds, and hard transitions",
                    "remove noisy wrinkle chatter from preserve regions",
                    "add missing semantic guide marks before Batch Retopo",
                ],
            },
            {
                "step": "validate_mesh",
                "enabled": True,
            },
            {
                "step": "normals_make_consistent",
                "enabled": True,
            },
        ],
        "fallbacks": [
            {
                "step": "route_specific_alternative",
                "enabled": bool(recommended_routes),
                "routes": recommended_routes,
                "reason": "Use when baseline QA fails or when a high-confidence route score dominates.",
            },
            {
                "step": "voxel_then_quadriflow",
                "enabled": False,
                "reason": "Use only after visual approval because voxel remesh can erase sculpt detail.",
            }
        ],
        "post": [
            {
                "step": "shrinkwrap_to_source",
                "enabled": True,
                "offset": 0.0,
                "apply": False,
            },
            {
                "step": "smooth_normals",
                "enabled": True,
            },
        ],
        "qa": {
            "render_views": ["front", "side", "top", "three_quarter"],
            "record_mesh_stats": True,
            "needs_visual_acceptance": True,
        },
    }


def build_strategies(stats_list, tools=None, quality="balanced"):
    return [build_strategy(stats, tools=tools, quality=quality) for stats in stats_list]
