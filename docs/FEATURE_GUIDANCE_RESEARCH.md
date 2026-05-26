# Feature Guidance Research

Date: 2026-05-25

Question: can an agent combine Blender's internal sharp-edge recognition with
QuadRemesher's guide inputs to preserve creases, turning faces, and semantic
boundaries during automatic retopology?

## Local Findings

Blender 5.1.1 exposes the internal tools we need:

- `bpy.ops.mesh.set_sharpness_by_angle(angle, extend)` marks selected edges as
  sharp according to the angle between neighboring faces.
- `bpy.ops.object.shade_smooth_by_angle(angle, keep_sharp_edges)` sets mesh edge
  sharpness from face-normal angle at object level.
- `bpy.ops.object.shade_smooth(keep_sharp_edges=True)` keeps tagged sharp edges
  while making most faces smooth, which is important for exporting normals
  splitting.
- `bpy.ops.object.quadriflow_remesh(... use_preserve_sharp=True ...)` exists,
  but the GraceSwat source mesh currently fails Quadriflow's manifold/normal
  precondition before this option can help.
- The built-in Remesh modifier has a `Sharp` mode that preserves sharp edges and
  corners, but it is still a volume-style remesh route and is not our best
  primary topology generator for these garments.

QuadRemesher local source confirms the useful guide channels:

- `UseIndexedNormals` is written from `props.use_normals`.
- `UseMaterialIds` is written from `props.use_materials`.
- `AutoDetectHardEdges` is written from `props.autodetect_hard_edges`.
- The add-on tooltip says `Use Normals Splitting` is useful when most edges are
  smooth and some edge loops are sharp/creased. It warns against enabling it on
  faceted inputs.
- The add-on tooltip says material boundaries can guide the remesh and preserve
  materials. This is the strongest hook for a manual correction checkpoint.
- The vertex color map can guide local quad density, useful for fold bands,
  cuffs, hems, and small silhouette features.

## External Notes

- Blender API documents `set_sharpness_by_angle`, `shade_smooth`,
  `shade_smooth_by_angle`, and `shade_auto_smooth` as angle-based sharpness and
  smoothing operators: <https://docs.blender.org/api/current/bpy.ops.mesh.html>
  and <https://docs.blender.org/api/current/bpy.ops.object.html>.
- Blender's Remesh modifier documentation says `Sharp` mode is similar to
  Smooth but preserves sharp edges and corners:
  <https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/remesh.html>.
- Exoside's QuadRemesher docs/FAQ confirm official documentation and the
  plugin's host/version support:
  <https://exoside.com/quadremesher/quadremesher-doc/>.
- Exoside beta notes explain the intended difference between `Detect Hard Edges`
  and `Use Normals Splitting`: normals splitting is useful when most edges are
  smooth and only some edge loops are sharp/creased:
  <https://exoside.com/quadremesher/qr-beta-testing-info/>.
- Blender Artists community notes match the local code: materials and normal
  splitting can be used as manual controls, and material borders act as guides:
  <https://blenderartists.org/t/quad-remesher-auto-retopologizer/1170913/579>.
- `Mixed-Integer Quadrangulation` frames high-quality quad meshing as cross-field
  generation from sparse directional/alignment constraints, then extraction of a
  feature-aligned quad mesh:
  <https://publications.rwth-aachen.de/record/133928>.
- The MIQ PDF explicitly lists sharp features as an alignment goal for minimizing
  distance and normal noise:
  <https://graphics.rwth-aachen.de/media/papers/bommes_zimmer_2009_siggraph_011.pdf>.
- `Instant Field-Aligned Meshes` and QuadriFlow both support the same direction:
  generate field-aligned meshes from orientation/position fields, then reduce
  singularities or improve robustness:
  <https://igl.ethz.ch/projects/instant-meshes/> and
  <https://web.stanford.edu/~jingweih/papers/quadriflow/>.

## Experiment Evidence

New scripts:

- `scripts/feature_probe.py`: scans angle thresholds and counts Blender-marked
  sharp edges without running retopology.
- `scripts/quadremesher_smoke.py`: now supports
  `--mark-sharp-angle-deg`, `--shade-smooth-by-angle-deg`,
  `--shade-smooth`, `--use-normals`, `--use-materials`, and
  `--disable-auto-hard-edges`.

Feature probe on `Merged_G9o.081`:

| Angle | Sharp edges | Ratio of all edges |
| --- | ---: | ---: |
| 20 deg | 3,410 | 0.2364% |
| 25 deg | 2,219 | 0.1538% |
| 30 deg | 1,514 | 0.1049% |
| 35 deg | 1,078 | 0.0747% |
| 45 deg | 598 | 0.0414% |
| 60 deg | 295 | 0.0204% |

QuadRemesher comparison on `Merged_G9o.081`, target 20k/adaptive 70:

| Run | Guidance | Seconds | Faces | Quads | Tris | Sharp input |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| baseline | auto hard edges only | 33.721 | 25,380 | 25,366 | 14 | n/a |
| sharp35 normals | 35 deg + normals, auto hard off | 43.187 | 24,390 | 24,296 | 92 | 1,078 |
| sharp35 normals autohard | 35 deg + normals, auto hard on | 42.159 | 24,579 | 24,439 | 140 | 1,078 |
| sharp45 normals | 45 deg + normals, auto hard off | 38.156 | 25,348 | 25,256 | 90 | 598 |

Pixel comparison between the rendered baseline and `sharp35 normals` run:

| View | Mean absolute RGB delta, sampled every 4 px |
| --- | ---: |
| front | 0.106 |
| side | 0.149 |
| top | 0.146 |
| three_quarter | 0.178 |

Visual read: the 35 deg normals-guided result is very close to the baseline in
silhouette and large wrinkles. It does not obviously beat the baseline, and it
produces more triangles. This means normals splitting is technically connected
but should not be the default automatic route for this organic garment section.

## Current Strategy

Use a staged guide pipeline instead of one global sharp-angle switch:

1. Analyze mesh role: boundary count, non-manifold count, curvature/dihedral
   histogram, object dimensions, material slots, and likely garment/body role.
2. Generate a guide candidate:
   - mark high-confidence crease loops by angle;
   - keep the object smooth-shaded;
   - optionally convert curated face regions or face maps into materials;
   - optionally paint density into vertex color for cuffs, hems, folds, and
     small silhouette details.
3. Pause for manual correction only on guide data:
   - user adjusts sharp edges, seams, face maps/material bands, or density paint;
   - no manual retopology is required at this checkpoint.
4. Run QuadRemesher:
   - organic/default: `AutoDetectHardEdges=True`, `UseNormals=False`;
   - manually curated creases: `UseNormals=True`, usually
     `AutoDetectHardEdges=False`;
   - semantic/region boundaries: `UseMaterials=True`;
   - local detail: `UseVertexColorMap=True`.
5. QA:
   - render source/result in fixed views;
   - add wireframe and curvature-band overlays;
   - compute silhouette/pixel deltas;
   - reject variants with unnecessary triangle growth, obvious smoothing of
     folds, or drift at material/crease boundaries.

## Decision

Do not replace QuadRemesher's default hard-edge detection with raw Blender
angle-marked normals yet. The first automated guide pass is too blunt. Treat
Blender's angle sharpness as a seed for a guide-edit checkpoint, not as a final
constraint set.

The most promising next route is material/face-region guidance plus optional
normals splitting only where the agent has high confidence or the user has
confirmed the marked loops.
