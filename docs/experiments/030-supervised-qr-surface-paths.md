# 030 - Supervised QR QA With Surface Paths

Date: 2026-05-25

Status: Complete

## Goal

Prove that the zero-start practice file can run through the supervised Grace
Retopo flow and feed accepted AGRT guide lines into QuadRemesher without
leaving the Grace Retopo panel.

## Implementation

- Added panel operators for `Pin 橙色头为下一点`, `闭合当前线`, and
  `结束当前线`.
- Added open/closed completion state fields to guide curves and guide heads.
- Replaced nearest-edge guide projection with mesh vertex projection plus
  weighted surface adjacency path solving.
- Added `scripts/run_supervised_workflow_qa.py` for repeatable background QA.
- Generated `reports/phase_09_supervised_qr_qa.html` as the Chinese QA entry.

## Validation

Command:

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background --factory-startup 'examples\feature_curve_lab\GraceRetopo_从零开始练习.blend' --python 'scripts\run_supervised_workflow_qa.py'
```

Latest run:

- `runs/supervised_workflow_qa/20260525_153328/`
- `reports/phase_09_supervised_qr_qa.html`

Results:

- Candidate curves: 8.
- Projection method: `surface_adjacency_path`.
- Total curve-marked edges: 544.
- Fallback edges: 0.
- QR result: `AGRT_QR_RESULT_高模源网格_Merged_G9o.081`.
- Result faces: 18,331.
- Result quads: 17,693.
- Result triangles: 617.
- QA renders: 16 PNGs across source, result, guide overlay, and combined
  views.

## Lesson

The supervised loop is now runnable from a clean example and produces visual
QA. Surface path solving needs future quality tuning, but it is now a real
mesh-adjacency route rather than nearest-edge stamping.
