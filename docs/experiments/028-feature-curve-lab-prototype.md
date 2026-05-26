# 028 - Feature Curve Lab Prototype

Date: 2026-05-25

## Goal

Test the user's revised route: compare a high-frequency feature cloud against a
low-frequency QuadRemesher result, keep persistent large structures, correct
their positions toward the high-frequency mesh, and convert them into editable
candidate curves with manual guide heads.

## Implementation

- Added `addon/grace_agent_retopo/feature_curve_lab.py`.
- Added the `Feature Curve Lab` panel operator.
- The operator uses the active mesh as the high-frequency source.
- If another selected mesh is present, the smallest selected mesh is used as the
  low-frequency reference. Otherwise the operator builds a decimated proxy.
- Generated:
  - high-frequency feature cloud;
  - low-frequency feature cloud;
  - persistent point cloud;
  - editable `AGRT_CURVE_*` curve objects;
  - `AGRT_GUIDE_HEAD_*` manual continuation handles.

## Run

Input scene:

```text
runs/quadremesher_small_20000_adaptive70/quadremesher_candidate.blend
```

High-frequency source:

```text
Merged_G9o.081
```

Low-frequency source:

```text
Retopo_Merged_G9o.081_QRTEST
```

Output:

```text
runs/feature_curve_lab_qr20k_v2/20260525_130328/
```

## Results

| Metric | Count |
| --- | ---: |
| High-frequency feature points | 1,364 |
| Low-frequency feature points | 387 |
| Persistent points | 386 |
| Candidate curves after length filtering | 8 |

The generated example is in:

```text
examples/feature_curve_lab/
```

## Visual Read

The result is much more meaningful than the previous raw sharp-edge guide pass.
It finds large boundary/opening structures instead of only disconnected edge
fragments. The yellow curves and orange guide heads now expose an actual manual
checkpoint: the user can move a head, classify a curve as `remesh_guide`,
`uv_seam`, `both`, or `reject`, and let the next operator continue from there.

The current prototype still mostly traces openings and strong boundary-like
features. It does not yet robustly grow long semantic fold/crease lines across
cloth surfaces. That requires the next stateful path-growth operator.

## Lesson

The core route is valid: low-frequency structure should decide what survives,
while high-frequency points should correct placement. The next implementation
step is not another static line extractor. It is an interactive growth loop:
select a curve head, grow one bounded segment along the persistent point field,
pause for manual correction, then continue until closed.
