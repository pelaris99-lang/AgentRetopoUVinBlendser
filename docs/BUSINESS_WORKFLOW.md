# Business Workflow

Date: 2026-05-25

## Workflow Summary

The production workflow is:

1. ingest dense character assets;
2. classify objects and subregions;
3. generate route-specific topology guides;
4. optionally ask the user to correct guides;
5. run retopology candidates;
6. QA topology;
7. generate UV seams and unwrap candidates;
8. QA UVs;
9. export accepted low/medium topology assets with reports.

## Asset Ingest

Inputs:

- `.blend`, `.obj`, `.fbx`, or selected Blender objects;
- folder names and file names;
- object names, collection names, material names, texture names;
- existing UV maps, vertex groups, face sets, masks, custom attributes;
- optional user role hints.

Outputs:

- normalized object inventory;
- semantic prior from names and folder structure;
- geometry metrics;
- preview renders.

## Classification

Classification combines:

- naming/path/material priors;
- geometry metrics;
- rendered-view LLM vision;
- known template matches.

Output classes:

- organic body;
- cloth panel;
- tubular cloth/soft object;
- hard-surface thick object;
- thin hard shell;
- hair/fiber/card mass;
- scan/sculpt blob;
- unknown mixed asset.

## Retopology Route Selection

Each object gets:

- primary route;
- fallback route;
- manual checkpoint policy;
- expected QA criteria.

Examples:

- Sleeve: tube ring sweep first, QuadRemesher baseline fallback.
- Shirt torso: RetopoPlanes/panel route first, QuadRemesher fallback.
- Body: template transfer first if available, organic QuadRemesher fallback.
- Armor shell: hard-edge/material-guided route first.
- Bad local region: EasyPatch-style local repair.

## Topology QA

Topology QA includes:

- face count and quad/triangle/ngon counts;
- nonmanifold and boundary changes;
- silhouette delta;
- normal delta;
- fold/border/feature preservation;
- pole density and bad-pole location;
- route-specific checks, such as ring consistency for tubes.

Acceptance states:

- `accepted`: safe candidate;
- `needs_manual_guide`: route is right but guide confidence is low;
- `needs_alternative_route`: output failed by class-specific criteria;
- `rejected`: geometry or visual failure.

## UV Workflow

Automatic UV starts after topology route classification because the semantic
split already tells us how UV islands should be organized.

Retopo guide data reused for UV:

- cloth panel boundaries become UV islands;
- sleeve/tube ring ends become island borders;
- hard-surface material/part boundaries become seams;
- hidden/back-facing areas are preferred seam locations;
- hair cards retain strip UVs;
- body template regions map to known body UV layouts.

UV QA includes:

- stretch heatmap;
- checker preview;
- texel density distribution;
- island count and packing efficiency;
- seam visibility score from camera views;
- material/UDIM assignment consistency.

## Batch Reporting

Each batch should output:

- `analysis.json`;
- `retopo_plan.json`;
- candidate `.blend` files;
- topology QA renders;
- UV QA renders;
- `uv_plan.json`;
- final decision summary;
- experiment markdown entry.

## Human Roles

Artist:

- corrects semantic/guide mistakes;
- approves topology and UV previews.

Technical artist:

- tunes route presets;
- adds templates and production rules;
- reviews batch failure patterns.

Agent:

- runs analysis and candidates;
- compares outputs;
- writes experiment records;
- suggests the next route.
