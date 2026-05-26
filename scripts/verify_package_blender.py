from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ADDON_ROOT = ROOT / "addon"

for name in list(sys.modules):
    if name == "grace_agent_retopo" or name.startswith("grace_agent_retopo."):
        del sys.modules[name]

sys.path.insert(0, str(ADDON_ROOT))

module = importlib.import_module("grace_agent_retopo")
operators = importlib.import_module("grace_agent_retopo.operators")
operator_classes = list(getattr(operators, "classes", []))

summary = {
    "package_root": str(ROOT),
    "addon_root": str(ADDON_ROOT),
    "module_file": getattr(module, "__file__", ""),
    "bl_info_name": module.bl_info.get("name"),
    "bl_info_version": module.bl_info.get("version"),
    "operator_classes": [
        cls.__name__
        for cls in operator_classes
    ],
    "has_lod_density_scan": any(
        getattr(cls, "bl_idname", "") == "grace_agent_retopo.lod_density_scan"
        for cls in operator_classes
    ),
    "has_lod_run_active_quadremesher": any(
        getattr(cls, "bl_idname", "") == "grace_agent_retopo.lod_run_active_quadremesher"
        for cls in operator_classes
    ),
}

print("AGENT_TOPO_PACKAGE_VERIFY", json.dumps(summary, ensure_ascii=False))
