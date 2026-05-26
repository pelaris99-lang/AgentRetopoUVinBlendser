# 004 - Voxel Fallback Scale Bug

## Question

Can a Voxel Remesh fallback make the mesh manifold enough for Quadriflow?

## Hypothesis

Voxel Remesh can produce a closed all-quad proxy, then Quadriflow can create a
more regular candidate. This is lossy but may be acceptable for some asset
classes.

## Command

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\batch_retopo.py' `
  -- --quality draft --object 'Merged_G9o.081' --execute --repair-manifold --voxel-fallback --voxel-divisions 100 --render-qa --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\draft_04_voxel_small'
```

## Result

- First attempt: Blender crashed with allocation failures.
- Crash log: `C:/Users/Siyuan Ouyang/AppData/Local/Temp/GraceSwat_MetaHuman_RetopoTest.crash.txt`
- Root cause: object scale was `0.0063`, but local mesh bounds were about
  `185.157 x 61.103 x 31.292`. Voxel size had been computed from world
  dimensions, making the voxel grid far too dense.
- After adding `apply_scale` on duplicates, `--voxel-divisions 100` no longer
  crashed immediately but exceeded a 10 minute timeout.

## Decision

Keep `apply_scale` as mandatory preflight for scale-sensitive operators. Do not
run high voxel divisions blindly; calibrate with `--voxel-only` first.

