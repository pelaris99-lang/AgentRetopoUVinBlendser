# 000 - Project Start

## Question

Can this become a repeatable Agent-assisted retopology工程 rather than a one-off
manual Blender operation?

## Hypothesis

The right first milestone is an experiment loop: inspect mesh, choose strategy,
run safely on a duplicate, render evidence, write metrics, and record lessons.

## Inputs

- Blender executable: `C:/SiyuanApps/Art/blender.exe`
- Blender version: 5.1.1
- Retopo test blend: `C:/Users/Siyuan Ouyang/OneDrive/Art/3D/Blender/ProJect/GraceSwat/Retopotest/GraceSwat_MetaHuman_RetopoTest.blend`
- Local plugin library: `C:/Users/Siyuan Ouyang/OneDrive/SoftWare/BlenderPlugin`

## Result

- Created Blender add-on package: `addon/grace_agent_retopo`
- Created headless scripts:
  - `scripts/run_scene_probe.py`
  - `scripts/batch_retopo.py`
- Created documentation:
  - `docs/CONTEXT.md`
  - `docs/PLUGIN_SURVEY.md`
  - `docs/EXPERIMENT_LOG.md`
  - `docs/experiments/`

## Decision

Continue. The工程 now has a place to record every trial and a headless path for
repeatable Blender experiments.

