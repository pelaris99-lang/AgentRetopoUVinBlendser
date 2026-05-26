# Agent Retopo UV in Blender

Agent Retopo UV in Blender is a Blender research add-on for supervised character retopology, QuadRemesher guide preparation, feature-curve growth, and UV seam planning.

The repository name is `AgentRetopoUVinBlendser`; the add-on package is `grace_agent_retopo`.

## What It Does

- Probes dense Blender meshes and writes inspectable JSON inventories.
- Plans retopology routes instead of blindly running one remesher.
- Creates editable QuadRemesher guide copies with candidate sharp, boundary, and turn-face markings.
- Builds a feature-curve lab with high/low feature clouds, persistent matches, guide heads, and supervised curve growth.
- Plans UV seams and renders seam-guide overlays for review.
- Keeps experiments reproducible through scripts, reports, and per-phase documentation.

## Current Release

Version: `0.1.0-research-prototype`

This is an installable research prototype, not a finished production retopology system. It is designed for supervised iteration where an artist or agent reviews evidence between automated steps.

## Install

Package a clean Blender add-on zip:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\package_addon.ps1 -Version 0.1.0
```

Install the generated zip from `dist/` in Blender:

```text
Edit > Preferences > Add-ons > Install
```

Enable `Grace Agent Retopo`, then open:

```text
View3D > Sidebar > Grace Retopo
```

## Repository Map

| Path | Purpose |
| --- | --- |
| `addon/grace_agent_retopo/` | Blender add-on source. |
| `scripts/` | Headless probes, QA, retopo experiments, UV tooling, and package scripts. |
| `docs/` | Architecture, research notes, experiment log, route hypotheses, and engineering docs. |
| `reports/` | Curated HTML evidence from the research prototype. |
| `examples/feature_curve_lab/` | Lightweight HTML/assets for the feature-curve lab. The `.blend` scene is stored outside the repo in `../BlendFiles/AgentTopo/`. |
| `configs/` | Local configuration examples. |

## External Requirements

- Blender 5.1 or later is the local target used during development.
- QuadRemesher is optional. The add-on should still load without it, but QR execution requires a separately installed and licensed QuadRemesher add-on.
- Production `.blend` files are intentionally not stored in this repository. Keep them in the workspace-level `BlendFiles/` folder or another asset store.

## Development Entry Points

- Add-on entry: `addon/grace_agent_retopo/__init__.py`
- Main operators: `addon/grace_agent_retopo/operators.py`
- Strategy planner: `addon/grace_agent_retopo/strategy.py`
- Feature curves: `addon/grace_agent_retopo/feature_curve_lab.py`
- UV planning: `addon/grace_agent_retopo/uv_analysis.py`, `uv_guides.py`, `uv_overlay.py`

Read `docs/ENGINEERING.md` before changing behavior, and `docs/PLUGIN_STATUS.md` before cutting a release.

## Release Rule

The Blender install zip should contain only:

```text
grace_agent_retopo/
```

Do not package `.blend`, generated runs, reports, docs, or external commercial add-ons into the install zip.

## License

No open-source license has been declared yet. Do not assume reuse rights until a license file is added.
