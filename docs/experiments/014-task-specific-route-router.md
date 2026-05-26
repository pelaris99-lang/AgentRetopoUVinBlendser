# 014 - Task-Specific Route Router

Date: 2026-05-25

## Goal

Move from one universal remesh strategy toward object-specific routing. The
router should distinguish hard/soft, thick/thin, tube/panel/body/scan-like
objects and pick a tailored retopology path.

## Code Changes

- Added `shape_metrics`, `route_scores`, and `recommended_routes` to
  `mesh_analysis.mesh_stats`.
- Expanded role classification with:
  - `thin_cloth_or_garment`
  - `thin_cloth_or_shell`
  - `tubular_soft_or_cloth`
- Updated `strategy.build_strategy` to expose route scores and route-specific
  alternatives in the generated plan.
- Added `docs/TASK_SPECIFIC_ROUTES.md`.

## Probe Command

```powershell
& "C:\SiyuanApps\Art\blender.exe" "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend" --background --python "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\run_scene_probe.py" -- --output "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\task_route_probe.json" --detailed
```

Dry-run plan validation:

```powershell
& "C:\SiyuanApps\Art\blender.exe" "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend" --background --python "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\batch_retopo.py" -- --quality balanced --dry-run --output-dir "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\task_route_dry_run"
```

## Results

### `Merged_G9o.081`

- Role: `tubular_soft_or_cloth`
- Target quads: `18,192`
- Shape:
  - elongation: `5.917`
  - thinness: `0.169`
  - flatness: `0.512`
- Scores:
  - tube: `1.0`
  - cloth panel: `0.9`
  - thin shell: `0.665`
  - open boundary importance: `0.141`
- Recommended routes:
  - `tube_ring_sweep`
  - `retopo_planes_or_panel_segmentation`
  - `quadremesher_baseline`
  - `easypatch_local_repair`

Interpretation: this object should not be treated as generic organic body. It
looks route-wise like a garment/tube hybrid. The next high-upside tests are
sleeve ring sweep and RetopoPlanes/panel segmentation.

### `Merged_G9o.086`

- Role: `organic_body`
- Target quads: `46,976`
- Shape:
  - elongation: `3.465`
  - thinness: `0.289`
  - flatness: `0.653`
- Scores:
  - organic body: `0.75`
  - tube: `0.491`
  - thin shell: `0.569`
- Recommended routes:
  - `template_transfer_or_quadremesher_organic`
  - `quadremesher_baseline`
  - `easypatch_local_repair`

Interpretation: this is the better candidate for body-template transfer or a
standard organic QuadRemesher pass. It should not inherit the cloth/tube route
from `.081`.

## Lesson

Object-specific routing is already useful before any new remesh is run. The two
GraceSwat test objects ask for different primary strategies:

- `.081`: garment/tube/panel route first.
- `.086`: organic body/template route first.

The next implementation should make `batch_retopo.py` include the route scores
in dry-run plans and optionally select a route-specific experiment preset.

Validation note: `batch_retopo.py --dry-run` now includes route scores and
route-specific alternatives in the generated plan without errors.
