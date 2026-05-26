# 015 - Phase Report Generator and UV-0 Inventory

Date: 2026-05-25

## Goal

Start the overnight implementation run by turning the roadmap into executable
infrastructure:

- generate HTML phase acceptance reports;
- run UV-0 inventory without modifying assets;
- produce the first UV planning report.

## Code Changes

- Added `scripts/generate_phase_report.py`.
- Added `addon/grace_agent_retopo/uv_analysis.py`.
- Added `addon/grace_agent_retopo/uv_guides.py`.
- Added `scripts/uv_probe.py`.
- Added `scripts/uv_seam_plan.py`.
- Generated `reports/phase_00_project_harness.html`.
- Generated `reports/phase_05_uv_inventory_and_plan.html`.

## Commands

Phase 0 report generation:

```powershell
& "C:\SiyuanApps\Art\blender.exe" --background --factory-startup --python "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\generate_phase_report.py" -- --output "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\reports\phase_00_project_harness.html" --phase-title "Phase 0 - Project Harness and Evidence Loop" --probe-json "...task_route_probe.json" --dry-run-json "...dry_run_plan.json" --retopo-json "...quadremesher_report.json"
```

UV-0 inventory:

```powershell
& "C:\SiyuanApps\Art\blender.exe" "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend" --background --python "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\uv_probe.py" -- --output "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\uv_00_inventory\uv_inventory.json" --detailed
```

UV-0 report generation:

```powershell
& "C:\SiyuanApps\Art\blender.exe" --background --factory-startup --python "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\generate_phase_report.py" -- --output "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\reports\phase_05_uv_inventory_and_plan.html" --phase-title "Phase 5 - UV Inventory and Plan" --uv-json "...uv_inventory.json"
```

UV seam plan:

```powershell
& "C:\SiyuanApps\Art\blender.exe" --background --factory-startup --python "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\scripts\uv_seam_plan.py" -- --uv-inventory "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\uv_00_inventory\uv_inventory.json" --output "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\CodexWorkSpace\Projects\GraceSwat\agent_retopo\runs\uv_00_inventory\uv_seam_plan.json"
```

## Results

HTML reports:

- `reports/phase_00_project_harness.html`
- `reports/phase_05_uv_inventory_and_plan.html`

UV inventory:

| Object | UV maps | Image textures | UV route |
| --- | ---: | ---: | --- |
| `Merged_G9o.081` | 0 | 0 | tube cylindrical strip, cloth panel islands, thin shell sidewall |
| `Merged_G9o.086` | 0 | 0 | body template UV or hidden-back body seams |

Seam plan:

- `.081`: hidden-side longitudinal tube seam, cloth panel boundary seams, tube
  end-loop islands, thin-shell sidewall seams, and fold-density-not-seam guide.
- `.086`: body template or hidden-back body seams.

## Agent Visual Check

For `.081`, the existing QuadRemesher 20k/adaptive70 views preserve the garment
silhouette, sleeve large forms, and major folds well enough for Phase 0 evidence
loop validation. It is not final topology acceptance because collar/opening
edges and UV seam plans still need guide-level QA.

For UV-0, the rendered `.081` form makes the UV conclusion clear: seams should
not come from a blind angle unwrap. They should follow sleeve hidden sides,
panel boundaries, cuffs, collar, and hem-like semantic borders.

## Lesson

The reporting loop is now executable. UV planning can start before unwrapping
because route classification already predicts island structure. The next useful
implementation is UV seam guide overlay, then unwrap only on an accepted retopo
candidate.
