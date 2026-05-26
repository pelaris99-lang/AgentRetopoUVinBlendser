# Supervised Feature Curve Workflow

Date: 2026-05-25

## Design Principle

Grace Agent Retopo should not hide its judgment. The core workflow is a visible,
supervised sequence where the user can inspect, correct, accept, or reject each
intermediate layer before it affects retopology or UVs.

The plugin should behave less like a black-box auto-remesher and more like a
technical assistant that prepares evidence, suggests the next move, and pauses
at exactly the points where human semantic judgment matters.

## Target Loop

```text
classify object
  -> build high/low feature evidence
  -> filter persistent structure
  -> suggest curve seeds
  -> user supervises curve growth
  -> classify curves as retopo guide / UV seam / both / reject
  -> bake accepted curves into QuadRemesher and UV inputs
  -> run candidate
  -> render QA and ask for acceptance
```

## Step 0 - Asset Intake

Visible outputs:

- object card;
- object name/path/material hints;
- triangle/quad count;
- dimensions and thickness estimate;
- open-boundary and non-manifold warning;
- semantic guess such as cloth sleeve, body, hard-surface part, hair strip, or
  unknown.

User controls:

- override semantic type;
- mark object as hard surface, organic, cloth panel, tube, thin shell, thick
  object, scan/proxy, or template candidate;
- choose whether to include the object in batch mode.

Why this matters:

The same feature curve can mean different things on different assets. A sleeve
opening may be both retopo guide and UV seam; a wrinkle line is usually only a
density/flow guide; a hard-surface bevel may be a strict sharp boundary.

## Step 1 - High-Frequency Regularization Pass

Intent:

Create a high-frequency reference that keeps real detail while making feature
sampling less chaotic.

Preferred route:

- use QuadRemesher at near-source or high target density when available;
- otherwise use a conservative Blender proxy pass or the original mesh if the
  object is already stable enough.

Visible outputs:

- high-frequency proxy mesh;
- red high-frequency feature point cloud;
- report showing how many points came from angle, boundary, and non-manifold
  evidence.

User controls:

- feature angle threshold;
- include/exclude boundary points;
- hide high-frequency points below a confidence score;
- mask regions that should not generate guides.

## Step 2 - Low-Frequency Structure Pass

Intent:

Remove small noisy detail so only persistent large structures remain.

Preferred route:

- run QuadRemesher with a strong reduction target;
- or select an existing low-density candidate as the low-frequency reference.

Visible outputs:

- low-frequency proxy mesh;
- blue low-frequency feature point cloud;
- simplification settings;
- large-structure feature counts.

User controls:

- low-frequency target density or proxy ratio;
- low feature angle threshold;
- preserve open boundaries;
- reject a low proxy if it destroys important structure.

## Step 3 - Persistence Filter

Intent:

Keep only features that survive the low-frequency pass, then use high-frequency
points to place them more accurately.

Rule:

Low frequency decides whether a structure exists. High frequency corrects where
that structure should lie.

Visible outputs:

- green persistent point cloud;
- high-to-low match radius;
- rejected high-frequency chatter layer;
- match confidence histogram.

User controls:

- match radius;
- minimum point confidence;
- keep/reject selected persistent clusters;
- manually paint a region as important if the low-frequency pass erased it.

## Step 4 - Curve Seed Proposal

Intent:

Group persistent points into candidate guide curves, but do not assume the first
curve proposal is final.

Visible outputs:

- yellow `AGRT_CURVE_*` candidates;
- orange `AGRT_GUIDE_HEAD_*` handles;
- curve length, closure status, point count, and confidence;
- each curve's `agrt_curve_role` property.

Default curve roles:

| Role | Meaning |
| --- | --- |
| `remesh_guide` | Preserve flow or feature direction during retopo. |
| `uv_seam` | Candidate cut line for later UV unwrap. |
| `both` | Useful for both topology flow and UV island boundary. |
| `reject` | False positive; keep recorded but do not use. |

User controls:

- accept/reject selected curve;
- split curve;
- merge neighboring curves;
- reverse curve direction;
- change curve role;
- move guide head;
- pin start/end points;
- lock a curve so later regeneration cannot overwrite it.

## Step 5 - Supervised Curve Growth

This is the important interaction design.

Each curve is grown in small bounded segments. The plugin never tries to solve
the full semantic curve in one invisible operation.

### State Model

Each curve stores:

```json
{
  "curve_id": "AGRT_CURVE_001",
  "role": "both",
  "state": "needs_review",
  "head_position": [0, 0, 0],
  "tail_position": [0, 0, 0],
  "locked_points": [],
  "last_growth_cost": 0.0,
  "candidate_next_points": [],
  "user_notes": ""
}
```

Allowed states:

| State | Meaning |
| --- | --- |
| `seeded` | Generated from persistent points, not reviewed yet. |
| `needs_review` | Waiting for the user to inspect or move the head. |
| `ready_to_grow` | User accepted the current head direction. |
| `growing` | Operator is adding one bounded segment. |
| `needs_correction` | Growth confidence dropped or direction is ambiguous. |
| `closed` | Curve loop is closed and can become a seam/guide. |
| `accepted` | User accepted it for downstream use. |
| `rejected` | User marked it as false positive. |

