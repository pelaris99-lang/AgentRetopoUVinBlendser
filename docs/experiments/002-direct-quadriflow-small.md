# 002 - Direct Quadriflow On Small Mesh

## Question

Can built-in Quadriflow retopologize `Merged_G9o.081` directly at draft density?

## Hypothesis

Because the source is already mostly quads, Quadriflow may be able to reduce it
directly if topology is acceptable.

## Command

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\batch_retopo.py' `
  -- --quality draft --object 'Merged_G9o.081' --execute --render-qa --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\draft_01_small'
```

## Result

- Status: failed usefully
- Operator result: `CANCELLED`
- Blender warning: mesh needs to be manifold with consistent face normals.
- Initial implementation incorrectly continued to shrinkwrap/render an unchanged
  duplicate.

## Decision

Reject. Add failure gating so post-processing and QA happen only when the remesh
operator returns `FINISHED`.

