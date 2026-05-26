# 031 - Beveled Cube Guidance Smoke

Date: 2026-05-25

Status: Complete

## Goal

Verify on a controlled model whether generated AGRT curves can really become
QuadRemesher guidance.

## Setup

The script creates a cube, applies bevel, applies simple subdivision, and
triangulates it as the source high mesh. It also creates a low-frequency
beveled reference so the feature persistence stage has a stable structure field.

Script:

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background --factory-startup --python 'scripts\run_beveled_cube_guidance_smoke.py'
```

## Result

Latest run:

- `runs/beveled_cube_guidance_smoke/20260525_165724/`
- `runs/beveled_cube_guidance_smoke/20260525_165724/beveled_cube_guidance_smoke.html`

Numbers:

- High feature points: 168.
- Low feature points: 48.
- Persistent points: 48.
- Candidate curves: 1.
- Accepted curve: `AGRT_CURVE_001_BOTH`.
- Projection method: `surface_adjacency_path`.
- Surface path edges: 98.
- Fallback edges: 0.
- Baseline QR: 1,350 faces, 1,350 quads.
- Guided QR: 1,960 faces, 1,720 quads.

## Conclusion

Accepted AGRT curves do reach QuadRemesher and affect the result. The first
attempt also found a real UX risk: automatic candidates can be technically
valid but semantically wrong, so QR now ignores unreviewed curves until the user
sets a role with the Grace Retopo panel buttons.
