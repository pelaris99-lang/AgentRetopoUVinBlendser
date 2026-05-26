# Experiment Log

Detailed per-run records are stored in `docs/experiments/`.

## 2026-05-25 - Project Start

Goal: create the first repeatable Agent loop for GraceSwat automatic retopology.

Initial facts:

- Blender executable found at `C:/SiyuanApps/Art/blender.exe`.
- Blender version: 5.1.1.
- Retopo test scene contains two high-density mesh objects.
- Built-in `bpy.ops.object.quadriflow_remesh` is available.
- QuadRemesher add-on source exposes `qremesher.remesh`, but actual interactive
  engine availability still needs a Blender-side probe.

Next experiments:

1. Run `run_scene_probe.py` and store JSON.
2. Generate a dry-run plan with `batch_retopo.py`.
3. Execute only the smaller mesh first at draft quality.
4. Render front, side, top, and three-quarter QA views.
5. Compare silhouette and surface detail against source.

## 2026-05-25 - Draft 01 Small Mesh

Command: `batch_retopo.py --quality draft --object Merged_G9o.081 --execute --render-qa`.

Result: Quadriflow returned `CANCELLED` immediately and Blender warned that the
mesh must be manifold with consistent normals. The script initially continued to
shrinkwrap/render the unchanged duplicate, which would have produced false QA
evidence.

Lesson:

- Operator completion status must gate all post-processing.
- Quadriflow baseline needs a preflight stage: mesh validation and normal
  consistency before remesh.
- Non-manifold repair or voxel fallback should be explicit and recorded, because
  it may erase detail.

Follow-up detailed probe for `Merged_G9o.081`:

- Boundary edges: 169.
- Non-manifold edges: 117.
- Unused edges: 0.

This is small enough to try an explicit repair pass before falling back to voxel
remesh.

## 2026-05-25 - Draft 03 Repair Small Mesh

Command: `batch_retopo.py --quality draft --object Merged_G9o.081 --execute --repair-manifold`.

Result: still `CANCELLED`. Preflight recorded `validate_mesh`,
`normals_make_consistent`, `remove_doubles`, `fill_holes`, and
`normals_make_consistent_after_repair`. Blender removed 0 vertices.

Lesson: simple merge/fill repair is insufficient for this mesh. Next valid
experiment is `--voxel-fallback`, explicitly marked as lossy.

## 2026-05-25 - Draft 04 Voxel Fallback Crash

Command: `batch_retopo.py --quality draft --object Merged_G9o.081 --execute --repair-manifold --voxel-fallback --voxel-divisions 100`.

Result: Blender crashed with large allocation failures.

Diagnosis:

- Object scale is `(0.0063, 0.0063, 0.0063)`.
- World dimensions are about `1.166 x 0.385 x 0.197`.
- Local mesh size is about `185.157 x 61.103 x 31.292`.
- The voxel size was calculated from world dimensions but voxel remesh works on
  local mesh data. That made the voxel grid far too dense.

Lesson: automated retopo must apply scale on the duplicate before any
scale-sensitive operator such as Voxel Remesh or Quadriflow.

Follow-up after applying scale on the duplicate:

- `--voxel-fallback --voxel-divisions 100` no longer crashed immediately, but
  exceeded a 10 minute timeout.
- The next experiment should separate voxel calibration from Quadriflow by using
  `--voxel-only` at lower divisions such as 30 or 40.
- A later doc pass found that the first `--voxel-only --voxel-divisions 30`
  command did not actually propagate the CLI division setting; it used default
  divisions instead. This was fixed in `batch_retopo.py`.

## 2026-05-25 - Voxel Calibration 30 Small Mesh

Command: `batch_retopo.py --quality draft --object Merged_G9o.081 --voxel-only --voxel-divisions 30 --render-qa`.

Result before the CLI propagation fix:

- Voxel remesh succeeded in 0.977 seconds.
- Result: 3,216 vertices, 3,214 faces, all quads.
- Recorded voxel size was `0.014581096172332764`, showing it was not true
  30-division output.
- Visual QA: major silhouette survives, but folds and edge cuts are visibly
  softened. This is a useful coarse fallback but not an accepted final topology.

Corrected rerun:

