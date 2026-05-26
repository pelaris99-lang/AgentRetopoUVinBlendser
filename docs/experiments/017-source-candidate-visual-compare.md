# 017 - Source Candidate Visual Compare

Date: 2026-05-25

## Goal

Add a repeatable visual QA step that compares a high-density source mesh against
a retopology candidate from the same camera positions and produces pixel
difference heatmaps for the HTML acceptance report.

## Code Changes

- Added `scripts/visual_compare.py`.
- Extended `scripts/generate_phase_report.py` with `--compare-json`.
- Generated `reports/phase_02_visual_compare_small_20000_adaptive70.html`.

## Commands

Visual compare run:

```powershell
& "C:\SiyuanApps\Art\blender.exe" "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\quadremesher_small_20000_adaptive70\quadremesher_candidate.blend" --background --python "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\visual_compare.py" -- --source-object Merged_G9o.081_QRTEST --candidate-object Retopo_Merged_G9o.081_QRTEST --output-dir "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\visual_compare_small_20000_adaptive70_v2" --basename small_20000_adaptive70 --resolution 1024
```

HTML report:

```powershell
& "C:\SiyuanApps\Art\blender.exe" --background --factory-startup --python "...\scripts\generate_phase_report.py" -- --output "...\reports\phase_02_visual_compare_small_20000_adaptive70.html" --phase-title "Phase 2 - Source Candidate Visual Difference QA" --status accepted --retopo-json "...\quadremesher_report.json" --compare-json "...\visual_compare_report.json"
```

## Results

Artifacts:

- `runs/visual_compare_small_20000_adaptive70_v2/visual_compare_report.json`
- `runs/visual_compare_small_20000_adaptive70_v2/source/*.png`
- `runs/visual_compare_small_20000_adaptive70_v2/candidate/*.png`
- `runs/visual_compare_small_20000_adaptive70_v2/diff/*.png`
- `reports/phase_02_visual_compare_small_20000_adaptive70.html`

Summary metrics:

| Metric | Value |
| --- | ---: |
| Mean absolute RGB difference | 0.000409 |
| Mean changed-pixel ratio | 0.001862 |

Per-view changed-pixel ratios:

| View | Ratio |
| --- | ---: |
| Front | 0.002433 |
| Side | 0.001154 |
| Top | 0.001124 |
| Three-quarter | 0.002738 |

## Agent Visual Check

The source and candidate silhouettes align closely from the fixed QA cameras.
The heatmaps are not empty: red difference concentrates around collar/opening
borders, sleeve wrinkles, panel edges, and a few high-frequency fold ridges.
This matches the expected loss zones for global remeshing and supports keeping
the 20k/adaptive70 candidate as the current visual baseline.

## Lesson

Pixel QA is useful as a regression detector, not as an automatic final score.
Very low pixel difference can still hide local topology problems, but a rising
heatmap around openings, seams, or folds is a strong signal that the agent
should either retry parameters or apply local guide repair.
