# 012 - QuadRemesher Manual Headless Loader Smoke

## Question

Can the runner avoid the add-on UI preference traceback by manually registering
only the headless QuadRemesher classes and scene settings?

## Command

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background --factory-startup `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\quadremesher_smoke.py' `
  -- --target-count 200 --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\quadremesher_manual_loader_smoke'
```

## Result

- Status: success
- Runtime: 1.515 seconds
- Loader mode: `manual_headless_register`
- Register errors: none
- Candidate: `runs/quadremesher_manual_loader_smoke/quadremesher_candidate.blend`

## Metrics

| Metric | Source | Result |
| --- | ---: | ---: |
| Vertices | 482 | 111 |
| Faces | 512 | 109 |
| Triangles | 64 | 0 |
| Quads | 448 | 109 |

## Decision

Accept. Future QuadRemesher experiments should use the manual headless loader.

