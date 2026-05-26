# Feature Curve Lab Example

Open `feature_curve_lab.html` first for the visual explanation.

Open `GraceRetopo_FeatureCurveLab.blend` in Blender to inspect the generated
objects:

- `AGRT_HIGH_FEATURE_CLOUD_*`: high-frequency feature candidates.
- `AGRT_LOW_FEATURE_CLOUD_*`: low-frequency QuadRemesher feature candidates.
- `AGRT_PERSISTENT_FEATURE_CLOUD_*`: low-frequency structures corrected toward
  nearby high-frequency locations.
- `AGRT_CURVE_*`: editable candidate guide/seam curves.
- `AGRT_GUIDE_HEAD_*`: manual continuation handles for the next curve-growth
  step.

Each curve has an `agrt_curve_role` custom property. Set it to one of:

- `remesh_guide`
- `uv_seam`
- `both`
- `reject`

This is a prototype checkpoint, not a final retopo result. The next step is an
interactive curve-growth operator that extends one selected curve from its guide
head, lets the user correct the head, and repeats until the curve closes.

## Growth Prototype

The `growth/` folder contains the first `Grow Guide Segment` smoke test:

- `GraceRetopo_GuideSegmentGrowth.blend`
- `guide_segment_growth_report.json`
- `renders/guide_segment_growth_*.png`

The test selected `AGRT_CURVE_001_REMESH_GUIDE` and `AGRT_GUIDE_HEAD_001`,
appended 4 points, moved the head to the new end, and set the curve state back
to `needs_review`.
