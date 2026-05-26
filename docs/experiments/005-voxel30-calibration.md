# 005 - Voxel-Only Calibration Parameter Bug

## Question

What is a safe baseline voxel resolution after scale is applied?

## Command

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\batch_retopo.py' `
  -- --quality draft --object 'Merged_G9o.081' --voxel-only --voxel-divisions 30 --render-qa --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\voxel_calibration_30_small'
```

## Result

- Status: success as a run, but invalid as a 30-division calibration
- Voxel runtime: 0.977 seconds
- Recorded voxel size: `0.014581096172332764`
- Candidate: `runs/voxel_calibration_30_small/voxel_candidate.blend`
- QA renders: `runs/voxel_calibration_30_small/renders/`

## Bug

The command requested `--voxel-divisions 30`, but the `--voxel-only` path did
not copy CLI voxel settings into the plan. The operator used its default
division value of 80. The full fallback path did not have this bug.

## Metrics From The Invalid Calibration Run

| Metric | Source | Result |
| --- | ---: | ---: |
| Vertices | 715,061 | 3,216 |
| Faces | 727,702 | 3,214 |
| Triangles | 25,317 | 0 |
| Quads | 702,385 | 3,214 |

## Visual QA

Major silhouette survives. Cloth folds, cuts, and sleeve details are visibly
softened.

## Decision

Do not treat this as the canonical 30-division calibration. Fix CLI setting
propagation and rerun.

