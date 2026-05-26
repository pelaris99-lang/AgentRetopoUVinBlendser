# Grace Agent Retopo Add-on

This folder contains the Blender add-on package:

```text
grace_agent_retopo/
```

Install the folder or a zip containing this folder through Blender:

```text
Edit > Preferences > Add-ons > Install
```

After enabling the add-on, open:

```text
View3D > Sidebar > Grace Retopo
```

## Current Buttons

- `Probe Meshes`: writes a JSON mesh inventory.
- `Plan Retopo`: writes route recommendations.
- `Prepare QR Guides`: creates editable QuadRemesher guide copies with
  candidate sharp, boundary, and turn-face markings for a human review stage.
- `Feature Curve Lab`: builds high/low feature clouds, persistent point
  matches, editable curve candidates, and manual guide heads.
- `Grow Guide Segment`: extends one selected feature curve from its guide head
  and stops for review.
- `Batch Retopo`: dry-runs or executes the selected strategy.
- `Plan UV`: writes UV inventory and semantic seam-plan JSON.
- `Render UV Guides`: renders boundary and sharp-angle seam-guide overlays.

## Guided QuadRemesher Loop

The intended production loop is:

1. Select the original dense mesh.
2. Run `Prepare QR Guides`.
3. Manually clean the generated `AGRT_GUIDE_*` object:
   keep true semantic edges and remove noisy false positives.
4. Select the guide object and run `Plan Retopo` / `Batch Retopo`.

Guide objects use `AGRT_Guide_*` materials plus seam/sharp edge marks. The
strategy planner treats those materials as a signal to enable QuadRemesher
material and normal guidance.

The guide stage also creates visible curve overlays:

- `AGRT_GUIDE_LINES_*`: red angle / non-manifold candidate guide lines.
- `AGRT_BOUNDARY_LINES_*`: blue source-boundary candidate guide lines.

## Feature Curve Lab Loop

The newer guide route is:

1. Select the original dense mesh as active.
2. Optionally also select a lower-density QuadRemesher result.
3. Run `Feature Curve Lab`.
4. Inspect `AGRT_HIGH_FEATURE_CLOUD_*`, `AGRT_LOW_FEATURE_CLOUD_*`,
   `AGRT_PERSISTENT_FEATURE_CLOUD_*`, `AGRT_CURVE_*`, and
   `AGRT_GUIDE_HEAD_*`.
5. Set each curve's `agrt_curve_role` custom property to `remesh_guide`,
   `uv_seam`, `both`, or `reject`.
6. Select one curve and its guide head, then run `Grow Guide Segment` to append
   a short segment.
7. Move the guide head if the next local direction is wrong, then grow again.

This is now the first interactive curve-growth checkpoint. It still needs
undo, pinned target points, and close-curve controls.

## Development Notes

- The add-on code is intentionally small and calls shared modules.
- Research-only scripts live in `../scripts`.
- Large generated artifacts live in `../runs` and `../reports`.
- Every operator writes timestamped JSON output instead of silently changing the
  scene.
