# 021 - Add-on UV Overlay Operator

Date: 2026-05-25

## Goal

Promote the UV seam-guide overlay renderer into reusable add-on code and expose
it as a Blender sidebar action.

## Code Changes

- Added `addon/grace_agent_retopo/uv_overlay.py`.
- Rewrote `scripts/uv_seam_overlay.py` to call the shared add-on module.
- Added `GRACE_AGENT_RETOPO_OT_uv_overlay`.
- Added `UV Sharp Angle`, `QA Resolution`, and `Render UV Guides` to the
  sidebar panel.

## Verification

Registration smoke passed.

Operator smoke:

```powershell
& "C:\SiyuanApps\Art\blender.exe" "...\GraceSwat_MetaHuman_RetopoTest.blend" --background --python-expr "import sys, bpy; sys.path.insert(0, r'...\addon'); import grace_agent_retopo; grace_agent_retopo.register(); obj=bpy.data.objects['Merged_G9o.081']; bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active=obj; s=bpy.context.scene.grace_agent_retopo; s.output_dir=r'...\runs\addon_uv_overlay_smoke'; s.uv_overlay_angle=45; s.qa_resolution=768; bpy.ops.grace_agent_retopo.uv_overlay(); print('uv_overlay_operator_ok')"
```

Output:

- `runs/addon_uv_overlay_smoke/20260525_033249/uv_seam_overlay_report.json`
- `runs/addon_uv_overlay_smoke/20260525_033249/renders/*.png`
- `runs/addon_uv_overlay_smoke/20260525_033249/uv_seam_overlay.blend`

Result counts:

- Boundary edges: 169.
- 45-degree sharp-angle edges: 598.

## Agent Visual Check

The add-on operator render shows the same readable red/blue seam guide layer as
the script version. The overlay is still a guide checkpoint, not an automatic
unwrap decision.

## Lesson

The UV plan and UV overlay stages are now plugin-facing building blocks. The
next UV work can focus on turning approved guide candidates into real seams,
unwraps, and checker-map QA.
