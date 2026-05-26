from __future__ import annotations

import addon_utils
import sys
from pathlib import Path

import bpy


ADDON_PARENTS = [
    Path(r"C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\agent_retopo\addon"),
    Path(r"C:\Users\Siyuan Ouyang\AppData\Roaming\Blender Foundation\Blender\5.1\scripts\addons"),
]

for addon_parent in ADDON_PARENTS:
    if str(addon_parent) not in sys.path:
        sys.path.insert(0, str(addon_parent))

def register():
    if "grace_agent_retopo" in bpy.context.preferences.addons:
        return
    try:
        addon_utils.enable("grace_agent_retopo", default_set=True, persistent=True)
        if "grace_agent_retopo" in bpy.context.preferences.addons:
            print("Grace Agent Retopo startup shim enabled the add-on.")
            return
    except Exception as exc:
        print(f"Grace Agent Retopo startup shim addon_enable failed: {exc}")
    try:
        import grace_agent_retopo

        if not hasattr(bpy.types, "GRACE_AGENT_RETOPO_PT_panel"):
            grace_agent_retopo.register()
            print("Grace Agent Retopo startup shim registered the panel.")
    except Exception as exc:
        print(f"Grace Agent Retopo startup shim failed: {exc}")


def unregister():
    pass


register()
