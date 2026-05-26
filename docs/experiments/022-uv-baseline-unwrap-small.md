# 022 - UV Baseline Unwrap Small

Date: 2026-05-25

## Goal

Run the first executable UV unwrap on the accepted `.081` retopology candidate
and verify it with checker renders.

## Code Changes

- Added `scripts/uv_unwrap_baseline.py`.
- Extended `scripts/generate_phase_report.py` with `--uv-unwrap-json`.
- Generated `reports/phase_06_uv_unwrap_baseline_small.html`.

## Command

```powershell
& "C:\SiyuanApps\Art\blender.exe" "...\quadremesher_small_20000_adaptive70\quadremesher_candidate.blend" --background --python "...\scripts\uv_unwrap_baseline.py" -- --object Retopo_Merged_G9o.081_QRTEST --output-dir "...\runs\uv_01_unwrap_baseline_small" --angle-seam-deg 60 --margin 0.004 --resolution 1024
```

## Results

Artifacts:

- `runs/uv_01_unwrap_baseline_small_v2/uv_unwrap_report.json`
- `runs/uv_01_unwrap_baseline_small_v2/uv_baseline_candidate.blend`
- `runs/uv_01_unwrap_baseline_small_v2/renders/uv_checker_*.png`
- `reports/phase_06_uv_unwrap_baseline_small.html`

Metrics:

| Metric | Value |
| --- | ---: |
| Boundary seams | 204 |
| 60-degree angle seams | 91 |
| Total seams | 295 |
| UV loop coordinates | 101,506 |
| Outside 0-1 ratio | 0.0 |

## Agent Visual Check

The unwrap completed and the isolated checker material rendered, but the result
is not acceptable as final UV. Checker density and island continuity break
around the torso, shoulder, and sleeve transition areas. Some broad regions read
almost blank, while high-curvature transition zones show abrupt island behavior.

## Lesson

Blind boundary plus angle seams are enough to make Blender unwrap mechanically,
but not enough for GraceSwat-quality UVs. The next attempt must use the semantic
guide plan: hidden-side tube seams, panel/cuff/collar boundaries, and manual
confirmation before unwrap.
