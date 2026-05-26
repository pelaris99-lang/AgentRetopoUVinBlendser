# 018 - Large Organic Visual Compare

Date: 2026-05-25

## Goal

Run the visual QA harness on the second high-density mesh to confirm the same
batch evidence loop works for an organic-body route, not only for the garment
or tube-like `.081` object.

## Commands

```powershell
& "C:\SiyuanApps\Art\blender.exe" "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\quadremesher_large_30000_adaptive60\quadremesher_candidate.blend" --background --python "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\visual_compare.py" -- --source-object Merged_G9o.086_QRTEST --candidate-object Retopo_Merged_G9o.086_QRTEST --output-dir "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\visual_compare_large_30000_adaptive60" --basename large_30000_adaptive60 --resolution 1024
```

```powershell
& "C:\SiyuanApps\Art\blender.exe" --background --factory-startup --python "...\scripts\generate_phase_report.py" -- --output "...\reports\phase_02_visual_compare_large_30000_adaptive60.html" --phase-title "Phase 2 - Organic Body Visual Difference QA" --status accepted --retopo-json "...\quadremesher_report.json" --compare-json "...\visual_compare_report.json"
```

## Results

Artifacts:

- `runs/visual_compare_large_30000_adaptive60/visual_compare_report.json`
- `runs/visual_compare_large_30000_adaptive60/source/*.png`
- `runs/visual_compare_large_30000_adaptive60/candidate/*.png`
- `runs/visual_compare_large_30000_adaptive60/diff/*.png`
- `reports/phase_02_visual_compare_large_30000_adaptive60.html`

Summary metrics:

| Metric | Value |
| --- | ---: |
| Mean absolute RGB difference | 0.000282 |
| Mean changed-pixel ratio | 0.001002 |

Per-view changed-pixel ratios:

| View | Ratio |
| --- | ---: |
| Front | 0.001376 |
| Side | 0.000427 |
| Top | 0.001082 |
| Three-quarter | 0.001122 |

## Agent Visual Check

The QuadRemesher 30k/adaptive60 result preserves the major leg silhouette and
body-like form. Difference heatmaps concentrate on outer silhouettes and subtle
wrinkle/detail bands. This supports keeping it as the current organic/body
baseline while a later route tests template transfer or UV-template transfer.

## Lesson

The same QA harness now works for both current test assets. The route router can
compare garment-like and body-like candidates with identical report structure,
while each route still gets different next actions.
