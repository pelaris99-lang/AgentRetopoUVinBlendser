# Release Notes

## v0.1.0-research-prototype

Initial public research release for the `grace_agent_retopo` Blender add-on.

### Included

- Blender sidebar add-on with mesh probing, route planning, QR guide preparation, feature-curve lab, guide segment growth, batch retopo entry point, UV plan, and UV guide rendering.
- Headless scripts for scene probes, QuadRemesher experiments, visual comparison, UV inventory, UV baseline unwrap, component probes, and report generation.
- Curated HTML reports and experiment records from the first research pass.
- Feature-curve lab assets and documentation. The actual `.blend` practice scene is kept outside the repo in `../BlendFiles/AgentTopo/`.

### Known Limits

- This is not a production auto-retopo solution yet.
- QuadRemesher execution requires a separately installed and licensed external add-on.
- Feature curve growth still needs undo, pinned target points, tangent/adjacency scoring, and close-curve controls.
- UV unwrap is still research-stage; use seam plans and overlays as review aids.

### Package

Generate the install package with:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\package_addon.ps1 -Version 0.1.0
```
