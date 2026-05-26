# Grace Agent Retopo

Agent-driven batch retopology playground for the GraceSwat Blender project.

The goal is not to trust one automatic remesher blindly. The goal is to let an
agent inspect each dense mesh, choose a strategy, run a controlled retopo pass,
render visual evidence, score the result, and keep a trail of lessons for the
next pass.

## Current Status

The project is now a `0.1.0-research-prototype` Blender add-on plus a set of
headless research scripts.

Start here:

- `examples/strategy_comparison/strategy_comparison.html`
- `examples/strategy_comparison/GraceRetopo_StrategyComparison.blend`
- `examples/feature_curve_lab/feature_curve_lab.html`
- `examples/feature_curve_lab/GraceRetopo_FeatureCurveLab.blend`
- `reports/research_summary_2026-05-25.html`
- `reports/nightly_progress_dashboard.html`
- `docs/RESEARCH_REPORT_2026-05-25.md`
- `docs/PLUGIN_STATUS.md`
- `INSTALL.md`

Installable add-on zips are generated into:

```text
dist/
```

## Current Inputs

- Retopo test scene:
  `C:/Users/Siyuan Ouyang/OneDrive/Art/3D/Blender/ProJect/GraceSwat/Retopotest/GraceSwat_MetaHuman_RetopoTest.blend`
- Dense OBJ source:
  `C:/Users/Siyuan Ouyang/OneDrive/Art/3D/Blender/ProJect/GraceSwat/Input/GraceSwatZBBody.obj`
- Local tool library:
  `C:/Users/Siyuan Ouyang/OneDrive/SoftWare/BlenderPlugin`

## First Commands

Probe the current retopo test scene:

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\run_scene_probe.py' `
  -- --output 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\probe.json'
```

Generate a dry-run retopo plan:

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\batch_retopo.py' `
  -- --quality draft --dry-run --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\dry_run'
```

Execute a first draft pass only after checking the plan:

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\batch_retopo.py' `
  -- --quality draft --execute --render-qa --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\draft_01'
```

If Quadriflow reports non-manifold input, run an explicit repair attempt:

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\batch_retopo.py' `
  -- --quality draft --object 'Merged_G9o.081' --execute --repair-manifold --render-qa --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\repair_01'
```

If repair still fails, run an explicit lossy voxel fallback:

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\batch_retopo.py' `
  -- --quality draft --object 'Merged_G9o.081' --execute --repair-manifold --voxel-fallback --voxel-divisions 100 --render-qa --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\voxel_01'
```

Calibrate voxel resolution without running Quadriflow:

```powershell
& 'C:\SiyuanApps\Art\blender.exe' --background `
  'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend' `
  --python 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\batch_retopo.py' `
  -- --quality draft --object 'Merged_G9o.081' --voxel-only --voxel-divisions 30 --render-qa --output-dir 'C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\voxel_calibration_30'
```

## Add-on Install Path

The Blender add-on package is in:

```text
addon/grace_agent_retopo
```

Install or symlink that folder into Blender's user add-ons directory when the
interactive panel is needed. The headless scripts import it directly and do not
require installation.

To package a clean install zip:

```powershell
.\scripts\package_addon.ps1
```

## Design Rules

- Use local commercial add-ons as optional capability providers, not as copied
  source material.
- Always keep the original high-density mesh untouched.
- Every automated pass must produce a JSON report and visual QA renders.
- Start with built-in Quadriflow as the baseline. Escalate to QuadRemesher only
  when available and when its settings are recorded.
- Treat hair, cloth strips, hard-surface gear, and organic body parts as
  different retopo classes.
- Never accept a mesh purely because the operator completed. The result needs
  metric checks and visual review.

## Planning Documents

- `docs/PLAN_INDEX.md`
- `docs/UX_REQUIREMENTS.md`
- `docs/BUSINESS_WORKFLOW.md`
- `docs/REASONING_ARCHITECTURE.md`
- `docs/ENGINEERING_IMPLEMENTATION_PLAN.md`
- `docs/AUTO_UV_RESEARCH_PLAN.md`
- `docs/DEVELOPMENT_ROADMAP.md`
- `docs/templates/phase_acceptance_report.html`
