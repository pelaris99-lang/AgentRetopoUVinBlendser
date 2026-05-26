# Context

## Mission

Build an Agent-assisted batch retopology system for GraceSwat. The system should
inspect dense Blender meshes, classify the visual/object type, choose a retopo
strategy, run the strategy, produce visual QA evidence, learn from failures, and
gradually converge on reliable automatic topology for repeated asset batches.

## Working Hypothesis

No single remesher will solve the whole character. The useful product is an
orchestrator that combines:

- Blender built-in Quadriflow and Voxel Remesh.
- Optional external tools such as QuadRemesher when installed.
- Patch and cleanup tools for local repairs.
- Shrinkwrap/subdivision projection back to the original dense surface.
- Visual QA from consistent camera views.
- Metric QA from mesh statistics, face count drift, boundary preservation, and
  result/source silhouette comparison.

## Current Scene Facts

Initial probe of
`GraceSwat_MetaHuman_RetopoTest.blend` found two mesh objects:

| Object | Vertices | Faces | Dimensions |
| --- | ---: | ---: | --- |
| Merged_G9o.086 | 2,594,360 | 2,609,785 | 0.442 x 0.999 x 0.288 |
| Merged_G9o.081 | 715,061 | 727,702 | 1.166 x 0.385 x 0.197 |

The first object looks dimensionally like a vertical organic body candidate. The
second is wider and flatter, so it should be treated as a different class until
visual QA confirms whether it is hair, clothing, gear, or another component.

## Architecture

- `addon/grace_agent_retopo`: Blender add-on package for interactive use.
- `scripts/run_scene_probe.py`: Headless scene/object inventory.
- `scripts/batch_retopo.py`: Headless strategy planning and optional execution.
- `docs/EXPERIMENT_LOG.md`: One entry per run; includes settings, evidence, and
  decision.
- `docs/PLUGIN_SURVEY.md`: Local and external tool capability map.
- `runs/`: Generated reports, renders, and candidate `.blend` files.

## Safety Rules

- Never modify source objects in place. Duplicate first.
- Never overwrite production `.blend` files from an automated experiment.
- Store all run outputs in a timestamped folder.
- Treat all proprietary add-ons as black-box operators unless licensing allows
  deeper reuse.
- Record exact operator settings for every candidate.

## First Milestone

Milestone 1 is not "perfect topology." It is a repeatable experimental loop:

1. Probe scene.
2. Classify objects.
3. Generate retopo plans.
4. Execute a low-risk draft pass.
5. Render consistent QA views.
6. Write a report that an Agent can compare against the next run.

