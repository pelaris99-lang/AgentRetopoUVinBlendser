# Feature Curve Lab Quick Start

Date: 2026-05-25

## Installed State

The add-on is installed and enabled for Blender 5.1:

```text
C:\Users\Siyuan Ouyang\AppData\Roaming\Blender Foundation\Blender\5.1\scripts\addons\grace_agent_retopo
```

Open the panel in Blender:

```text
3D Viewport -> press N -> Grace Retopo
```

## What This Stage Is Doing

This stage is not final retopo yet. It is building supervised guide curves.

The logic is:

1. high-poly mesh gives high-frequency feature evidence;
2. low-poly QuadRemesher result gives stable low-frequency structure;
3. the plugin keeps persistent features that appear in both;
4. it proposes editable guide curves;
5. the user supervises each curve by moving its guide head when needed;
6. accepted curves later become QuadRemesher guides and UV seam candidates.

## Open The Example

Open:

```text
C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\agent_retopo\examples\feature_curve_lab\GraceRetopo_FeatureCurveLab.blend
```

You should see:

- `AGRT_HIGH_FEATURE_CLOUD_*`: red high-frequency points;
- `AGRT_LOW_FEATURE_CLOUD_*`: blue low-frequency points;
- `AGRT_PERSISTENT_FEATURE_CLOUD_*`: green accepted structure points;
- `AGRT_CURVE_*`: yellow candidate guide curves;
- `AGRT_GUIDE_HEAD_*`: orange manual continuation handles.

## Continue One Curve

1. In the Outliner, select one curve, for example:

```text
AGRT_CURVE_001_REMESH_GUIDE
```

2. Also select its guide head:

```text
AGRT_GUIDE_HEAD_001
```

3. Open:

```text
3D Viewport -> press N -> Grace Retopo
```

4. Use these initial settings:

```text
Growth Radius % = 3.0
Growth Steps = 5
```

5. Click:

```text
Grow Guide Segment
```

6. After the click:

- the yellow curve grows by one short segment;
- the orange guide head moves to the new end;
- the curve state becomes `needs_review`;
- a JSON report and QA render are written under `agent_retopo_runs`.

## How To Supervise

If the segment went the right way:

```text
Click Grow Guide Segment again.
```

If the next direction is wrong:

```text
Move the orange AGRT_GUIDE_HEAD_* object by hand to the better next target,
then click Grow Guide Segment again.
```

If the whole curve is useful:

```text
Set its agrt_curve_role custom property to remesh_guide, uv_seam, or both.
```

If the curve is wrong:

```text
Set agrt_curve_role to reject.
```

The current prototype stores this as a custom property on the curve object. A
friendlier role dropdown is planned next.

## Current Limits

Implemented:

- Feature Curve Lab;
- Grow Guide Segment;
- visible point clouds;
- visible curve candidates;
- movable guide heads;
- JSON report and QA render.

Not implemented yet:

- undo last segment;
- pin target point button;
- close curve button;
- role dropdown;
- bake accepted curves into QuadRemesher/UV inputs.
