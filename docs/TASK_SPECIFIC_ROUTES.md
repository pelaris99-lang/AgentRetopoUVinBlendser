# Task-Specific Retopology Routes

Date: 2026-05-25

The useful automation target is not one universal retopo algorithm. It is a
router that understands object nature, failure modes, and required precision.

## Classification Axes

Every object should be scored along these axes before choosing a route:

| Axis | Values | Why it matters |
| --- | --- | --- |
| Surface behavior | hard, soft, cloth, skin, fiber | Decides whether sharp corners, folds, or smooth flow matter most. |
| Thickness | solid/thick, shell/thin, paper-thin, tube | Thin shells fail from surface merging; tubes want ring flow. |
| Topological openness | closed, open borders, many holes | Quadriflow needs manifold input; cloth often has meaningful open borders. |
| Shape primitive | blob, panel, tube, branching tube, mechanical part | Determines whether a template, panel, ring sweep, or field remesh is suitable. |
| Semantic structure | known body/garment/accessory/unknown | Known classes can use templates and role-specific QA. |
| Precision target | silhouette, edge position, fold retention, deformation loops | Different assets tolerate different errors. |

## Object Classes

### Hard Surface Thick Objects

Examples: armor plates, buckles, devices, weapon parts, shoes with rigid soles.

Difficulty:

- Sharp edges and flat planes must stay exact.
- Rounded bevels need enough support loops.
- Global remesh can drift from planar faces and soften bevel corners.

Likely errors:

- corner rounding;
- bevel collapse;
- diagonal flow across flat panels;
- material seams ignored;
- small holes filled or warped.

Precision requirement:

- high positional accuracy at silhouette and hard edges;
- lower density allowed on large flat faces;
- topology should respect material/part boundaries.

Custom route:

1. Detect planar regions and sharp feature loops.
2. Split or mark material/part boundaries.
3. QuadRemesher with `UseMaterials=True`, `UseNormals=True`, and usually
   `AutoDetectHardEdges=False` after curated guide edges.
4. Post-process: planarize large faces, add bevel support loops only where
   needed, shrinkwrap with low offset.
5. QA: hard-edge pixel overlay, normal-angle error, bevel radius preservation.

Fallback route:

- For simple mechanical parts, template or primitive reconstruction may beat
  remeshing. Detect boxes/cylinders/planes and rebuild procedurally.

### Soft Organic Thick Objects

Examples: body, face, limbs, muscles, organic props.

Difficulty:

- Needs smooth, deformation-friendly flow.
- Sharp detection is less important than anatomical loop direction.
- Over-constraining normals creates triangle/pole clutter.

Likely errors:

- poles near joints or face features;
- uneven quad density;
- silhouette shrinkage from too aggressive smoothing;
- loss of mouth/eye/finger loops if no semantic guide.

Precision requirement:

- medium-high silhouette accuracy;
- high loop quality around joints and expression/deformation zones;
- moderate surface micro-detail can come from normal/displacement transfer.

Custom route:

1. Classify body part or use template if known.
2. Prefer template transfer for known body class.
3. If no template, QuadRemesher baseline with `UseNormals=False`,
   `AutoDetectHardEdges=False/low`, higher adaptive curvature.
4. Shrinkwrap and transfer normals/detail.
5. QA: deformation-zone pole map, silhouette, smooth normal deviation.

Fallback route:

- Voxel/sharp remesh only as manifold proxy, not final output.

### Thin Cloth Panels

Examples: shirt panels, skirts, sleeves, capes, cloth flaps.

Difficulty:

- Thin front/back surfaces can merge.
- Open borders are meaningful and must not be closed.
- Folds should influence density but not become hard seams.
- Real topology should often follow garment panels, not arbitrary curvature.

Likely errors:

- front/back snapping together;
- sleeve openings collapsed;
- hem/cuff borders drift;
- fold ridges over-constrain and create triangles;
- global solver ignores sewing-panel structure.

Precision requirement:

- very high border accuracy at hems/cuffs/necklines;
- medium surface fold accuracy, usually via density and shrinkwrap;
- clean quad strips along panel directions.

Custom route:

1. Detect boundary loops and cloth-panel candidates.
2. Use RetopoPlanes/3DtoPatterns-style route for panel layout when possible.
3. Use QuadRemesher only as baseline or for irregular panel interiors.
4. Feed material/face-region boundaries to QuadRemesher if panels are marked.
5. Use vertex color density for fold bands and cuffs.
6. QA: border loop match, no front/back merge, fold-band density, silhouette.

Manual checkpoint:

- User edits only panel curves, seam loops, and density paint. No manual
  retopology should be required.

### Tubular Soft Objects

Examples: sleeves, pants legs, arms, straps, belts, tails, ropes.

Difficulty:

