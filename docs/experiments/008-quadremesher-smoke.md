# 008 - QuadRemesher Smoke Test

## Question

Can the local QuadRemesher add-on register and run its engine from Blender 5.1.1
in headless mode?

## Hypothesis

Direct `register()` may fail because the add-on expects Blender preference
registration, but partial class registration might still expose the remesh
operator and scene settings. A dedicated headless runner can call the add-on's
start/finish functions and poll the engine progress file.

## Commands

Registration probe:

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background --factory-startup --python-expr "<probe>"
```

Smoke run:

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background --factory-startup `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\agent_retopo\scripts\quadremesher_smoke.py' `
  -- --target-count 1000 --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\agent_retopo\runs\quadremesher_smoke_sphere'
```

## Result

- Status: success
- Full UI registration still prints a preferences `KeyError` because the add-on
  is not installed in Blender's preference registry for this factory-startup
  session.
- Despite that, class and scene property registration happen before the error.
  The headless script can call the plugin remesh start/finish functions and poll
  the engine progress file.
- Engine return code: 0
- Runtime: 1.517 seconds
- Candidate: `runs/quadremesher_smoke_sphere/quadremesher_candidate.blend`
- Report: `runs/quadremesher_smoke_sphere/quadremesher_report.json`

## Metrics

| Metric | Source | Result |
| --- | ---: | ---: |
| Vertices | 482 | 856 |
| Faces | 512 | 854 |
| Triangles | 64 | 0 |
| Quads | 448 | 854 |

## Decision

Proceed to GraceSwat small mesh. The plugin engine path works in headless mode,
but the loader should continue to tolerate the add-on preference registration
error.

