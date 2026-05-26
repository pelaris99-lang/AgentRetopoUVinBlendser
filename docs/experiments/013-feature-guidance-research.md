# 013 - Feature Guidance Research

Date: 2026-05-25

## Goal

Find whether Blender's internal sharp-edge recognition can be combined with
QuadRemesher's normals/material guide channels to preserve creases and turning
faces automatically.

## Code Changes

- Added feature-guidance flags to `scripts/quadremesher_smoke.py`.
- Added `scripts/feature_probe.py` to count sharp edges at multiple angle
  thresholds without launching the remesher.
- Added `docs/FEATURE_GUIDANCE_RESEARCH.md` as the running research note.

## Commands

Feature angle scan:

```powershell
& "C:\SiyuanApps\Art\blender.exe" "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend" --background --python "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\feature_probe.py" -- --object Merged_G9o.081 --output "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\feature_probe_small\feature_report.json" --angles 20 25 30 35 45 60
```

Normals-guided QuadRemesher run:

```powershell
& "C:\SiyuanApps\Art\blender.exe" "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend" --background --python "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\quadremesher_smoke.py" -- --output-dir "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\quadremesher_small_20000_sharp35_normals" --object Merged_G9o.081 --target-count 20000 --adaptive-size 70 --mark-sharp-angle-deg 35 --use-normals --disable-auto-hard-edges --render-qa --timeout 900
```

Additional no-render comparisons:

```powershell
& "C:\SiyuanApps\Art\blender.exe" "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend" --background --python "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\quadremesher_smoke.py" -- --output-dir "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\quadremesher_small_20000_sharp35_normals_autohard" --object Merged_G9o.081 --target-count 20000 --adaptive-size 70 --mark-sharp-angle-deg 35 --use-normals --timeout 900

& "C:\SiyuanApps\Art\blender.exe" "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend" --background --python "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\quadremesher_smoke.py" -- --output-dir "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\quadremesher_small_20000_sharp45_normals" --object Merged_G9o.081 --target-count 20000 --adaptive-size 70 --mark-sharp-angle-deg 45 --use-normals --disable-auto-hard-edges --timeout 900
```

## Results

Sharp-edge scan on `Merged_G9o.081`:

| Angle | Sharp edges | Ratio |
| --- | ---: | ---: |
| 20 deg | 3,410 | 0.2364% |
| 25 deg | 2,219 | 0.1538% |
| 30 deg | 1,514 | 0.1049% |
| 35 deg | 1,078 | 0.0747% |
| 45 deg | 598 | 0.0414% |
| 60 deg | 295 | 0.0204% |

QuadRemesher comparison:

| Run | Seconds | Faces | Quads | Tris | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| `quadremesher_small_20000_adaptive70` | 33.721 | 25,380 | 25,366 | 14 | Current baseline. |
| `quadremesher_small_20000_sharp35_normals` | 43.187 | 24,390 | 24,296 | 92 | Rendered. Similar silhouette, more triangles. |
| `quadremesher_small_20000_sharp35_normals_autohard` | 42.159 | 24,579 | 24,439 | 140 | Auto hard edges plus normals was worse. |
| `quadremesher_small_20000_sharp45_normals` | 38.156 | 25,348 | 25,256 | 90 | Less constrained but still more triangles than baseline. |

Pixel delta between baseline and `sharp35_normals`, sampled every 4 px:

| View | Mean absolute RGB delta |
| --- | ---: |
| front | 0.106 |
| side | 0.149 |
| top | 0.146 |
| three_quarter | 0.178 |

## Visual Notes

The 35 deg normals-guided render is almost identical to the baseline in the
major silhouette and sleeve folds. It does not visibly recover a feature that
the baseline lost. The extra triangle count makes it a regression as a default
mode.

## Lesson

QuadRemesher's built-in hard-edge detection is already a strong baseline on
this garment chunk. Blender's angle sharpness is still useful, but as a guide
seed for a manual or high-confidence checkpoint, not as a blind all-object
constraint.

Next useful experiment: generate a guide-prep `.blend` where the agent marks
candidate crease loops and material/face-region bands, then pause for manual
correction before running `UseNormals` and `UseMaterials`.
