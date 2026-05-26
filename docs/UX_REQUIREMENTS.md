# UX and Requirements

Date: 2026-05-25

## Product Intent

Grace Agent Retopo is not a single "auto retopo" button. It is an assisted
production workflow for dense character assets:

1. understand what each mesh represents;
2. choose a task-specific topology route;
3. generate editable guides;
4. run retopology and later UV operations;
5. show visual and metric QA evidence;
6. keep experiment records so the agent improves over time.

## Target Users

- Character artists who have dense sculpt/scan/MetaHuman-derived assets.
- Technical artists who need repeatable batch retopology and UV prep.
- Pipeline users who want candidates, reports, and controllable checkpoints
  rather than a destructive black-box operator.

## User Experience Principles

- The original high-density mesh is never edited in place.
- The user should correct guides, not hand-retopologize full meshes.
- Every automated result must be inspectable from fixed camera views.
- The plugin should explain why it chose a route in production language:
  "cloth panel", "tube sleeve", "hard shell", "organic body", "hair card".
- The UI should show confidence, risk, and next best action.
- Batch mode should run unattended, but stop at explicit manual checkpoints when
  guide confidence is low.

## Primary Workflows

### 1. Scene Diagnosis

User action:

- Pick one object, selected objects, or the whole scene.
- Click `Analyze`.

Plugin output:

- semantic guess from names, folders, materials, collections, UVs, and rendered
  thumbnails;
- geometric metrics: dimensions, thickness, boundary loops, nonmanifold edges,
  tube/panel/body/hard-surface scores;
- recommended route list;
- expected risks.

### 2. Guide Generation

User action:

- Click `Generate Guides`.

Plugin output:

- candidate seam/edge loops;
- panel boundaries;
- tube centerlines and rings;
- hard-edge guides;
- density maps for folds, cuffs, bevels, face features;
- optional UV seam candidates.

Manual checkpoint:

- User edits only guide curves, seam loops, material regions, density paint, or
  UV island boundaries.

### 3. Retopology Candidate Run

User action:

- Select route or accept recommended route.
- Click `Run Candidate`.

Plugin output:

- candidate retopo mesh;
- report JSON;
- fixed-view renders;
- wireframe/normal/silhouette overlays;
- route-specific QA results.

### 4. Auto UV Candidate Run

User action:

- After a topology candidate is accepted, click `Generate UV Plan` or
  `Unwrap Candidate`.

Plugin output:

- UV seam proposal using the same semantic/guide data;
- unwrapped UV islands;
- packing candidate;
- checker/texel-density preview;
- stretch and seam-visibility report.

### 5. Batch Mode

User action:

- Choose root asset folder or scene collection.
- Choose quality preset and stop conditions.

Plugin output:

- one folder per object/candidate;
- HTML or JSON batch summary;
- accepted/warn/rejected state;
- links to renders, UV previews, and candidate `.blend` files.

## Requirements

### Functional

- Analyze object identity from naming, path, collection, materials, UVs, bones,
  and multi-view renders.
- Compute route scores for hard surface, organic, cloth panel, tube, thin shell,
  hair/card, and scan/noise.
- Generate retopo strategy plans before execution.
- Run route-specific candidates:
  - QuadRemesher/field baseline;
  - tube ring sweep;
  - cloth panel/pattern route;
  - hard-surface guide route;
  - template transfer;
  - local patch repair.
- Generate UV research/candidate plans after retopo route classification.
- Produce visual QA and metric QA for both topology and UV.
- Save every run as a reproducible experiment.

### Non-Functional

- Safe by default: duplicate inputs and write into run folders.
- Deterministic enough for comparison: record all settings and seeds.
- Extensible: external tools remain adapters, not hard dependencies.
- Long-running tasks should expose progress and recoverable output.
- The plugin should be useful even when only Blender built-ins are available.

## Out of Scope for Early Milestones

- Fully replacing commercial remeshing engines in milestone 1.
- Perfect topology for every asset category.
- Fully automatic final UV approval without stretch/visibility QA.
- Legal reuse of unknown closed-source algorithms. Open-source reuse must keep
  license and attribution.
