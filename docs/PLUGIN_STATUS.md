# Grace Agent Retopo Plugin Status

Date: 2026-05-25

## Current Stage

Version: `0.1.0-research-prototype`

The add-on is installable and usable as a local Blender research panel. It is
not yet a polished production add-on.

## Installable Package

Source package:

```text
addon/grace_agent_retopo
```

Blender panel:

```text
View3D > Sidebar > Grace Retopo
```

## Exposed Operators

| Button | Operator | Status |
| --- | --- | --- |
| Probe Meshes | `grace_agent_retopo.probe` | Working |
| Plan Retopo | `grace_agent_retopo.plan` | Working |
| Prepare QR Guides | `grace_agent_retopo.prepare_qr_guides` | Working prototype |
| Feature Curve Lab | `grace_agent_retopo.feature_curve_lab` | Working prototype |
| Grow Guide Segment | `grace_agent_retopo.grow_guide_segment` | Working prototype |
| Batch Retopo | `grace_agent_retopo.batch` | Research prototype |
| Plan UV | `grace_agent_retopo.uv_plan` | Working |
| Render UV Guides | `grace_agent_retopo.uv_overlay` | Working |

## Headless Scripts Kept for Research

| Script | Purpose |
| --- | --- |
| `quadremesher_smoke.py` | Run QuadRemesher experiments and settings variants. |
| `visual_compare.py` | Render source/candidate views and diff heatmaps. |
| `uv_probe.py` | UV inventory from a scene. |
| `uv_seam_plan.py` | Build semantic seam-plan JSON from UV inventory. |
| `uv_seam_overlay.py` | Render guide overlays using the add-on module. |
| `uv_unwrap_baseline.py` | Baseline unwrap and checker QA. |
| `component_probe.py` | Connected-component diagnostics. |
| `boundary_loop_probe.py` | Source/candidate boundary-chain diagnostics. |
| `remove_tiny_components.py` | Conservative tiny-component cleanup experiment. |

## Known Gaps

- Visual compare is still script-only; it should become a panel operator.
- Tiny-component cleanup is still script-only; it needs UI controls and safety
  warnings.
- Source-boundary-chain clustering is not implemented yet.
- Feature Curve Lab can build persistent point clouds and candidate guide heads,
  and the first next-segment growth loop is now implemented.
- Guide segment growth still needs undo, pinned targets, tangent/adjacency
  scoring, and close-curve controls.
- Manual QuadRemesher guide cleanup is supported, but there is not yet a
  dedicated "accept guide and run QR" one-click operator.
- UV unwrap is not production ready; the blind baseline failed visually.
- QuadRemesher is integrated as a local capability, but the project still needs
  graceful behavior when the external plugin is absent.

## Packaging Rule

The Blender install package should contain only:

```text
grace_agent_retopo/
```

Do not package `runs`, `reports`, `docs`, or experimental scripts into the
Blender add-on zip unless making a developer archive.
