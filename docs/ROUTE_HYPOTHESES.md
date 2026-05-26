# Retopology Route Hypotheses

Date: 2026-05-25

This note collects plausible routes beyond direct QuadRemesher. It is based on
the current GraceSwat experiments plus a second pass over the local Blender
plugin library.

For the object-type matrix and task-specific precision/error analysis, see
`docs/TASK_SPECIFIC_ROUTES.md`.

## Plugin Evidence

Local library:

- `QuadRemesher`: strong global all-quad candidate; exposes normals, materials,
  hard-edge detection, vertex color density, and symmetry guide channels.
- `EasyPatch`: not a global remesher. It implements N-sided quad patching for
  3-6 boundary loops, pattern selection, integer linear programming with CBC,
  Dijkstra pathing, BVH snapping, and fairing/smoothing. This is a strong local
  repair or guided-patch engine.
- `N-Gone Pro`: mainly low-poly/triangulated export preparation, decimate,
  data-transfer normals, merge-by-distance, UV projection, and voxel remesh
  with volume/color preservation. It is useful as a cleanup/LOD/data-transfer
  route, not as final all-quad topology.
- `MACHIN3tools`: useful mesh cleanup, surface slide, knife/mesh cut, smart
  edge/face, bridge, crease/sharp/bevel toggles, and raycast utilities. Best as
  an interactive or scripted local edit toolkit.
- `Retopo Planes v1.5`: a Geometry Nodes asset, not a normal Python add-on. The
  blend contains node groups such as `RetopoPlanes`, `3DtoPatterns`,
  `AutoFillMainMultiAdjacent`, `SpeedyQuadFill`, `PatternLoops`,
  `CalculateBorderResampleByCrease`, `SnapToBorderAndSelf`, and
  `StoreBorderPointCount`. This looks highly relevant to cloth/pattern-based
  retopology.

## Route A - QuadRemesher + Guide Maps

Current baseline. Keep QuadRemesher as the global retopo engine, but feed it
better guide data:

- Use `AutoDetectHardEdges=True`, `UseNormals=False` for organic default.
- Use material IDs for semantic or manually corrected boundaries.
- Use vertex color density for cuffs, hems, folds, and high-curvature details.
- Use normals splitting only on confirmed crease loops, not all angle-marked
  edges.

Confidence: high.

Risk: raw sharp-edge candidates add triangles and can over-constrain the field.

First validation:

- Generate vertex color density from curvature/fold-band scores and compare
  with the current 20k/adaptive70 baseline.

## Route B - Pattern/Panel Segmentation for Cloth

Treat garments as sewn panels, not arbitrary sculpture.

Pipeline guess:

1. Detect open borders, seam-like curvature ridges, material/UV islands, and
   long boundary loops.
2. Split or mark likely cloth panels.
3. Retopo each panel as a 2D-ish quad sheet.
4. Snap/shrinkwrap the panel back to the dense source.
5. Stitch or bridge neighboring panel borders.

Local evidence:

- `Retopo Planes v1.5` has `3DtoPatterns`, `PatternLoops`, `AutoFill`,
  `SpeedyQuadFill`, border curves, crease density, and snapping node groups.
- EasyPatch also implements N-sided pattern quadrangulation.

Confidence: high for shirts, sleeves, trousers, skirts, cloth panels.

Risk: needs robust seam/panel detection or a manual guide checkpoint.

First validation:

- Append RetopoPlanes node groups into a test copy and inspect whether
  `SourceShirt` style setup can be adapted to `Merged_G9o.081`.

## Route C - Tube/Ring Sweep Retopology

For sleeves, arms, legs, ropes, hair tubes, belts, and cuffs, do not use a
general field solver. Infer a medial axis and build rings.

Pipeline guess:

1. Classify object or component as tube-like using bounding box ratios,
   cross-section stability, and skeleton/axis fit.
2. Slice along the principal axis or centerline.
3. Sample each cross-section into equal-count rings.
4. Connect rings into a clean quad tube.
5. Project to the original dense mesh and preserve end borders.

Confidence: high for sleeves/limbs and probably relevant to `Merged_G9o.081`.

Risk: branching, pinched cloth, and merged torso areas need segmentation first.

First validation:

- On each sleeve-like island, compare a 24/32/48-ring tube sweep against
  QuadRemesher output. Use silhouette and fold retention metrics.

## Route D - RetopoPlanes as a Semi-Automatic Cloth Engine

