from __future__ import annotations


def seam_plan_for_inventory_item(item):
    stats = item.get("stats") or {}
    role = stats.get("role", "unknown_dense_mesh")
    scores = stats.get("route_scores") or {}
    uv_routes = (item.get("uv_plan") or {}).get("recommended_uv_routes") or []
    name = item.get("name", "")

    candidates = []
    checkpoints = []

    if "tube_cylindrical_strip_unwrap" in uv_routes or scores.get("tube_score", 0) >= 0.55:
        candidates.append(
            {
                "type": "tube_hidden_side_longitudinal_seam",
                "priority": 1,
                "placement_hint": "Prefer +Y/back or least-visible side from camera set; keep seam continuous along tube length.",
                "source": "tube_score",
                "requires_geometry_overlay": True,
                "qa": ["ring order monotonic", "low twist", "seam not visible in front/three-quarter view"],
            }
        )
        candidates.append(
            {
                "type": "tube_end_loop_islands",
                "priority": 2,
                "placement_hint": "Use sleeve/cuff/opening boundary loops as island borders.",
                "source": "open_boundary_or_tube_route",
                "requires_geometry_overlay": True,
                "qa": ["end loop preserved", "cuff texel density consistent"],
            }
        )
        checkpoints.append("Confirm hidden-side seam for each tube/sleeve.")

    if "cloth_panel_island_unwrap" in uv_routes or scores.get("cloth_panel_score", 0) >= 0.55:
        candidates.append(
            {
                "type": "cloth_panel_boundary_seams",
                "priority": 1,
                "placement_hint": "Use garment panel borders, hems, collar, cuffs, and existing open borders.",
                "source": "cloth_panel_score",
                "requires_geometry_overlay": True,
                "qa": ["panel islands recognizable", "no front/back surface merge", "hem and collar borders stable"],
            }
        )
        candidates.append(
            {
                "type": "fold_density_not_seam",
                "priority": 3,
                "placement_hint": "Treat folds as density/stretch guides, not seams, unless user confirms.",
                "source": "feature_guidance_research",
                "requires_geometry_overlay": False,
                "qa": ["folds retain checker density", "no unnecessary visible cuts"],
            }
        )
        checkpoints.append("Confirm panel boundaries before unwrap.")

    if "thin_shell_outer_inner_sidewall_unwrap" in uv_routes or scores.get("thin_shell_score", 0) >= 0.65:
        candidates.append(
            {
                "type": "thin_shell_sidewall_seams",
                "priority": 2,
                "placement_hint": "Separate outer surface, inner surface, and side walls where thickness is visible.",
                "source": "thin_shell_score",
                "requires_geometry_overlay": True,
                "qa": ["outer/inner separation", "sidewall continuity", "no shell layer overlap"],
            }
        )
        checkpoints.append("Check that thin surfaces do not unwrap as fused layers.")

    if "template_uv_transfer_or_hidden_back_body_seams" in uv_routes or role == "organic_body":
        candidates.append(
            {
                "type": "body_template_or_hidden_back_seams",
                "priority": 1,
                "placement_hint": "Prefer template UV transfer. If unavailable, place seams on back/inside limbs and avoid face/front hero regions.",
                "source": "organic_body_score",
                "requires_geometry_overlay": True,
                "qa": ["face/front protected", "joint areas not cut badly", "symmetry maintained"],
            }
        )
        checkpoints.append("Confirm whether a compatible body template exists.")

    if "hard_surface_material_planar_unwrap" in uv_routes or scores.get("hard_edge_score", 0) >= 0.45:
        candidates.append(
            {
                "type": "hard_surface_material_and_sharp_edge_seams",
                "priority": 1,
                "placement_hint": "Use material, part, planar, and hidden bevel boundaries as UV seams.",
                "source": "hard_edge_score",
                "requires_geometry_overlay": True,
                "qa": ["planar island straightness", "bevel texel density", "material consistency"],
            }
        )
        checkpoints.append("Confirm hard-surface seams are not cutting visible hero planes unnecessarily.")

    if not candidates:
        candidates.append(
            {
                "type": "baseline_angle_seams",
                "priority": 5,
                "placement_hint": "Generate angle-based seam candidates only as a fallback, then require manual review.",
                "source": "fallback",
                "requires_geometry_overlay": True,
                "qa": ["stretch acceptable", "seams not visually prominent"],
            }
        )
        checkpoints.append("Manual seam review required for unknown asset type.")

    return {
        "name": name,
        "role": role,
        "has_existing_uv": bool(item.get("uv_layers")),
        "uv_routes": uv_routes,
        "seam_candidates": sorted(candidates, key=lambda candidate: candidate["priority"]),
        "manual_checkpoints": list(dict.fromkeys(checkpoints)),
    }


def build_seam_plan(uv_inventory):
    objects = uv_inventory.get("objects") or []
    plans = [seam_plan_for_inventory_item(item) for item in objects]
    return {
        "source_inventory_created_at": uv_inventory.get("created_at"),
        "blend": uv_inventory.get("blend"),
        "objects": plans,
        "summary": {
            "object_count": len(plans),
            "objects_requiring_manual_checkpoint": sum(1 for plan in plans if plan["manual_checkpoints"]),
            "objects_without_uv": sum(1 for item in objects if not item.get("uv_layers")),
        },
    }
