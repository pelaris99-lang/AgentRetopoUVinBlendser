# 010 - QuadRemesher On `Merged_G9o.081`, 20k Target, Adaptive 70

## Question

Does a higher target count with stronger curvature adaptiveness preserve the
cloth and sleeve details better than the 8k baseline?

## Hypothesis

The 8k baseline was already viable but smoothed local detail. Raising target
count to 20k and adaptive size to 70 should spend more topology around folds,
inner cuts, and sharp silhouette transitions.

## Command

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\quadremesher_smoke.py' `
  -- --object 'Merged_G9o.081' --target-count 20000 --adaptive-size 70 --render-qa --timeout 900 --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\quadremesher_small_20000_adaptive70'
```

## Result

- Status: success
- Runtime: 33.721 seconds
- Engine return code: 0
- Candidate: `runs/quadremesher_small_20000_adaptive70/quadremesher_candidate.blend`
- QA renders: `runs/quadremesher_small_20000_adaptive70/renders/`

## Metrics

| Metric | Source | Result |
| --- | ---: | ---: |
| Vertices | 715,061 | 25,488 |
| Faces | 727,702 | 25,380 |
| Triangles | 25,317 | 14 |
| Quads | 702,385 | 25,366 |

## Visual QA

The result preserves sleeve folds and major cloth forms better than the 8k
baseline, though the improvement is not linear with the face-count increase.
Some smoothing remains around the complex under-arm cloth cuts.

## Decision

Accept as the current quality-priority baseline for `Merged_G9o.081`. Keep the
8k run as the speed/compactness baseline.

