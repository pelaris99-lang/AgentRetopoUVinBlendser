# Grace Agent Retopo Research Report

Date: 2026-05-25

## Executive Conclusion

Research is far enough to stop pure exploration and stabilize a first plugin
prototype. The answer is not "one perfect auto-remesh button." The viable route
is an agent-controlled pipeline:

1. classify each mesh by geometry and asset role;
2. choose a route per class;
3. run a strong global candidate, currently QuadRemesher when available;
4. extract source-side guide evidence before remeshing destroys it;
5. apply conservative post-cleanup;
6. render fixed-view visual QA and pixel heatmaps;
7. require manual checkpoints only on guide data, seams, and ambiguous regions.

The current prototype is useful as a research harness and early Blender add-on.
It is not yet a final fully automatic production retopology system.

## Test Assets

| Object | Role Found | Source Size | Current Best Route |
| --- | --- | ---: | --- |
| `Merged_G9o.081` | garment / tube / cloth-panel problem | 727,702 faces | QuadRemesher baseline plus guide extraction and cleanup |
| `Merged_G9o.086` | organic body / template-like problem | 2,609,785 faces | QuadRemesher baseline, later template transfer |

## Best Retopology Candidates

### `Merged_G9o.081`

Best current candidate:

- run: `runs/quadremesher_small_20000_adaptive70`
- settings: target `20,000`, adaptive `70`
- result: 25,380 faces
- quads: 25,366
- triangles: 14
- runtime: 33.721 seconds

Visual QA:

- source/candidate mean absolute RGB difference: `0.000409`
- changed-pixel ratio: `0.001862`
- main difference zones: openings, sleeve wrinkles, panel edges, high-frequency
  fold ridges

Decision: keep as the current global baseline, but clean tiny disconnected
artifacts and do not treat it as a final UV-ready mesh.

### `Merged_G9o.086`

Best current candidate:

- run: `runs/quadremesher_large_30000_adaptive60`
- settings: target `30,000`, adaptive `60`
- result: 29,865 faces
- quads: 29,865
- triangles: 0
- runtime: 72.124 seconds

Visual QA:

- source/candidate mean absolute RGB difference: `0.000282`
- changed-pixel ratio: `0.001002`
- main difference zones: silhouettes and subtle wrinkle/detail bands

Decision: keep as organic-body baseline. Later work should test template
transfer and UV-template transfer, not only remesher settings.

## Important Negative Results

### Built-in Quadriflow

Direct Quadriflow failed on `.081` because the source mesh did not satisfy the
operator's manifold/normal preconditions. Simple normal repair and fill did not
make it robust enough.

Decision: built-in Quadriflow remains a fallback or proxy route, not the primary
engine for these dense GraceSwat assets.

### Voxel Remesh Fallback

Voxel remesh can create a mechanically valid coarse proxy, but it loses cloth
and fold detail too aggressively at practical resolutions.

Decision: use voxel/sharp remesh only as a proxy/preconditioner, not final
retopology.

### Raw Sharp-Angle Normals

Blender angle-marked sharpness connects to QuadRemesher through normals
splitting, but the experiments produced more triangles and did not beat the
baseline:

- 35 degree normals: 92 triangles
- 45 degree normals: 90 triangles
- baseline: 14 triangles

Decision: angle sharpness is a seed for guide review, not a default automatic
constraint.

### Blind UV Unwrap

Boundary plus 60-degree angle seams unwrap mechanically, but checker QA rejects
the result:

- boundary seams: 204
- angle seams: 91
- UV outside 0-1 ratio: 0.0
- visual result: poor island balance and non-semantic seam behavior around
  shoulders, torso, and sleeve transitions

Decision: UV must follow semantic guide extraction, not blind angle seams.

## Source Boundary Evidence

The accepted `.081` retopo candidate does not retain useful garment boundary
loops:

- uncleaned candidate: 204 boundary edges in 11 tiny artifact loops
- cleaned candidate: 0 boundary edges

The original `.081` source still contains useful but fragmented boundary
evidence:

- source boundary edges: 169
- boundary chains/components: 28
- largest chains: 33, 33, 22, 21 edges
- chains are open and fragmented, not clean full loops

Decision: source boundary evidence must be extracted before remeshing, clustered
into semantic guide regions, then transferred into retopology or UV guide data.

## Cleanup Finding

Tiny component cleanup is useful:

- removed 11 tiny components
- removed 179 faces
- candidate changed from 25,380 faces to 25,201 faces
- visual changed-pixel ratio rose only from `0.001862` to `0.001937`

Decision: add conservative tiny-component cleanup as a guarded post-process.
Never use it blindly on assets where small separate parts may be intentional.

## Current Plugin Capabilities

Blender panel: `View3D > Sidebar > Grace Retopo`

Operators currently exposed:

- `Probe Meshes`: write mesh inventory JSON.
- `Plan Retopo`: classify objects and write strategy plan JSON.
- `Batch Retopo`: dry-run or execute selected strategies, with QA renders.
- `Plan UV`: write UV inventory and semantic seam-plan JSON.
- `Render UV Guides`: render red/blue boundary and sharp-angle guide overlays.

Shared modules now cover:

- mesh analysis and route scoring;
- strategy selection;
- retopo runner integration;
- QA render isolation;
- UV inventory;
- semantic UV guide planning;
- renderable UV overlay generation.

## Recommended Architecture From Here

### Route Router

Do not search for one universal algorithm. The system should route by object
class:

- tube-like garments or limbs: ring/tube sweep or guided QuadRemesher;
- cloth panels: panel segmentation or RetopoPlanes-like route;
- organic body: QuadRemesher baseline first, template transfer later;
- hard surface: material and sharp-edge guided QuadRemesher;
- local defects: EasyPatch-style local repair;
- known asset classes: template fitting and transfer.

### Retopo Flow

1. Source mesh probe.
2. Source guide extraction: boundary chains, curvature bands, open/transition
   regions, symmetry, material/UV evidence if present.
3. Route decision.
4. Global candidate.
5. Tiny-component cleanup.
6. Source/candidate visual compare.
7. Local defect list.
8. Manual checkpoint only for ambiguous guides.

### UV Flow

1. UV inventory.
2. Source boundary-chain clustering.
3. Semantic seam guide proposal.
4. Visible overlay render.
5. Manual guide confirmation.
6. Seam marking and unwrap.
7. Checker QA and stretch/density report.

## Next Implementation Priorities

1. Promote visual compare and tiny-component cleanup into add-on operators.
2. Implement source-boundary-chain clustering for `.081`.
3. Transfer source guide regions to retopo candidates as material IDs or seam
   candidates.
4. Add an HTML phase report for cleanup and source guide extraction.
5. Build the first semantic UV unwrap attempt for `.081`.
6. Start a template-transfer spike for `.086`.

## Bottom Line

The project now has enough evidence to proceed as a plugin engineering effort.
QuadRemesher is the best current global retopo engine, but the reliable product
will come from the agent's classification, guide extraction, visual QA, cleanup,
and staged manual checkpoints around semantics.
