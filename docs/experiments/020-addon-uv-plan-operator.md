# 020 - Add-on UV Plan Operator

Date: 2026-05-25

## Goal

Move the UV inventory and semantic seam-plan workflow from scripts into the
Blender add-on UI so it can be used as part of the plugin experience.

## Code Changes

- Updated `addon/grace_agent_retopo/operators.py`.
- Added `GRACE_AGENT_RETOPO_OT_uv_plan`.
- Added a `Plan UV` button to the `Grace Agent Retopo` sidebar panel.

## Verification

Add-on registration smoke:

```powershell
& "C:\SiyuanApps\Art\blender.exe" --background --factory-startup --python-expr "import sys; sys.path.insert(0, r'...\addon'); import grace_agent_retopo; grace_agent_retopo.register(); print('addon_register_ok'); grace_agent_retopo.unregister()"
```

Operator smoke on the GraceSwat test scene:

```powershell
& "C:\SiyuanApps\Art\blender.exe" "...\GraceSwat_MetaHuman_RetopoTest.blend" --background --python-expr "import sys, bpy; sys.path.insert(0, r'...\addon'); import grace_agent_retopo; grace_agent_retopo.register(); s=bpy.context.scene.grace_agent_retopo; s.output_dir=r'...\runs\addon_uv_plan_smoke'; s.selected_only=False; bpy.ops.grace_agent_retopo.uv_plan(); print('uv_plan_operator_ok')"
```

Output:

- `runs/addon_uv_plan_smoke/20260525_032838/uv_inventory.json`
- `runs/addon_uv_plan_smoke/20260525_032838/uv_seam_plan.json`

## Lesson

The implementation path should keep promoting research scripts into add-on
operators as soon as they stabilize. This keeps the final product from becoming
a pile of isolated command-line experiments.
