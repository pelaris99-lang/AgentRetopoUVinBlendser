# Reasoning Architecture

Date: 2026-05-25

## Core Idea

The plugin should reason like a technical artist:

1. identify what the mesh is;
2. identify what kind of surface problem it is;
3. choose a specialized topology and UV route;
4. generate guides;
5. run candidates;
6. judge output with class-specific QA;
7. learn from the run record.

## Reasoning Layers

### 1. Evidence Layer

Inputs:

- file/folder/object names;
- collection hierarchy;
- material and texture names;
- existing UVs, vertex groups, face maps, masks;
- geometry metrics;
- multi-view renders;
- prior experiment records.

The evidence layer stores both raw facts and confidence-weighted hints.

### 2. Semantic Classifier

The classifier produces:

- `semantic_type`: body, shirt, sleeve, armor, shoe, hair, accessory, unknown;
- `subparts`: torso panel, sleeve tube, cuff, collar, shell side wall, etc.;
- `source_confidence`;
- `naming_confidence`;
- `vision_confidence`;
- `geometry_confidence`.

Naming is a strong prior but not final. Vision confirms or corrects naming.
Geometry constrains which routes are physically plausible.

### 3. Geometry Classifier

Scores:

- `hard_edge_score`;
- `thin_shell_score`;
- `tube_score`;
- `cloth_panel_score`;
- `organic_body_score`;
- `known_template_score`;
- `open_boundary_importance`;
- `scan_noise_score`.

These scores drive route selection and QA criteria.

### 4. Route Planner

The planner chooses:

- primary topology route;
- fallback topology route;
- UV route;
- guide generation method;
- manual checkpoint need;
- QA thresholds.

The planner should produce a written reason:

```json
{
  "object": "Merged_G9o.081",
  "semantic_guess": "shirt_with_sleeves",
  "geometry_guess": "thin_cloth_and_tubes",
  "primary_routes": ["tube_ring_sweep", "retopo_planes"],
  "fallback": "quadremesher_baseline",
  "reason": "high tube score and cloth panel score; open borders likely meaningful"
}
```

### 5. Guide Generator

Guide types:

- boundary loops;
- candidate seams;
- hard edge loops;
- cloth panel curves;
- tube centerlines and rings;
- density maps;
- UV island borders;
- hidden-side seam candidates.

Guides are the main user-editable layer.

### 6. Candidate Executor

Candidate executors are replaceable:

- internal algorithms;
- Blender built-ins;
- open-source-derived implementations with attribution;
- optional external adapters.

The executor never overwrites source meshes.

### 7. QA Judge

Topology judge:

- checks mesh health;
- compares silhouette and normal deltas;
- detects bad poles, triangles, ngons;
- applies route-specific criteria.

UV judge:

- checks stretch;
- checks texel density;
- checks seam visibility;
- checks island packing and material consistency;
- renders checker previews.

### 8. Learning Memory

Every run should write:

- inputs;
- classifier output;
- route decision;
- settings;
- result stats;
- visual evidence;
- judgement;
- next recommendation.

The agent should use this history to avoid repeating failed route/parameter
combinations.

## Retopo and UV Integration

Retopo route classification directly benefits UV:

- cloth panel topology implies panel UV islands;
- tube topology implies cylindrical unwrap or seam-on-hidden-side unwrap;
- hard-surface parts imply material/part island boundaries;
- body template topology implies template UV layout;
- hair cards imply strip UVs.

Therefore UV should not be a separate afterthought. It is the second consumer of
the same semantic and guide data.

## Decision Policy

Use full automation only when confidence is high and QA passes.

Use manual checkpoints when:

- semantic class is uncertain;
- thin surfaces may merge;
- visible seams are likely;
- panel/tube segmentation is ambiguous;
- UV seam placement may affect visible texture areas.

Ask the user to edit guides, not final topology or final UV islands whenever
possible.
