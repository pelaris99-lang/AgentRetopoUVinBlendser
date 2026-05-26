# Engineering Implementation Plan

Date: 2026-05-25

## Direction

Build a Blender add-on with an internal reasoning and guide-generation core.
External plugins are research references or optional adapters. The plugin should
continue to work with only Blender built-ins, while leaving adapter slots for
tools already installed locally.

## Milestone 1 - Analysis and Planning

Status: partially implemented.

Deliverables:

- scene probe;
- object metrics;
- role classification;
- route scores;
- dry-run plans;
- experiment records.

Next work:

- add naming/path/material/texture priors;
- add rendered-thumbnail semantic classification;
- add richer boundary and curvature histograms;
- expose route scores in the interactive UI.

## Milestone 2 - Retopo Baselines

Deliverables:

- QuadRemesher adapter, already proven headless;
- Blender Quadriflow fallback;
- voxel/sharp remesh proxy route;
- shrinkwrap/data transfer finishing pass;
- topology QA renders and metrics.

Next work:

- make QuadRemesher candidate runner a formal adapter;
- record source/result comparison overlays;
- add route presets for organic, cloth, hard-surface, and scan/proxy.

## Milestone 3 - Custom Route Prototypes

Priority routes:

1. tube ring sweep for sleeves, pants legs, straps;
2. RetopoPlanes/panel route harness;
3. EasyPatch-style local repair;
4. hard-surface guide route;
5. template transfer for known body/garment classes.

Deliverables:

- `tube_route.py`;
- `panel_route.py`;
- `patch_repair.py`;
- `template_transfer.py`;
- route-specific QA.

First target:

- `Merged_G9o.081` sleeve/tube portions.

## Milestone 4 - Guide Editing UX

Deliverables:

- visible high/low/persistent feature cloud layers;
- editable `AGRT_CURVE_*` guide candidates;
- movable `AGRT_GUIDE_HEAD_*` continuation handles;
- supervised curve-growth operator that appends one bounded segment and pauses;
- curve role classification: `remesh_guide`, `uv_seam`, `both`, `reject`;
- bake accepted curves into QuadRemesher material/normal/density guides and UV
  seam candidates;
- rerun candidate from edited guides.

Guide types:

- topology guide;
- UV seam guide;
- density guide;
- semantic region guide.

Primary design document:

- `SUPERVISED_FEATURE_CURVE_WORKFLOW.md`

## Milestone 5 - Auto UV Research and Baseline

Deliverables:

- UV inventory;
- UV route planner;
- seam candidate generation;
- Blender unwrap baseline;
- checker/stress QA renders;
- UV experiment log.

Design rule:

- UV runs after topology classification and preferably after retopo candidate
  acceptance. Dense source UV generation is secondary.

## Milestone 6 - Batch Orchestration

Deliverables:

- batch job runner;
- per-object route selection;
- stop conditions;
- HTML/JSON summary;
- resumable runs;
- user approval checkpoints.

## Proposed Module Layout

```text
addon/grace_agent_retopo/
  analysis/
    naming.py
    geometry.py
    vision.py
    uv_analysis.py
  planning/
    route_scores.py
    retopo_plan.py
    uv_plan.py
  guides/
    seams.py
    panels.py
    rings.py
    density.py
  routes/
    quadremesher_adapter.py
    quadriflow_route.py
    tube_route.py
    panel_route.py
    patch_repair.py
    template_transfer.py
  qa/
    topology_qa.py
    uv_qa.py
    render.py
  ui/
    panel.py
    operators.py
```

## Immediate Next Steps

1. Add UV inventory script and report format.
2. Add naming/path/material priors to the current classifier.
3. Prototype tube ring sweep on a duplicated sleeve-like subregion.
4. Inspect RetopoPlanes node-group sockets with a reusable harness.
5. Add checker/UV preview rendering infrastructure.

## Risk Register

- Generic global remesh is insufficient for cloth and tube structures.
- Raw sharp-edge constraints can worsen topology.
- RetopoPlanes automation may be fragile because it is a Geometry Nodes asset.
- Template transfer is powerful but requires template library work.
- Auto UV acceptance needs strong QA; poor UVs can look fine until textured.

## Success Criteria

- The plugin can explain why it selected a route.
- The user edits guides rather than full topology.
- Each object receives route-specific topology and UV plans.
- Batch output includes enough evidence to accept or reject without reopening
  every candidate manually.