- Voxel remesh succeeded in 1.173 seconds.
- True `--voxel-divisions 30` produced 504 vertices and 502 all-quad faces.
- Visual QA: too coarse for quality; keep only as a lower bound.

## 2026-05-25 - Draft 06 Voxel 30 Plus Quadriflow Small Mesh

Command: `batch_retopo.py --quality draft --object Merged_G9o.081 --execute --repair-manifold --voxel-fallback --voxel-divisions 30 --render-qa`.

Result:

- Initial Quadriflow attempt failed.
- Voxel Remesh succeeded in 1.271 seconds with voxel size `0.0388829231262207`.
- Quadriflow after voxel succeeded in 6.47 seconds.
- Result: 4,853 vertices, 4,846 faces, all quads.
- Candidate saved to `runs/draft_06_voxel30_quad_small/candidate.blend`.

Visual judgement:

- This proves the fallback route works mechanically.
- It is too lossy for final acceptance on cloth/sleeve details.
- Next step should try moderate voxel divisions, probably 40-60, and compare
  source/result renders side by side.

## 2026-05-25 - QuadRemesher Focus Pass

Goal: test the local QuadRemesher add-on as the next primary capability.

Findings:

- The add-on's full Blender UI registration prints a preferences `KeyError` in
  factory-startup/headless mode, but class and scene property registration occur
  before the error. A dedicated headless runner can still call the engine.
- Sphere smoke test succeeded: target 1,000 produced 854 all-quad faces in
  1.517 seconds.
- `Merged_G9o.081`, target 8,000/adaptive 50: succeeded in 26.651 seconds,
  producing 10,391 faces with 10,377 quads and 14 triangles. Visual quality is
  much better than voxel fallback.
- `Merged_G9o.081`, target 20,000/adaptive 70: succeeded in 33.721 seconds,
  producing 25,380 faces with 25,366 quads and 14 triangles. Current
  quality-priority baseline for the small mesh.
- `Merged_G9o.086`, target 30,000/adaptive 60: succeeded in 72.124 seconds,
  producing 29,865 all-quad faces. Current baseline for the large body mesh.

Lesson: QuadRemesher should become the preferred first-pass strategy when the
engine is available. Built-in Quadriflow remains a fallback only after manifold
preparation, and voxel fallback should be treated as lossy emergency repair.

Implementation note: after these runs, `quadremesher_smoke.py` was adjusted to
manual-register only the headless classes and scene props, avoiding the UI
preferences traceback from `addon_utils.enable()` in factory-startup sessions.

## 2026-05-25 - Feature Guidance Research

Goal: find whether Blender's internal angle-based sharp-edge detection can feed
QuadRemesher's guide channels for better crease and turning-face preservation.

Local findings:

- Blender 5.1 exposes `mesh.set_sharpness_by_angle`,
  `object.shade_smooth_by_angle`, and Quadriflow's `use_preserve_sharp`.
- QuadRemesher writes `UseIndexedNormals`, `UseMaterialIds`, and
  `AutoDetectHardEdges` into the engine settings file.
- The most plausible combined route is: mark or manually correct sharp/region
  guides in Blender, then run QuadRemesher with normals/material guides.

Experiments on `Merged_G9o.081`:

- Feature scan: 35 degrees marks 1,078 sharp edges, only 0.0747% of all edges;
  45 degrees marks 598 sharp edges.
- Baseline `20k/adaptive70`: 33.721 seconds, 25,380 faces, 14 triangles.
- `35deg + UseNormals + AutoHardOff`: 43.187 seconds, 24,390 faces,
  92 triangles. Rendered silhouette is nearly identical to baseline.
- `35deg + UseNormals + AutoHardOn`: 42.159 seconds, 24,579 faces,
  140 triangles.
- `45deg + UseNormals + AutoHardOff`: 38.156 seconds, 25,348 faces,
  90 triangles.

Lesson: raw Blender angle-marked normals connect to QuadRemesher, but they do
not beat the current baseline as an automatic default. Treat angle-marked
sharpness as a seed for a guide-edit checkpoint. The next promising route is
material/face-region guidance plus optional normals splitting on confirmed
crease loops.

## 2026-05-25 - Task-Specific Route Router

Goal: stop treating all dense meshes as the same retopology problem. Add
object-specific routing for hard/soft, thick/thin, tube/panel/body/scan-like
objects.

Implementation:

