# Experiment Index

This folder stores one record per retopology experiment. The short summary lives
in `../EXPERIMENT_LOG.md`; these files keep the reproducible details.

| ID | Date | Experiment | Status | Key lesson |
| --- | --- | --- | --- | --- |
| 000 | 2026-05-25 | Project start | Complete | Build an agent loop, not a single remesh button. |
| 001 | 2026-05-25 | Scene probe and dry-run plan | Complete | Two dense meshes found; built-in Quadriflow is the only registered remesher in headless Blender. |
| 002 | 2026-05-25 | Direct Quadriflow on `Merged_G9o.081` | Failed usefully | Operator failure must stop post-processing and QA renders. |
| 003 | 2026-05-25 | Normal consistency and manifold repair | Failed usefully | Simple normal repair/fill is insufficient for this mesh. |
| 004 | 2026-05-25 | Voxel fallback scale bug | Failed usefully | Apply scale before scale-sensitive remesh operators. |
| 005 | 2026-05-25 | Voxel-only calibration at 30 divisions | Accepted as coarse calibration | Coarse voxel route is fast but visibly loses cloth detail. |
| 006 | 2026-05-25 | Voxel 30 plus Quadriflow | Mechanically successful | Fallback route works, but output is too lossy for final quality. |
| 007 | 2026-05-25 | Corrected voxel-only calibration at 30 divisions | Complete | True 30 divisions is only 502 quads and too coarse for quality. |
| 008 | 2026-05-25 | QuadRemesher smoke test | Complete | Engine works headlessly despite add-on preference registration warning. |
| 009 | 2026-05-25 | QuadRemesher on `Merged_G9o.081` | Complete | Handles the mesh directly and preserves detail better than voxel fallback. |
| 010 | 2026-05-25 | QuadRemesher 20k target adaptive 70 on `Merged_G9o.081` | Complete | Quality-priority baseline for the small mesh. |
| 011 | 2026-05-25 | QuadRemesher 30k target adaptive 60 on `Merged_G9o.086` | Complete | Stable on 2.61M-face body mesh; produced 29,865 all-quad faces. |
| 012 | 2026-05-25 | QuadRemesher manual headless loader smoke | Complete | Manual loader avoids traceback and runs cleanly. |
| 013 | 2026-05-25 | Feature guidance research | Complete | Raw Blender angle-marked normals connect to QuadRemesher but regress triangle cleanliness; use as guide seeds, not default constraints. |
| 014 | 2026-05-25 | Task-specific route router | Complete | `.081` routes as garment/tube/panel; `.086` routes as organic body/template. |
| 015 | 2026-05-25 | Phase report generator and UV-0 inventory | Complete | HTML phase reports now generate; UV inventory shows both test meshes need new UVs from semantic route guides. |
| 016 | 2026-05-25 | UV seam guide overlay | Complete | Renderable red/blue guide curves make boundary and sharp-angle UV evidence inspectable in the HTML report. |
| 017 | 2026-05-25 | Source candidate visual compare | Complete | Fixed-camera source/candidate renders and diff heatmaps turn visual QA into repeatable evidence. |
| 018 | 2026-05-25 | Large organic visual compare | Complete | The same visual QA harness works on `.086` and keeps the organic body baseline measurable. |
| 019 | 2026-05-25 | Nightly progress dashboard | Complete | A single HTML dashboard now links reports, previews, latest experiments, and key artifacts. |
| 020 | 2026-05-25 | Add-on UV plan operator | Complete | UV inventory and semantic seam planning now have a sidebar button and operator smoke test. |
| 021 | 2026-05-25 | Add-on UV overlay operator | Complete | Renderable seam-guide overlays now have shared module code, a script entry, and a sidebar button. |
| 022 | 2026-05-25 | UV baseline unwrap small | Failed usefully | Boundary plus angle seams unwrap mechanically but checker QA rejects the result as non-semantic. |
| 023 | 2026-05-25 | Render isolation and component probe | Complete | QA renders now isolate requested objects; connected components detect artifacts but not semantic cloth regions. |
| 024 | 2026-05-25 | Tiny component cleanup | Complete | Removing 11 tiny artifact components cleans the candidate but slightly raises global pixel difference. |
| 025 | 2026-05-25 | Boundary loop probe | Complete | Existing boundary loops are artifact loops; cleaned candidate has no true boundary loops for semantic UV seams. |
| 026 | 2026-05-25 | Source boundary loop probe | Complete | Source `.081` keeps fragmented boundary-chain evidence that should be clustered before remeshing. |
| 027 | 2026-05-25 | Report and plugin cleanup | Complete | Research report, install docs, status docs, dashboard links, and a clean add-on zip are now in place. |
| 028 | 2026-05-25 | Feature Curve Lab prototype | Complete | Multi-scale feature clouds filter noisy high-frequency points into editable guide/UV curve candidates with manual guide heads. |
| 029 | 2026-05-25 | Guide segment growth prototype | Complete | The first supervised growth operator appends one bounded segment, moves the guide head, and stops at `needs_review`. |
| 030 | 2026-05-25 | Supervised QR QA with surface paths | Complete | Zero-start supervised flow now reaches QR, and AGRT curves project through surface adjacency paths with zero fallback in the final QA run. |
| 031 | 2026-05-25 | Beveled cube guidance smoke | Complete | Accepted AGRT curves really feed QuadRemesher, but the test proves unreviewed candidate lines must not enter QR automatically. |