- A global field solver may twist loops or place poles on the tube side.
- End loops must remain circular/elliptical and usable.
- Folds can create misleading transverse ridges.

Likely errors:

- spiral topology;
- inconsistent ring counts;
- pinched poles along the visible side;
- bad end caps/opening borders.

Precision requirement:

- high ring consistency for deformation;
- high border accuracy at openings;
- medium fold accuracy handled by projection/density.

Custom route:

1. Detect tube axis or centerline.
2. Slice along the axis into cross-sections.
3. Sample fixed vertex count per ring.
4. Connect rings into quads.
5. Shrinkwrap to source and optionally add fold density bands.

Best first target:

- Sleeves in `Merged_G9o.081`. This route may outperform QuadRemesher for the
  sleeve portions because it encodes the expected topology directly.

### Thin Hard Shells

Examples: armor shells, mask pieces, plates, badges, layered rigid cloth.

Difficulty:

- Has both hard-surface edge precision and thin-shell merge risks.
- Thickness may be intentional and must be preserved.

Likely errors:

- shell sides fused;
- bevel/support edges erased;
- interior/exterior normals confused;
- border thickness shrinks.

Precision requirement:

- very high edge and thickness preservation;
- high normal consistency;
- lower density on flat panels.

Custom route:

1. Separate inner/outer surfaces if detectable.
2. Preserve border loops and thickness side walls.
3. QuadRemesher or procedural panel reconstruction per side.
4. Bridge side walls with controlled edge counts.
5. QA: thickness histogram, border overlay, normal orientation.

### Hair/Fiber/Card Masses

Examples: hair chunks, fur clumps, stylized strips.

Difficulty:

- Dense source may be many thin cards or irregular fibers.
- All-quad remesh may destroy intended card structure.

Likely errors:

- cards fused into blobs;
- edge direction ignores strand flow;
- small gaps disappear;
- excessive topology for no deformation value.

Precision requirement:

- depends on target: cards need strip preservation; sculpted clumps need
  silhouette and strand-flow preservation.

Custom route:

- Card-like: detect and preserve cards as strips; rebuild as ribbon quads.
- Sculpted clumps: QuadRemesher with density along flow ridges, or template
  hair-shell chunks.

QA:

- gap preservation, strip count, strand direction consistency.

### Scans / Sculpted Blobs

Examples: single dense sculpt chunks, scans, noisy merged surfaces.

Difficulty:

- Non-manifold edges and inconsistent normals break Quadriflow.
- Surface noise produces bad feature guides.

Likely errors:

- topology follows noise;
- holes close incorrectly;
- excessive density in unimportant noisy areas.

Precision requirement:

- silhouette and major form first;
- micro-detail transferred by normal/displacement maps.

Custom route:

1. Clean/repair normals and loose geometry.
2. Build a conservative proxy with voxel/sharp remesh or decimate.
3. Run QuadRemesher on proxy or source depending on stability.
4. Shrinkwrap to original and transfer detail.

QA:

- silhouette, volume preservation, normal-map transfer quality.

## Recommended Router

The router should not choose one label only. It should produce scores:

- `hard_edge_score`
- `thin_shell_score`
- `tube_score`
- `cloth_panel_score`
- `organic_body_score`
- `known_template_score`
- `open_boundary_importance`
- `noise_or_scan_score`

Then choose a route:

| Dominant score | Preferred route |
| --- | --- |
| high known template | template transfer |
| high tube | ring sweep |
| high cloth panel | RetopoPlanes / pattern segmentation |
| high hard edge + thick | guided QuadRemesher or procedural rebuild |
| high hard edge + thin shell | side-separated shell route |
| high organic smooth | template or QuadRemesher baseline |
| high scan/noise | proxy cleanup then remesh |
| local failure only | EasyPatch repair |

## GraceSwat Guess

For the current two test meshes:

- `Merged_G9o.081` looks like a garment/upper-body clothing chunk with sleeves.
  Best custom routes to test next:
  1. tube/ring sweep on sleeve-like parts;
  2. RetopoPlanes/panel route for shirt/cloth surfaces;
  3. QuadRemesher baseline as global fallback;
  4. EasyPatch repair for triangle clusters or bad borders.
- `Merged_G9o.086` looks more body-like by dimensions. Best custom routes:
  1. template transfer if it matches a known MetaHuman/G9 body region;
  2. QuadRemesher baseline if template is unavailable;
  3. local patch repair only where QA detects visible issues.

## Next Experiment

Build a classifier report that records:

- sorted dimension ratios;
- boundary/non-manifold counts;
- material and UV island counts;
- curvature/dihedral histogram;
- tube-likeness score;
- panel-likeness score;
- hard-edge score;
- recommended primary route and fallback route.

Then run it on `Merged_G9o.081` and `Merged_G9o.086` before launching more
remesh tests.