- `mesh_stats` now emits `shape_metrics`, `route_scores`, and
  `recommended_routes`.
- New classification roles include `thin_cloth_or_garment`,
  `thin_cloth_or_shell`, and `tubular_soft_or_cloth`.
- `strategy.build_strategy` now carries route scores and route-specific
  alternatives into the generated plan.
- Added `docs/TASK_SPECIFIC_ROUTES.md`.

Probe results:

- `Merged_G9o.081`: classified as `tubular_soft_or_cloth`; tube score `1.0`,
  cloth panel score `0.9`, thin shell score `0.665`. Recommended routes:
  `tube_ring_sweep`, `retopo_planes_or_panel_segmentation`,
  `quadremesher_baseline`, and `easypatch_local_repair`.
- `Merged_G9o.086`: classified as `organic_body`; organic body score `0.75`.
  Recommended routes: `template_transfer_or_quadremesher_organic`,
  `quadremesher_baseline`, and `easypatch_local_repair`.

Lesson: the current two test objects should diverge immediately. `.081` is a
garment/tube/panel problem; `.086` is closer to an organic body/template
problem. The next experiments should be route-specific instead of only changing
QuadRemesher settings.

## 2026-05-25 - Phase Report Generator and UV-0 Inventory

Goal: begin implementation from the roadmap with visible acceptance reports and
the first UV planning pass.

Implementation:

- Added `scripts/generate_phase_report.py`.
- Added `addon/grace_agent_retopo/uv_analysis.py`.
- Added `addon/grace_agent_retopo/uv_guides.py`.
- Added `scripts/uv_probe.py`.
- Added `scripts/uv_seam_plan.py`.
- Generated `reports/phase_00_project_harness.html`.
- Generated `reports/phase_05_uv_inventory_and_plan.html`.

UV-0 findings:

- `Merged_G9o.081`: 0 UV maps, 0 image-texture material evidence. Recommended
  UV routes: tube cylindrical strip unwrap, cloth panel island unwrap, and thin
  shell outer/inner/sidewall unwrap.
- `Merged_G9o.086`: 0 UV maps, 0 image-texture material evidence. Recommended
  UV route: template UV transfer or hidden-back body seams.

Seam-plan findings:

- `.081`: candidate seams are hidden-side longitudinal tube seam, cloth panel
  boundary seams, tube end-loop islands, thin-shell sidewall seams, with folds
  treated as density/stretch guides rather than seams.
- `.086`: candidate seam strategy is body template UV transfer or hidden-back
  body seams.

Agent visual check:

- Existing `.081` QuadRemesher 20k/adaptive70 renders preserve the large garment
  silhouette and sleeve/fold forms well enough to validate the report loop.
- For UV, `.081` should not be unwrapped by blind angle seams. Its seams should
  follow sleeve hidden sides, panel boundaries, cuffs, collar, and hem-like
  semantic borders.

Lesson: the HTML report loop is executable, and UV planning can begin before
unwrap execution because the route classifier already predicts island structure.
Next step: UV seam guide overlay and checker QA on an accepted retopo candidate.

## 2026-05-25 - UV Seam Guide Overlay

Goal: make UV seam planning visible enough for manual guide checkpoints and
HTML acceptance reports.

Implementation:

- Added `scripts/uv_seam_overlay.py`.
- Updated `scripts/generate_phase_report.py` to accept `--overlay-json`.
- Regenerated `reports/phase_05_uv_inventory_and_plan.html` with overlay
  render paths and guide-edge counts.

Results:

- `.081` boundary guide edges: 169.
- `.081` 45-degree sharp-angle guide edges: 598.
- First pass created edge-only overlay meshes; the objects existed but rendered
  too faintly to be useful.
- Second pass converts guide edges into bevelled 3D curves, gives them
  high-contrast materials, and lifts them slightly along vertex normals. The
  guides are now visible in the top and three-quarter report views.

Lesson: acceptance-report overlays must be renderable geometry, not helper edge
data. UV automation should use geometry guides as evidence, then apply a
semantic/manual filter before unwrap.

## 2026-05-25 - Source Candidate Visual Compare

Goal: add repeatable visual QA between a source mesh and a retopology candidate.

Implementation:

- Added `scripts/visual_compare.py`.
- Extended `scripts/generate_phase_report.py` with `--compare-json`.
- Generated `reports/phase_02_visual_compare_small_20000_adaptive70.html`.

Results:

- Compared `Merged_G9o.081_QRTEST` with
  `Retopo_Merged_G9o.081_QRTEST`.
- Mean absolute RGB difference across fixed views: `0.000409`.
- Mean changed-pixel ratio: `0.001862`.
- Difference heatmaps concentrate on opening borders, sleeve wrinkles, panel
  edges, and high-frequency fold ridges.

Agent visual check:

- Source and candidate silhouettes align closely.
- The current 20k/adaptive70 QuadRemesher candidate remains the visual baseline.
- Local repair should focus on openings, fold-sensitive seams, and UV guide
  zones rather than replacing the global baseline.

Lesson: pixel heatmaps are regression evidence, not final truth. They are most
useful when the agent compares multiple candidates and watches for rising error
around semantically important regions.

## 2026-05-25 - Large Organic Visual Compare

Goal: run the same visual QA harness on the large organic/body-like test mesh.

Implementation:

- Reused `scripts/visual_compare.py` on
  `quadremesher_large_30000_adaptive60/quadremesher_candidate.blend`.
- Generated `reports/phase_02_visual_compare_large_30000_adaptive60.html`.

Results:

- Compared `Merged_G9o.086_QRTEST` with
  `Retopo_Merged_G9o.086_QRTEST`.
- Mean absolute RGB difference across fixed views: `0.000282`.
- Mean changed-pixel ratio: `0.001002`.
- Difference heatmaps concentrate on silhouettes and subtle wrinkle/detail
  bands.

Lesson: the same report and pixel-QA harness now covers both current test
objects. `.081` remains garment/tube/panel; `.086` remains organic/template.

## 2026-05-25 - Nightly Progress Dashboard

Goal: provide a single morning entry point for the overnight run.

Implementation:

- Added `scripts/generate_report_index.py`.
- Generated `reports/nightly_progress_dashboard.html`.

Results:

- The dashboard links all phase reports.
- It extracts report titles, status labels, summaries, and first preview images.
- It lists the latest experiment-index rows and key JSON artifacts.

Lesson: batch agent development needs a top-level progress page in addition to
per-phase acceptance reports.

## 2026-05-25 - Add-on UV Plan Operator

Goal: promote UV inventory and seam-plan generation into the add-on UI.

Implementation:

- Added `GRACE_AGENT_RETOPO_OT_uv_plan`.
- Added `Plan UV` to the `Grace Agent Retopo` sidebar panel.

Verification:

- Add-on register/unregister smoke passed in Blender 5.1.1.
- `bpy.ops.grace_agent_retopo.uv_plan()` passed on
  `GraceSwat_MetaHuman_RetopoTest.blend`.
- Smoke output:
  `runs/addon_uv_plan_smoke/20260525_032838/uv_inventory.json` and
  `runs/addon_uv_plan_smoke/20260525_032838/uv_seam_plan.json`.

Lesson: stabilized research scripts should be promoted into add-on operators
early so the project stays plugin-shaped, not just script-shaped.

## 2026-05-25 - Add-on UV Overlay Operator

Goal: expose renderable UV seam-guide overlays through the add-on UI.

Implementation:

- Added `addon/grace_agent_retopo/uv_overlay.py`.
- Rewrote `scripts/uv_seam_overlay.py` to call the shared module.
- Added `GRACE_AGENT_RETOPO_OT_uv_overlay`.
- Added `UV Sharp Angle`, `QA Resolution`, and `Render UV Guides` to the panel.

Verification:

- Add-on registration smoke passed.
- `bpy.ops.grace_agent_retopo.uv_overlay()` passed on active
  `Merged_G9o.081`.
- Smoke output:
  `runs/addon_uv_overlay_smoke/20260525_033249/uv_seam_overlay_report.json`.

Results:

- Boundary guide edges: 169.
- 45-degree sharp-angle guide edges: 598.

Lesson: UV guide planning is now a plugin-facing workflow: plan guides, render
guides, inspect, then later convert accepted guides into real seams and unwraps.

## 2026-05-25 - UV Baseline Unwrap Small

Goal: run a first real unwrap on the accepted `.081` retopo candidate and check
it with a checker material.

Implementation:

