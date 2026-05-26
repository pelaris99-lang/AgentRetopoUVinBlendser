# Step-by-Step Development Roadmap

Date: 2026-05-25

## Goal

Build the Grace Agent Retopo plugin as a staged production system:

1. classify assets;
2. choose route-specific topology and UV plans;
3. generate editable guides;
4. run candidates;
5. perform metric QA and agent visual QA;
6. produce an HTML acceptance report for each stage.

## Acceptance Rule

Every phase ends with an HTML report using
`docs/templates/phase_acceptance_report.html`.

Each report must include:

- phase status: `accepted`, `needs_manual_guide`, `needs_retry`, or `rejected`;
- what changed;
- exact commands or UI actions used;
- source and candidate mesh stats;
- fixed-view renders;
- my visual inspection notes;
- metric QA;
- risks and next actions.

## Phase 0 - Project Harness and Evidence Loop

Status: mostly complete.

Purpose:

- make experiments repeatable;
- keep source assets untouched;
- generate run folders, JSON reports, renders, and markdown records.

Implementation:

1. Maintain `scripts/run_scene_probe.py`.
2. Maintain `scripts/batch_retopo.py`.
3. Maintain run folder layout.
4. Keep experiment records under `docs/experiments/`.
5. Add HTML report template and later report generator.

Agent visual check:

- confirm source and candidate renders exist in front, side, top, and
  three-quarter views;
- inspect whether renders are framed, nonblank, and visually comparable;
- write a short visual judgement into the report.

User acceptance report:

- `reports/phase_00_project_harness.html`

Exit criteria:

- dry-run and probe work on the GraceSwat test scene;
- report template exists;
- run folders are reproducible.

## Phase 1 - Asset Identity and Route Classifier

Purpose:

- identify what each mesh is before retopology.

Implementation:

1. Read object, collection, folder, material, texture, UV, and bone names.
2. Compute geometry metrics:
   - dimensions;
   - shape ratios;
   - boundary and nonmanifold counts;
   - triangle/quad/ngon ratios;
   - route scores.
3. Render thumbnails for LLM visual classification.
4. Merge naming, geometry, and vision into:
   - semantic type;
   - geometry type;
   - route scores;
   - route recommendations.

Agent visual check:

- inspect source renders and label visible asset type;
- compare my visual label against naming and geometry labels;
- flag mismatches such as "named body but visually cloth".

User acceptance report:

- `reports/phase_01_asset_classifier.html`

Exit criteria:

- `.081` routes as garment/tube/panel;
- `.086` routes as organic body/template;
- report explains why each route was chosen.

## Phase 2 - Retopo Baseline Engine

Purpose:

- establish reliable global retopo baselines before custom routes.

Implementation:

1. Formalize QuadRemesher adapter.
2. Keep Quadriflow fallback.
3. Keep voxel/sharp remesh as proxy/manifold fallback only.
4. Add shrinkwrap/data-transfer finishing pass.
5. Record source/result mesh health.

Agent visual check:

- inspect silhouette preservation;
- inspect visible folds, openings, borders, and large forms;
- compare baseline vs candidate in fixed views;
- reject candidates that only pass numeric stats but visually damage forms.

User acceptance report:

- `reports/phase_02_retopo_baselines.html`

Exit criteria:

- one accepted baseline candidate for `.081`;
- one accepted baseline candidate for `.086`;
- each candidate has JSON, renders, stats, and visual judgement.

## Phase 3 - Guide Generation and Manual Checkpoint UX

Purpose:

- let the user correct guides instead of hand-retopologizing.

Implementation:

1. Generate candidate guide overlays:
   - panel boundaries;
   - tube centerlines;
   - ring samples;
   - sharp/crease loops;
   - density maps;
   - UV seam candidates.
2. Display guides in Blender.
3. Add accept/edit/reject guide states.
4. Save guide data as custom attributes or sidecar JSON.

Agent visual check:

- inspect whether guides sit on visible seams, cuffs, hems, borders, and hidden
  UV seam locations;
- flag guide clutter or missing critical loops.

User acceptance report:

- `reports/phase_03_guide_checkpoint.html`

Exit criteria:

- guide overlays can be generated for `.081`;
- user can manually correct guide candidates;
- corrected guides can be reused by a route runner.

## Phase 4 - Route-Specific Retopo Prototypes

Purpose:

- outperform generic global remesh where object type is clear.

Priority order:

