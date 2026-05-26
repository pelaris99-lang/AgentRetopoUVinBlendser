# 006 - Voxel 30 Plus Quadriflow On Small Mesh

## Question

After coarse voxel remesh, can Quadriflow finish and create a clean all-quad
candidate?

## Command

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\batch_retopo.py' `
  -- --quality draft --object 'Merged_G9o.081' --execute --repair-manifold --voxel-fallback --voxel-divisions 30 --render-qa --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\draft_06_voxel30_quad_small'
```

## Result

- Status: mechanically successful
- Initial Quadriflow: `CANCELLED`
- Voxel Remesh: `FINISHED` in 1.271 seconds
- Quadriflow after voxel: `FINISHED` in 6.47 seconds
- Candidate: `runs/draft_06_voxel30_quad_small/candidate.blend`
- QA renders: `runs/draft_06_voxel30_quad_small/renders/`

## Metrics

| Metric | Source | Result |
| --- | ---: | ---: |
| Vertices | 715,061 | 4,853 |
| Faces | 727,702 | 4,846 |
| Triangles | 25,317 | 0 |
| Quads | 702,385 | 4,846 |

## Visual QA

The route works mechanically, but the candidate is too smooth and loses important
cloth/sleeve shape detail. It is useful as a low-quality fallback and a pipeline
proof, not as accepted final topology.

## Decision

Continue. Try moderate voxel divisions, probably 40-60, and add side-by-side
source/result render comparison before asking LLM visual judgement to score it.