- Added `scripts/uv_unwrap_baseline.py`.
- Extended `scripts/generate_phase_report.py` with `--uv-unwrap-json`.
- Generated `reports/phase_06_uv_unwrap_baseline_small.html`.

Results:

- Boundary seams: 204.
- 60-degree angle seams: 91.
- Total seams: 295.
- UV coordinates: 101,506.
- UV outside 0-1 ratio: 0.0.
- Blender unwrap completed.

Agent visual check:

- Mechanically successful but visually rejected.
- Checker density fragments around torso, shoulder, and sleeve transitions.
- Broad areas are poorly balanced against high-curvature transition zones.

Lesson: boundary plus angle seams are a useful baseline failure, but not a real
solution. Next UV attempt must convert semantic guide candidates into seams:
hidden tube sides, panel boundaries, cuffs, collar, and hems.

## 2026-05-25 - Render Isolation and Component Probe

Goal: fix visual QA contamination and test connected components as a first UV
region split.

Implementation:

- Updated `qa_render.render_views()` to temporarily hide unrelated scene
  geometry and restore visibility afterward.
- Added `scripts/component_probe.py`.
- Reran seam-overlay and checker-unwrap reports after the render isolation fix.

Results:

- Isolated `.081` seam overlay no longer includes unrelated scene meshes.
- Isolated UV checker render confirms the baseline unwrap is still visually
  rejected.
- Component probe on `Retopo_Merged_G9o.081_QRTEST` found 12 connected
  components.
- Largest component has 25,201 faces and 0 boundary edges.
- The other 11 components are tiny sliver/island artifacts under 31 faces.

Lesson: render isolation is mandatory for trustworthy visual reports. Connected
components are useful for artifact detection, but not enough for semantic
cloth/body UV regions.

## 2026-05-25 - Tiny Component Cleanup

Goal: test conservative post-cleanup of tiny connected components.

Implementation:

- Added `scripts/remove_tiny_components.py`.

Results:

- Deleted 11 connected components under 100 faces.
- Deleted 179 faces.
- Candidate changed from 25,380 faces to 25,201 faces.
- Visual compare after cleanup: mean absolute RGB difference `0.000438`,
  changed-pixel ratio `0.001937`.
- Previous uncleaned baseline: mean absolute RGB difference `0.000409`,
  changed-pixel ratio `0.001862`.

Agent visual check:

- Large silhouette remains stable.
- Tiny artifact components disappear.
- Global pixel score rises slightly, which is acceptable for cleanup when the
  removed geometry is isolated artifact detail.

Lesson: tiny-component cleanup is a useful post-processing route, but should be
guarded by object semantics so it does not remove deliberate separate parts.

## 2026-05-25 - Boundary Loop Probe

Goal: test whether existing boundary loops can anchor semantic UV seams.

Implementation:

- Added `scripts/boundary_loop_probe.py`.

Results:

- Uncleaned `.081` QuadRemesher candidate has 204 boundary edges grouped into
  11 boundary loops.
- The loops are tiny closed loops near artifact islands, not cuff/collar/garment
  opening loops.
- After tiny-component cleanup, boundary edges drop to 0 and boundary loops drop
  to 0.

Agent visual check:

- Boundary overlay appears only around artifact fragments.
- The visible opening-like forms on the cleaned candidate are closed/remeshed
  surfaces, not usable mesh boundary loops.

Lesson: boundary-loop detection is useful for artifact diagnosis, but cannot
recover semantic garment openings after this global remesh. UV seam planning
must reconstruct seams from geometry/semantic guides instead of relying on
existing open boundaries.

## 2026-05-25 - Source Boundary Loop Probe

Goal: check whether original source boundaries can provide semantic guides
before global remeshing closes or distorts them.

Results:

- Source `Merged_G9o.081` has 169 boundary edges.
- Those edges form 28 boundary chains/components.
- The largest chains have 33, 33, 22, and 21 edges.
- They are fragmented open chains, not clean closed loops.

Comparison:

- The uncleaned retopo candidate has 204 boundary edges, but they are tiny
  artifact loops.
- The tiny-component-cleaned candidate has 0 boundary edges.

Agent visual check:

- Source boundary evidence appears around the same left/right garment transition
  zones that later become artifact loops in the retopo candidate.