1. tube ring sweep for sleeves/tubes;
2. RetopoPlanes/panel harness for cloth;
3. EasyPatch-style local repair;
4. hard-surface guide route;
5. template transfer route.

Implementation:

1. Build `tube_route.py`.
2. Build RetopoPlanes node-group harness.
3. Build local patch repair detector and patch runner.
4. Build route-specific QA metrics.

Agent visual check:

- tube route: inspect ring alignment, twist, end loops, and sleeve silhouette;
- panel route: inspect seams, panel borders, fold density, and no front/back
  merging;
- patch repair: inspect local replacement region and boundary continuity.

User acceptance reports:

- `reports/phase_04a_tube_ring_sweep.html`
- `reports/phase_04b_panel_route.html`
- `reports/phase_04c_local_patch_repair.html`

Exit criteria:

- at least one route-specific candidate beats the global baseline on its target
  subproblem;
- failures are documented with next route choices.

## Phase 5 - Auto UV Inventory and UV Planner

Purpose:

- start UV automation from the same semantic and guide data.

Implementation:

1. Build `uv_analysis.py`.
2. List existing UV maps, materials, images, UDIM hints, and texture names.
3. Generate `uv_plan.json`.
4. Generate seam candidates from:
   - panel boundaries;
   - tube hidden-side seams;
   - hard-surface material boundaries;
   - body template regions;
   - hair card strips.

Agent visual check:

- inspect candidate seam overlays;
- judge whether seams are hidden or acceptable;
- flag visible cuts across faces, front torso, prominent folds, or hero details.

User acceptance report:

- `reports/phase_05_uv_inventory_and_plan.html`

Exit criteria:

- UV route recommendation exists for `.081` and `.086`;
- no unwrap is accepted without seam-plan QA.

## Phase 6 - Auto UV Candidate and UV QA

Purpose:

- generate usable UVs and prove they are usable with visual evidence.

Implementation:

1. Mark seams from guide data.
2. Run Blender unwrap baseline.
3. Add route-specific unwrap:
   - cylindrical tube unwrap;
   - cloth panel flattening;
   - hard-surface planar/material unwrap;
   - template UV transfer.
4. Pack islands.
5. Render checker previews.
6. Compute stretch, texel density, overlap, and packing metrics.

Agent visual check:

- inspect checker pattern for stretching;
- inspect seam locations on visible views;
- inspect island organization preview;
- compare UV route with semantic route.

User acceptance reports:

- `reports/phase_06a_uv_baseline.html`
- `reports/phase_06b_route_specific_uv.html`

Exit criteria:

- accepted UV candidate has checker renders, stretch metrics, and seam
  visibility judgement;
- rejected UVs include a clear reason and next seam-plan adjustment.

## Phase 7 - Batch Orchestration and Learning Loop

Purpose:

- make the workflow useful for asset folders, not only one object.

Implementation:

1. Add batch job runner.
2. Add resumable run state.
3. Add stop conditions:
   - low classifier confidence;
   - guide ambiguity;
   - topology QA failure;
   - UV QA failure.
4. Add HTML batch summary.
5. Add experiment history lookup to avoid repeated failed settings.

Agent visual check:

- inspect batch summary image grid;
- inspect all rejected or warning candidates;
- sample accepted candidates before final report.

User acceptance report:

- `reports/phase_07_batch_orchestration.html`

Exit criteria:

- batch run produces per-object decisions and one readable HTML summary.

## Phase 8 - Interactive Plugin UX and Packaging

Purpose:

- make the system usable inside Blender.

Implementation:

1. Add UI panel:
   - Analyze;
   - Generate Guides;
   - Run Candidate;
   - Generate UV Plan;
   - Run UV Candidate;
   - Open Report.
2. Add progress indicators.
3. Add report viewer/open-folder actions.
4. Package add-on.

Agent visual check:

- inspect UI layout and generated outputs;
- verify no destructive action touches source meshes;
- test a full click-through workflow.

User acceptance report:

- `reports/phase_08_plugin_release_candidate.html`

Exit criteria:

- user can run the full route from Blender UI;
- reports are generated automatically;
- source asset safety rules are enforced.

## Immediate Next Step

Implement Phase 0 report generator:

1. add `reports/` output folder;
2. add `docs/templates/phase_acceptance_report.html`;
3. add a script that fills the template from a JSON run summary;
4. generate the first HTML report from existing probe and QuadRemesher evidence.