### Growth Operator

Button:

```text
Grow Selected Guide Segment
```

Inputs:

- selected `AGRT_CURVE_*`;
- its active `AGRT_GUIDE_HEAD_*`;
- persistent point field;
- low-frequency mesh adjacency;
- high-frequency attraction points;
- optional user-pinned target point.

Growth behavior:

1. read guide head position;
2. find candidate persistent points in a forward cone from the current tangent;
3. score each candidate by distance, tangent continuity, curvature smoothness,
   point confidence, surface projection distance, and semantic mask;
4. run a short path search on point/edge adjacency;
5. append only one short segment;
6. smooth the new segment while preserving locked points;
7. project the segment back to the high-frequency reference surface;
8. move the guide head to the new end;
9. stop and ask for review.

The user then decides:

- continue;
- move the head and retry;
- pin a target point;
- delete the last segment;
- close the loop;
- accept or reject the curve.

### Why Short Segments

Short growth segments make the process controllable. The user is not asked to
draw full topology. They only correct the next local decision when the agent is
uncertain.

## Step 6 - Curve Classification And Baking

After curves are accepted:

- `remesh_guide` curves become QuadRemesher guide inputs through material
  bands, normal splits, hard edges, or density maps.
- `uv_seam` curves become seam candidates for UV unwrap and island planning.
- `both` curves are baked into both retopo and UV planning.
- `reject` curves remain in the report as negative examples.

Visible outputs:

- pre-bake preview;
- list of accepted curves by role;
- generated material bands / seam marks / density maps;
- warnings where a curve is too short, self-crossing, not projected, or not
  closed when closure is required.

User controls:

- choose bake target per curve;
- set guide strength;
- set density influence;
- convert curve role before baking;
- undo bake.

## Step 7 - Guided Retopo Candidate

Retopo route:

- QuadRemesher guided run when available;
- Blender fallback where possible;
- custom tube/panel/hard-surface route later for specialized cases.

Visible outputs:

- candidate mesh;
- wire overlay;
- curve overlay on result;
- source/candidate/diff renders;
- topology metrics and warnings.

User controls:

- accept result;
- reject result and return to curve editing;
- rerun with adjusted density;
- mark a region that lost important detail.

## Step 8 - UV Reuse

Accepted curves become the starting point for automatic UV.

Rules:

- seams should prefer hidden sides, openings, panel borders, and material
  boundaries;
- curves tagged `remesh_guide` only should not automatically cut UVs;
- curves tagged `uv_seam` or `both` may form UV island boundaries;
- closed curves are strong island candidates;
- open curves need route-specific interpretation, such as a sleeve seam or
  hidden-side tube cut.

Visible outputs:

- seam overlay;
- island preview;
- checker render;
- stretch and texel-density report.

## UI Layout

Recommended sidebar sections:

1. `Object Evidence`
   - semantic type;
   - geometry type;
   - warnings;
   - override controls.
2. `Feature Clouds`
   - build high/low clouds;
   - thresholds;
   - visibility toggles.
3. `Persistent Structure`
   - match radius;
   - cluster list;
   - keep/reject controls.
4. `Guide Curves`
   - propose curves;
   - selected curve role;
   - selected curve state;
   - accept/reject/split/merge/reverse.
5. `Curve Growth`
   - grow one segment;
   - undo segment;
   - close curve;
   - lock/pin head;
   - confidence readout.
6. `Bake And Retopo`
   - bake curves;
   - run guided retopo;
   - render QA.
7. `UV Preview`
   - bake UV seams;
   - unwrap;
   - checker QA.

## Acceptance Criteria

The workflow is acceptable when:

- every generated cloud/curve/bake layer is visible in Blender;
- every curve has a role, state, confidence, and source evidence;
- the user can move an active guide head before the next growth step;
- growth appends only a bounded segment and then stops for review;
- accepted curves can be reused for both QuadRemesher guidance and UV seam
  planning;
- reports show what was accepted, rejected, edited, and why.

## Current Implementation Status

Implemented:

- `Feature Curve Lab`
- `Grow Guide Segment`
- persistent point storage and fallback visual-cloud recovery
- one-segment growth report and QA render

Not implemented yet:

- undo last segment;
- user-pinned target point;
- low-frequency mesh adjacency path search;
- explicit close-curve operator;
- bake accepted curves into QuadRemesher and UV inputs.

## Next Engineering Slice

Improve `Grow Guide Segment` into a safer editing loop.

Minimum viable version:

1. add undo-last-segment by recording appended point counts;
2. add user-pinned target point support;
3. score candidates using tangent continuity plus low-frequency edge adjacency;
4. add close-curve detection and an explicit `Close Guide Curve` command;
5. show a compact curve-state readout in the sidebar.

This is the first true human-agent loop. Everything before it is evidence
preparation.