- This means source boundary information is real, but must be clustered and
  completed into semantic guide regions before remeshing.

Lesson: extract boundary-chain evidence from the source before global remesh.
The next route should cluster source boundary chains and transfer those guides
into material/normal/density constraints for QuadRemesher or later UV seams.

## 2026-05-25 - Report and Plugin Cleanup

Goal: stop pure exploration, produce a user-facing report, and package the
current add-on prototype.

Implementation:

- Added `docs/RESEARCH_REPORT_2026-05-25.md`.
- Added `reports/research_summary_2026-05-25.html`.
- Added `docs/PLUGIN_STATUS.md`.
- Added `INSTALL.md`.
- Added `addon/README.md`.
- Added `scripts/package_addon.ps1`.
- Added `dist/README.md`.
- Updated `README.md`.
- Updated `scripts/generate_report_index.py` to include research summaries.

Results:

- Generated `dist/grace_agent_retopo_0.1.0_20260525_094822.zip`.
- Verified the zip only contains the clean `grace_agent_retopo/` add-on package.
- Blender register/unregister smoke passed after cleanup.

Lesson: the project is now ready to move from research harness into controlled
v0.1 plugin development. Keep reports and experimental scripts, but ship only
the add-on package to Blender.

## 2026-05-25 - Strategy Comparison Example Project

Goal: give the user a hands-on example project with different retopology
strategies arranged side by side, plus a readable visual comparison page.

Implementation:

- Added `scripts/build_strategy_comparison_example.py`.
- Generated `examples/strategy_comparison/GraceRetopo_StrategyComparison.blend`.
- Generated `examples/strategy_comparison/strategy_comparison.html`.
- Copied seven per-strategy render assets into
  `examples/strategy_comparison/assets/`.
- Generated `strategy_comparison_manifest.json` and a local README.
- Updated the project README to put the example project first.

Results:

- The example includes Source, Voxel 30, QuadRemesher 8k, QuadRemesher 20k,
  Sharp 35 + QR, Tiny Cleanup, and UV Baseline.
- The HTML report is the main quick-reading surface: each column has text above
  its rendered result image.
- The `.blend` contains the actual comparison meshes arranged in one row for
  direct Blender inspection and add-on testing.

Agent visual check:

- The generated preview image shows the side-by-side mesh row and confirms the
  candidates are loaded and arranged.
- Text labels in Workbench render are less reliable than the HTML report, so the
  HTML page is the preferred visual acceptance artifact for this step.

Lesson: ship example projects with both a real `.blend` and a stable HTML
comparison board. Blender scene text is useful interactively, but HTML is much
better for dense side-by-side explanation.

## 2026-05-25 - Manual QuadRemesher Guide Stage

Goal: turn the user-proposed route into plugin behavior: Agent prepares
QuadRemesher guidance, the user fixes only the semantic mistakes, then the
guided remesh runs with material/normal guidance.

Implementation:

- Added `quadremesher_guides.py`.
- Added `Prepare QR Guides` to the Blender panel.
- Added `qr_guide_angle` and `qr_guide_boundaries` settings.
- Strategy plans now include `manual_quadremesher_guidance` before validation.
- `AGRT_Guide_*` materials are treated as a signal to enable QuadRemesher
  material and normal guidance.

Expected workflow:

1. Select source mesh.
2. Run `Prepare QR Guides`.
3. Human reviews `AGRT_GUIDE_*`, keeps true semantic turns, removes noise, and
   adds missing seam/sharp/material marks.
4. Select the guide object and run `Plan Retopo` or `Batch Retopo`.

Lesson: the reliable route is not pure auto-remesh. It is agent-prepared
guidance plus a very small human semantic correction pass before QuadRemesher.

## 2026-05-25 - Self-contained Example With Plugin and Guides

Goal: fix the example project so it is genuinely usable without hunting for
the add-on or separately generated guide files.

Implementation:

- Updated the guide generator to create visible curve overlays:
  `AGRT_GUIDE_LINES_*` and `AGRT_BOUNDARY_LINES_*`.
- Regenerated the `.081` manual QuadRemesher guide stage.
- Rendered `manual_qr_guides_three_quarter.png`.
- Updated the strategy-comparison example builder to copy:
  - latest plugin zip into `examples/strategy_comparison/plugin/`
  - add-on source copy into `examples/strategy_comparison/plugin/grace_agent_retopo/`
  - generated guide blend/report/preview into `examples/strategy_comparison/guides/`
