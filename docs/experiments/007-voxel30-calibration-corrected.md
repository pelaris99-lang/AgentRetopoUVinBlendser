# 007 - Corrected Voxel-Only Calibration At 30 Divisions

## Question

What does true `--voxel-divisions 30` produce after the CLI propagation bug is
fixed?

## Command

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\batch_retopo.py' `
  -- --quality draft --object 'Merged_G9o.081' --voxel-only --voxel-divisions 30 --render-qa --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\voxel_calibration_30_corrected_small'
```

## Result

- Status: success as a corrected calibration
- Voxel runtime: 1.173 seconds
- Voxel size: `0.0388829231262207`
- Candidate: `runs/voxel_calibration_30_corrected_small/voxel_candidate.blend`
- QA renders: `runs/voxel_calibration_30_corrected_small/renders/`

## Metrics

| Metric | Source | Result |
| --- | ---: | ---: |
| Vertices | 715,061 | 504 |
| Faces | 727,702 | 502 |
| Triangles | 25,317 | 0 |
| Quads | 702,385 | 502 |

## Visual QA

The silhouette is still recognizable, but the result is extremely coarse. Cloth
planes and sleeve details collapse into broad blocky patches. This is useful for
testing pipeline safety, not for preserving asset quality.

## Decision

Reject as a quality candidate. Keep it as a lower bound. Next calibration should
try true voxel divisions around 45, 60, and 80, with direct comparison against
the previous accidental 80-division run.

