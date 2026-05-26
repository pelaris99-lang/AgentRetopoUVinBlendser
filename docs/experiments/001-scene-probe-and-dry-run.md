# 001 - Scene Probe And Dry-Run Plan

## Question

What is inside the Retopotest scene, and what would the first automatic strategy
choose without modifying anything?

## Command

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\run_scene_probe.py' `
  -- --output 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\probe.json'
```

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\batch_retopo.py' `
  -- --quality draft --dry-run --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\dry_run'
```

## Result

Two mesh objects were found:

| Object | Vertices | Faces | Role | Draft target |
| --- | ---: | ---: | --- | ---: |
| `Merged_G9o.081` | 715,061 | 727,702 | `unknown_dense_mesh` | 7,277 |
| `Merged_G9o.086` | 2,594,360 | 2,609,785 | `organic_body` | 23,488 |

Headless tool probe:

- `object.quadriflow_remesh`: available
- `object.voxel_remesh`: available
- `qremesher.remesh`: not registered
- `blender_easy_patch.start`: not registered
- `machin3.clean_up`: not registered

## Decision

Use built-in Quadriflow as baseline. Treat local plugins as optional providers
until they are registered inside Blender.