- Updated the example HTML and README to point directly at those files.

Results:

- `guides/manual_quadremesher_guides.blend` contains:
  - `AGRT_GUIDE_Merged_G9o.081`
  - `AGRT_GUIDE_LINES_Merged_G9o.081`
  - `AGRT_BOUNDARY_LINES_Merged_G9o.081`
- The guide report records 598 angle guide edges, 169 boundary guide edges, and
  117 non-manifold risk edges.

Lesson: every hands-on example must include installable tooling and a concrete
pre-generated intermediate state, not just final result comparisons.

## 2026-05-25 - Feature Curve Lab Prototype

Goal: test the revised multi-scale guide strategy instead of the earlier raw
sharp-edge fragmentation.

Implementation:

- Added `feature_curve_lab.py`.
- Added a `Feature Curve Lab` button to the Blender panel.
- Used `Merged_G9o.081` as the high-frequency source and
  `Retopo_Merged_G9o.081_QRTEST` as the low-frequency QuadRemesher reference.
- Matched low-frequency feature points to nearby high-frequency points.
- Traced persistent low-frequency structures into editable `AGRT_CURVE_*`
  curves and `AGRT_GUIDE_HEAD_*` continuation handles.
- Generated `examples/feature_curve_lab/` with a blend file, report, renders,
  and HTML explanation.

Results:

- High-frequency feature points: 1,364.
- Low-frequency feature points: 387.
- Persistent matched points: 386.
- Candidate curves after length filtering: 8.

Agent visual check:

- The result now reads as meaningful opening/sleeve-boundary candidates rather
  than broken dots and short random edges.
- It still does not solve semantic fold tracing across cloth surfaces. The next
  required operator is a stateful path-growth step from a selected guide head.

Lesson: the route is valid. Low frequency should decide survival; high
frequency should correct placement. The user-facing workflow should now center
on interactive curve growth and curve role classification for remesh/UV reuse.

## 2026-05-25 - Guide Segment Growth Prototype

Goal: implement the first real human-agent guide loop.

Implementation:

- Added persistent point storage to Feature Curve Lab outputs.
- Added fallback recovery from visible persistent point-cloud splines so older
  examples remain usable.
- Added `Grow Guide Segment` to the Blender panel.
- Added `Growth Radius %` and `Growth Steps` settings.
- Added curve/head state fields for `needs_review`, growth count, confidence,
  and whether a manual head correction was consumed.

Smoke test:

- Input: `examples/feature_curve_lab/GraceRetopo_FeatureCurveLab.blend`.
- Selected: `AGRT_CURVE_001_REMESH_GUIDE` and `AGRT_GUIDE_HEAD_001`.
- Output: `runs/feature_curve_growth_smoke_v3/20260525_134549/`.

Results:

- Appended 4 growth points.
- Growth confidence: 0.640639.
- Final state: `needs_review`.
- Copied the grown example into `examples/feature_curve_lab/growth/`.

Agent visual check:

- The first QA preview chose the wrong source mesh because the scene contains a
  larger body mesh. The preview selector now chooses the non-AGRT mesh closest
  to the active guide head.
- The corrected preview shows the new segment still near the garment opening
  candidate, with no jump to unrelated geometry.

Lesson: the supervised growth loop is viable. The next improvements are
undo-last-segment, user-pinned target points, stronger tangent/adjacency
scoring, and a close-curve operator.

## 2026-05-25 - QuadRemesher Wrapped Inside Grace Retopo

Goal: keep the user inside the Grace Retopo panel for the remesh stage instead
of forcing a switch to the QuadRemesher UI.

Implementation:

- Added `quadremesher_adapter.py` to load the local QuadRemesher add-on package
  and call its engine loop directly.
- Added panel settings for target quad count, adaptive size, material guidance,
  normal/sharp guidance, auto hard-edge detection, curve projection radius, and
  timeout.
- Added `5 执行重拓扑`.
- Added curve role buttons: `给 QR`, `给 UV`, `两者`, `废弃`.
- Projected accepted `AGRT_CURVE_*` curves onto a duplicate source mesh as
  material regions, sharp edges, and seams before running QuadRemesher.
