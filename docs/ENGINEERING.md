# Engineering Notes

## Product Boundary

Agent Retopo UV in Blender is an orchestration layer, not a one-click topology guarantee. The useful behavior is to inspect a dense asset, propose a route, create guide evidence, run a controlled pass, and leave enough artifacts for a human or agent to decide the next step.

The add-on should always preserve source meshes and write explicit output artifacts.

## Add-on Architecture

```text
addon/grace_agent_retopo/
  __init__.py              Blender registration and add-on metadata.
  operators.py             View3D panel operators.
  strategy.py              Retopo route planning.
  retopo_runner.py         Execution bridge for Blender/QuadRemesher routes.
  mesh_analysis.py         Mesh inventory and classification helpers.
  feature_curve_lab.py     Persistent feature clouds, guide heads, and curve growth.
  uv_analysis.py           UV inventory and seam-plan data.
  uv_guides.py             Guide generation utilities.
  uv_overlay.py            Seam-guide render overlay.
  qa_render.py             Consistent QA rendering helpers.
```

Research-only scripts live in `scripts/`. They may call add-on modules, but reusable behavior should move into `addon/grace_agent_retopo/` when it becomes product behavior.

## Data And Asset Policy

- Keep `.blend` files out of the repository. Workspace samples live under `../BlendFiles/AgentTopo/`.
- Keep generated runs and large LOD experiments out of git.
- Keep proprietary/commercial add-ons out of the repository. Integrate with them as optional black-box capabilities only.
- Keep curated HTML reports if they explain the current release state.

## Verification

Run syntax checks before packaging:

```powershell
python -m compileall -q addon scripts
```

Package the install zip:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\package_addon.ps1 -Version 0.1.0
```

Optional Blender smoke checks, when Blender is available:

```powershell
& "C:\SiyuanApps\Art\blender.exe" --background --python ".\scripts\run_beveled_cube_guidance_smoke.py"
```

Do not treat operator completion as success. A useful pass writes JSON metrics, report HTML, or a screenshot/render artifact that can be compared.

## Release Checklist

- `bl_info["version"]` matches `RELEASE_NOTES.md`.
- `README.md` and `index.html` describe the same release status.
- The install zip contains `grace_agent_retopo/` at its root.
- The repo contains no `.blend`, `.blend1`, generated run folders, or pycache.
- Known limitations are listed in `docs/PLUGIN_STATUS.md` and `RELEASE_NOTES.md`.
