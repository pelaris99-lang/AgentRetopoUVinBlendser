# 029 - Guide Segment Growth Prototype

Date: 2026-05-25

## Goal

Implement the first supervised curve-growth loop: select one generated guide
curve and its guide head, append a small bounded segment from persistent
feature points, move the head, and stop for user review.

## Implementation

- Added persistent point storage to Feature Curve Lab output through Blender
  text datablocks.
- Added fallback point recovery from the visible persistent point-cloud object,
  so older generated examples still work.
- Added `Grow Guide Segment` to the Blender panel.
- Added growth settings:
  - `Growth Radius %`
  - `Growth Steps`
- Added curve state updates:
  - `agrt_curve_state`
  - `agrt_last_growth_steps`
  - `agrt_last_growth_confidence`
  - `agrt_manual_correction_added`

## Run

Input:

```text
examples/feature_curve_lab/GraceRetopo_FeatureCurveLab.blend
```

Selected:

```text
AGRT_CURVE_001_REMESH_GUIDE
AGRT_GUIDE_HEAD_001
```

Output:

```text
runs/feature_curve_growth_smoke_v3/20260525_134549/
```

## Result

| Metric | Value |
| --- | ---: |
| Appended growth points | 4 |
| Manual correction point added | false |
| Growth confidence | 0.640639 |
| Final state | `needs_review` |

The example has been copied to:

```text
examples/feature_curve_lab/growth/
```

## Visual Read

The operator successfully extended the selected curve locally and kept the new
guide head near the original garment opening structure. The QA render initially
picked the wrong source mesh in the scene; the preview selector was then changed
to choose the non-AGRT mesh closest to the active guide head.

## Lesson

The human-agent loop is now real in minimal form. The next version needs better
path scoring: low-frequency edge adjacency, explicit tangent cones, user-pinned
targets, and undo-last-segment controls. The current version is enough to prove
the interaction model.
