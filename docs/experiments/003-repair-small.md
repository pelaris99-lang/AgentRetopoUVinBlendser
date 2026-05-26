# 003 - Normal Consistency And Manifold Repair

## Question

Is direct Quadriflow failing because of fixable normals or small non-manifold
defects?

## Commands

Detailed probe:

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\run_scene_probe.py' `
  -- --object 'Merged_G9o.081' --detailed --output 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\probe_detailed_small.json'
```

Repair attempt:

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\batch_retopo.py' `
  -- --quality draft --object 'Merged_G9o.081' --execute --repair-manifold --render-qa --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\draft_03_repair_small'
```

## Metrics

Detailed probe:

- Boundary edges: 169
- Non-manifold edges: 117
- Unused edges: 0

Repair preflight:

- `validate_mesh`
- `normals_make_consistent`
- `remove_doubles`
- `fill_holes`
- `normals_make_consistent_after_repair`

## Result

- Status: failed usefully
- Blender removed 0 vertices.
- Quadriflow still returned `CANCELLED`.

## Decision

Reject as final route. Simple repair is not enough. Next valid route is a
recorded lossy fallback: Voxel Remesh then Quadriflow.

