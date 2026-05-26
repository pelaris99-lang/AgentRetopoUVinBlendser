# Auto UV Research Plan

Date: 2026-05-25

## Thesis

Once the plugin can classify and split assets by semantic region, it has already
solved much of automatic UV unwrapping. The same guide data used for retopology
can become UV seams, island borders, and texel-density rules.

## Research Questions

1. Can naming, material, and visual classification predict good UV island
   groups?
2. Can cloth panel boundaries become UV seams with minimal manual editing?
3. Can tube ring-sweep topology unwrap cleanly with one hidden-side seam?
4. Can hard-surface material and bevel boundaries produce predictable islands?
5. Can the agent judge UV seam visibility from rendered views?
6. Can UV stretch and texel density be scored automatically enough for batch
   acceptance?

## Object-Specific UV Routes

### Organic Body

Route:

- prefer template UV transfer when body template is known;
- otherwise generate seams along hidden/back/inside zones;
- protect face, hands, joints, and deformation-critical areas.

QA:

- stretch heatmap;
- checker preview;
- symmetry and UDIM consistency;
- seam visibility from front/side/three-quarter views.

### Cloth Panels

Route:

- use detected garment panels as UV islands;
- preserve hems, cuffs, collar, and seam lines;
- unwrap each panel as a flattened sheet;
- maintain consistent texel density across matching panels.

QA:

- panel island shape vs source panel shape;
- border stretch;
- seam visibility;
- island packing efficiency.

### Tubes

Route:

- choose one seam along least visible side or existing garment seam;
- unwrap as cylinder/strip;
- preserve ring order and end loops;
- handle cuffs as separate islands if needed.

QA:

- ring-to-UV monotonicity;
- low twist;
- checker continuity;
- seam hidden-side score.

### Hard Surface

Route:

- material/part boundaries become island boundaries;
- large planar faces get separate or grouped islands;
- bevel strips may become thin islands or remain attached depending on width;
- preserve sharp edges as seams when they reduce stretch or hide cuts.

QA:

- planar island straightness;
- bevel texel density;
- seam count vs visibility;
- material island consistency.

### Thin Shells

Route:

- separate outer surface, inner surface, and side walls;
- keep side-wall UV strips controlled;
- avoid overlap unless explicitly allowed.

QA:

- inner/outer separation;
- thickness wall continuity;
- no accidental merged UV islands.

### Hair Cards

Route:

- preserve each card or card group as a strip;
- align UVs along strand direction;
- pack strips consistently.

QA:

- strip direction;
- non-overlap policy;
- alpha texture compatibility.

## Proposed Milestones

### UV-0: Inventory

- Report existing UV maps, material slots, image textures, UDIM naming, and
  object/collection names.
- Detect whether UVs already exist and whether they appear usable.

### UV-1: Seam Candidate Generation

- Generate seam candidates from:
  - topology guide boundaries;
  - material boundaries;
  - open borders;
  - hidden-side view analysis;
  - tube centerline orientation;
  - cloth panel segmentation.

Output:

- seam candidate attributes;
- preview render with seam overlays;
- `uv_plan.json`.

### UV-2: Blender Unwrap Baseline

- Use Blender built-ins first:
  - mark seams;
  - unwrap;
  - average island scale;
  - pack islands.
- Save checker preview and stretch report.

### UV-3: Route-Specific UV

- Tube cylindrical unwrap.
- Cloth panel flattening.
- Hard-surface planar/material unwrap.
- Template UV transfer for known bodies.

### UV-4: UV QA Judge

Metrics:

- stretch distribution;
- texel density variance;
- island count;
- island area usage;
- seam visibility score;
- overlap detection;
- material/UDIM assignment correctness.

### UV-5: Manual Guide Checkpoint

User edits:

- UV seam guides;
- island grouping;
- protected visible regions;
- density/UDIM targets.

The plugin reruns unwrap after guide edits.

## Engineering Deliverables

- `uv_analysis.py`: UV map inventory and stretch metrics.
- `uv_guides.py`: seam candidate generation from semantic/retopo guides.
- `uv_runner.py`: built-in unwrap and pack execution.
- `uv_qa.py`: checker renders, stretch reports, seam visibility scoring.
- `scripts/uv_probe.py`: headless UV inventory.
- `scripts/auto_uv_candidate.py`: headless UV candidate generation.
- `docs/UV_EXPERIMENT_LOG.md`: UV-specific run records.

## First UV Experiment

Run UV inventory on the current test scene:

1. list UV maps/materials/textures for `.081` and `.086`;
2. render seam-risk views;
3. generate UV route recommendations from existing route scores;
4. do not unwrap yet.

Then run a baseline unwrap only on an accepted retopo candidate, not directly on
the dense source mesh.