Use the Retopo Planes Geometry Nodes system as a middle layer:

- Agent generates or places low-density planes/curves over source regions.
- RetopoPlanes auto-fills, snaps borders, handles density/crease controls, and
  exposes debug outputs.
- User only corrects planes/seams when the generated pattern is wrong.

Confidence: medium-high, because the asset is clearly built for cloth/pattern
retopology and includes a demo shirt.

Risk: automating a GN asset is more fragile than calling Python operators.

First validation:

- Create a tiny harness that appends the `RetopoPlanes` node group and applies
  it to a duplicate object, then records the available modifier sockets and
  evaluated mesh stats.

## Route E - QuadRemesher Global + EasyPatch Local Repair

Do not expect one global remesh to be perfect. Accept a good global result, then
repair bad zones with deterministic patching.

Pipeline guess:

1. Run QuadRemesher baseline.
2. Detect bad zones: triangles, poles too close to feature lines, open borders,
   pinched folds, high pixel/normal error.
3. Cut out a local boundary loop around the bad zone.
4. Use EasyPatch-style pattern quadrangulation to fill the region.
5. Snap/fair the patch to the source.

Confidence: medium-high.

Risk: automatic boundary selection is the hard part.

First validation:

- Pick a known triangle cluster from the QuadRemesher output and test whether an
  EasyPatch-like scripted boundary fill can replace it cleanly.

## Route F - Template Transfer

For MetaHuman/G9-derived objects, exploit prior structure instead of remeshing
from nothing.

Pipeline guess:

1. Maintain template topologies for body, shirt torso, sleeve, pants, shoe,
   glove, etc.
2. Classify the dense object into a known role.
3. Fit the template with shrinkwrap/laplacian deformation/cage fitting.
4. Transfer details by shrinkwrap and data transfer.

Confidence: very high when object class is known.

Risk: requires building a template library and robust fitting.

First validation:

- Extract or create one sleeve template and fit it to the sleeve part of
  `Merged_G9o.081`.

## Route G - Voxel or Sharp Remesh as Manifold Preconditioner

Use Blender's volume remesh only as a temporary manifold repair stage, not final
topology.

Pipeline guess:

1. Duplicate and apply scale.
2. Run conservative voxel/sharp remesh to make a manifold proxy.
3. Use proxy for feature extraction, segmentation, or Quadriflow precondition.
4. Project final topology back to the original high-density source.

Confidence: medium.

Risk: too much detail loss if proxy resolution is low; too slow if high.

First validation:

- Try Blender Remesh Modifier `SHARP` mode at several octree depths and compare
  its feature-map quality, not its final topology quality.

## Route H - Decimate/Data-Transfer LOD Route

N-Gone Pro's low-poly workflow is not final retopology, but it can produce fast
proxy meshes and preserve shading through data transfer.

Use cases:

- preview LOD;
- collision mesh;
- fast mesh classification;
- source-to-result normal/color transfer after a true quad remesh.

Confidence: medium for proxy/LOD, low for final all-quad retopo.

First validation:

- Compare N-Gone-style decimated proxy against voxel proxy as a feature
  extraction surface.

## Route I - Agent Visual Loop as Strategy Router

The agent should not search one universal algorithm. It should classify the
object first:

- tube-like: ring sweep;
- cloth panel: RetopoPlanes/pattern segmentation;
- organic smooth body: QuadRemesher baseline;
- hard-surface accessory: hard-edge/material-guided QuadRemesher;
- bad local zones: EasyPatch repair;
- known asset class: template transfer.

Confidence: high as orchestration strategy.

Risk: requires a growing benchmark set and saved failure cases.

First validation:

- Add an object classifier report to the scene probe: dimensions, boundary
  loops, curvature histogram, material/UV island count, tube-likeness score,
  cloth-panel score, and recommended route.

## Current Best Guess

The strongest near-term path is not "QuadRemesher but smarter settings"; it is a
router:

1. Run analysis/classification.
2. Try QuadRemesher baseline.
3. If cloth-panel signals are strong, test RetopoPlanes/pattern route.
4. If tube signals are strong, test ring-sweep route.
5. Use EasyPatch for local repair.
6. Use shrinkwrap/data transfer as a common finishing pass.

The highest-upside research branch is RetopoPlanes + tube/ring sweep, because
GraceSwat's current test objects look garment-like rather than arbitrary
sculpture.
