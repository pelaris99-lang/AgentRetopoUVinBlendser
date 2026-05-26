# 009 - QuadRemesher On `Merged_G9o.081`

## Question

Can QuadRemesher handle the small GraceSwat retopo test mesh directly, where
Blender Quadriflow failed on non-manifold input?

## Hypothesis

QuadRemesher may be more tolerant than built-in Quadriflow and could avoid the
lossy Voxel Remesh fallback. The first run should use a conservative target of
8,000 quads and no material/normal guidance.

## Command

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\quadremesher_smoke.py' `
  -- --object 'Merged_G9o.081' --target-count 8000 --adaptive-size 50 --render-qa --timeout 600 --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\quadremesher_small_8000'
```

## Result

- Status: success
- Runtime: 26.651 seconds
- Engine return code: 0
- Candidate: `runs/quadremesher_small_8000/quadremesher_candidate.blend`
- QA renders: `runs/quadremesher_small_8000/renders/`
- Add-on loader still prints the known preferences `KeyError`, but the engine
  path completes successfully.

## Metrics

| Metric | Source | Result |
| --- | ---: | ---: |
| Vertices | 715,061 | 10,496 |
| Faces | 727,702 | 10,391 |
| Triangles | 25,317 | 14 |
| Quads | 702,385 | 10,377 |

## Visual QA

Compared with the voxel fallback route, this preserves the sleeve/cloth folds and
silhouette much better. There is still smoothing and some local detail loss, but
the result is already a viable candidate for the automated pipeline.

## Decision

Accept as the first meaningful QuadRemesher baseline. Continue with a higher
target count and stronger curvature adaptiveness.

