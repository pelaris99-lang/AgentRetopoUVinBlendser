# 011 - QuadRemesher On `Merged_G9o.086`, 30k Target, Adaptive 60

## Question

Can QuadRemesher also process the larger GraceSwat mesh directly?

## Hypothesis

The larger mesh has about 2.61 million faces and was classified as
`organic_body`. QuadRemesher should be tested without voxel fallback because it
handled the smaller non-manifold mesh directly.

## Command

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\quadremesher_smoke.py' `
  -- --object 'Merged_G9o.086' --target-count 30000 --adaptive-size 60 --render-qa --timeout 1200 --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\quadremesher_large_30000_adaptive60'
```

## Result

- Status: success
- Runtime: 72.124 seconds
- Candidate: `runs/quadremesher_large_30000_adaptive60/quadremesher_candidate.blend`
- QA renders: `runs/quadremesher_large_30000_adaptive60/renders/`

## Metrics

| Metric | Source | Result |
| --- | ---: | ---: |
| Vertices | 2,594,360 | 29,867 |
| Faces | 2,609,785 | 29,865 |
| Triangles | 30,854 | 0 |
| Quads | 2,578,931 | 29,865 |

## Visual QA

The body/legs silhouette is preserved well at the 30k target. The surface is
smooth and usable for a body-retopo baseline, with soft but visible garment seam
and shoe/ankle transition detail. This looks much more reliable than the
Quadriflow direct route and avoids the lossy voxel pre-pass.

## Decision

Accept as the first large-mesh QuadRemesher baseline. Next tests should compare
30k against a lower count for speed and a higher count for seam/detail
retention, then add source/result side-by-side render scoring.

