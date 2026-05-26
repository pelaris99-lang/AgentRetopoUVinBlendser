# 016 - UV Seam Guide Overlay

Date: 2026-05-25

## Goal

Turn the UV seam plan into a visual guide layer that can be inspected in the
same multi-angle acceptance report flow as retopology candidates.

## Code Changes

- Added `scripts/uv_seam_overlay.py`.
- Updated `scripts/generate_phase_report.py` so an overlay report can supply
  render images and UV guide counts.
- Regenerated `reports/phase_05_uv_inventory_and_plan.html` with seam overlay
  renders.

## Commands

First overlay pass:

```powershell
& "C:\SiyuanApps\Art\blender.exe" "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend" --background --python "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\uv_seam_overlay.py" -- --object Merged_G9o.081 --output-dir "...\runs\uv_00_seam_overlay_small" --mark-boundary --mark-sharp-angle-deg 45 --resolution 1280
```

Second overlay pass after visibility fix:

```powershell
& "C:\SiyuanApps\Art\blender.exe" "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend" --background --python "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\uv_seam_overlay.py" -- --object Merged_G9o.081 --output-dir "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\uv_00_seam_overlay_small_v2" --mark-boundary --mark-sharp-angle-deg 45 --resolution 1280
```

Report regeneration:

```powershell
& "C:\SiyuanApps\Art\blender.exe" --background --factory-startup --python "...\scripts\generate_phase_report.py" -- --output "...\reports\phase_05_uv_inventory_and_plan.html" --phase-title "Phase 5 - UV Inventory, Semantic Seam Plan, and Overlay" --status needs_manual_guide --uv-json "...\uv_inventory.json" --uv-seam-plan-json "...\uv_seam_plan.json" --overlay-json "...\uv_seam_overlay_report.json"
```

## Results

Overlay report:

- `runs/uv_00_seam_overlay_small_v2/uv_seam_overlay_report.json`
- `runs/uv_00_seam_overlay_small_v2/uv_seam_overlay.blend`
- `runs/uv_00_seam_overlay_small_v2/renders/uv_seam_overlay_front.png`
- `runs/uv_00_seam_overlay_small_v2/renders/uv_seam_overlay_side.png`
- `runs/uv_00_seam_overlay_small_v2/renders/uv_seam_overlay_top.png`
- `runs/uv_00_seam_overlay_small_v2/renders/uv_seam_overlay_three_quarter.png`

Detected guide edges:

| Guide | Count |
| --- | ---: |
| Boundary edges | 169 |
| 45-degree sharp-angle edges | 598 |

## Agent Visual Check

The first implementation created edge-only overlay meshes. Blender saved the
objects, but the rendered report images did not show usable seam lines.

The second implementation converts each guide edge into a bevelled 3D curve,
uses high-contrast materials, and lifts the guide slightly along vertex normals.
The red boundary and blue sharp-angle guide curves are now visible in the
three-quarter and top views, especially around collar, shoulder, sleeve opening,
and garment boundary checkpoints.

This is not final seam acceptance. It is a guide-edit layer: the agent can show
candidate geometric evidence, but a semantic filter still needs to choose hidden
sides, panel borders, cuffs, collars, and hems before real unwrap execution.

## Lesson

Acceptance renders must show real renderable geometry, not viewport-only or
edge-only helpers. For UV automation, the useful pipeline is semantic route plan
plus visible guide overlay plus manual checkpoint, then unwrap on the accepted
retopo candidate.