- Updated the Blender startup shim so the add-on is truly enabled through
  Blender's add-on system; the manual registration path is now only a fallback.

Smoke tests:

- Registration test: `addon_utils.check("grace_agent_retopo") == (True, True)`.
- Operator smoke on a cube target: QuadRemesher produced
  `AGRT_QR_RESULT_Cube` with 240 quad faces.
- Curve-guided smoke: one `AGRT_CURVE_001_BOTH` was detected and projected,
  marking 3 source edges before QuadRemesher produced a result.
- Zero-start example check: the practice blend still has 0 generated `AGRT_`
  objects, high source active, low QR reference selected, and the new remesh
  operator registered.

Lesson: the correct UX is now one panel, one staged flow. QuadRemesher remains
an engine dependency for this slice, but the user-facing operation is owned by
Grace Retopo. The next step is improving curve-to-surface projection from
nearest-edge marking into a true surface path solve and adding a manual
pin/close-curve control.

## 2026-05-25 - Supervised QR QA With Surface Paths

Goal: run the real zero-start example through the supervised flow and replace
nearest-edge curve projection with a surface-adjacency path solve.

Implementation:

- Added `Pin 橙色头为下一点`, `闭合当前线`, and `结束当前线` to the Grace
  Retopo panel.
- Added curve completion state fields for open/closed finished guide lines.
- Changed QR guide projection from nearest edge sampling to projected mesh
  vertices plus weighted surface adjacency paths.
- Added `scripts/run_supervised_workflow_qa.py` to run the full supervised
  workflow and generate a Chinese HTML QA report.
- Updated the Chinese usage HTML so the main path stays inside the Grace
  Retopo panel.

Validation:

- Input: `examples/feature_curve_lab/GraceRetopo_从零开始练习.blend`.
- Flow: sample clouds, generate candidates, find head, pin head, grow one
  segment, finish current line, mark as both, run QuadRemesher.
- Output: `reports/phase_09_supervised_qr_qa.html`.
- Latest run: `runs/supervised_workflow_qa/20260525_153328/`.
- Candidate curves: 8.
- Curve projection method: `surface_adjacency_path`.
- Curve-marked surface edges: 544.
- Fallback edges: 0 across all curves in the final QA run.
- QR result: `AGRT_QR_RESULT_高模源网格_Merged_G9o.081`.
- Result stats: 18,331 faces, 17,693 quads, 617 triangles.
- QA renders: 16 PNGs covering source high mesh, QR result, guide overlay,
  and combined views from front/side/top/three-quarter.

Lesson: the one-panel supervised loop is now demonstrably runnable from an
empty practice file. The surface path solve is no longer just a nearest-edge
proxy; the QA report records path edges per curve and exposes fallback count.

## 2026-05-25 - Beveled Cube Guidance Smoke

Goal: answer whether generated AGRT lines can actually feed QuadRemesher on a
simple controlled model.

Implementation:

- Added `scripts/run_beveled_cube_guidance_smoke.py`.
- The script creates a new cube, applies bevel, applies simple subdivision,
  triangulates the high mesh, then creates a lower-frequency beveled cube
  reference for feature persistence.
- It runs a baseline QuadRemesher pass without AGRT curves, then a guided pass
  with the accepted AGRT curve.
- It writes a Chinese HTML visual report plus the `.blend` scene.
- Added a safety gate: generated candidate curves start with
  `agrt_curve_role_user_set = False`; QuadRemesher only consumes curves after
  the user presses a role button.

Validation:

- Latest run: `runs/beveled_cube_guidance_smoke/20260525_165724/`.
- High feature points: 168.
- Low feature points: 48.
- Persistent points: 48.
- Candidate curves: 1.
- Accepted curve: `AGRT_CURVE_001_BOTH`.
- Projection method: `surface_adjacency_path`.
- Surface path edges: 98.
- Fallback edges: 0.
- Baseline QR result: 1,350 faces, 1,350 quads.
- Guided QR result: 1,960 faces, 1,720 quads.

Lesson: the technical chain is real: an accepted AGRT curve becomes material /
sharp / seam guidance before QuadRemesher and visibly changes the result. The
test also showed why supervision is necessary: a technically valid candidate
can still be a bad semantic guide, so unreviewed generated lines must not enter
QR automatically.
