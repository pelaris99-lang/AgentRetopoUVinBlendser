bl_info = {
    "name": "Grace Agent Retopo",
    "author": "Codex",
    "version": (0, 1, 0),
    "blender": (5, 1, 0),
    "location": "View3D > Sidebar > Grace Retopo",
    "description": "Agent-assisted batch retopology orchestration and QA.",
    "category": "Object",
}

from . import operators


def register():
    operators.register()


def unregister():
    operators.unregister()


if __name__ == "__main__":
    register()

