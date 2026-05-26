# 023 - Render Isolation and Component Probe

Date: 2026-05-25

## Goal

Fix a QA render contamination bug and test whether connected components can
serve as the first automatic region split for UV planning.

## Code Changes

- Updated `addon/grace_agent_retopo/qa_render.py` so `render_views()` isolates
  the objects passed to it and temporarily hides unrelated scene geometry.
- Added `scripts/component_probe.py`.
- Reran UV seam overlay and UV baseline unwrap reports after the render
  isolation fix.

## Results

Render isolation:

- Previous `render_views()` calls framed only the requested objects but did not
  hide other meshes in the scene.
- This could mix unrelated objects into QA renders or let the source mesh cover
  a candidate mesh.
- The fixed helper now hides unrelated renderable objects for the render call
  and restores their visibility afterward.

Component probe on `Retopo_Merged_G9o.081_QRTEST`:

- Component count: 12.
- Largest component: 25,201 faces, 25,202 vertices, 0 boundary edges.
- Remaining components are tiny sliver/island fragments, each under 31 faces.

## Agent Visual Check

After isolation, the UV seam overlay no longer includes the unrelated pants/body
object. The UV unwrap checker render shows only the candidate object, which
makes the baseline unwrap failure clearer.

Connected components do not produce useful semantic garment regions for `.081`.
The accepted QuadRemesher candidate is mostly one connected component plus tiny
artifact islands. Region-aware UV must use curvature, boundary/opening loops,
pose/axis clues, material/guide data, or manual checkpoints rather than relying
on connectivity alone.

## Lesson

QA render isolation is mandatory before trusting visual reports. Connected
components are useful for artifact detection, but not sufficient for cloth/body
region segmentation.
