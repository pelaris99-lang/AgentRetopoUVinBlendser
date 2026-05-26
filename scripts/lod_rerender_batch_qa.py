from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import bpy


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from lod_quadremesher_batch_all import write_html  # noqa: E402


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True)
    parser.add_argument("--output-html", default="")
    parser.add_argument("--resolution", type=int, default=520)
    parser.add_argument("--views", nargs="*", default=["three_quarter", "front", "side", "top"])
    return parser.parse_args(argv)


def resolve_project_path(value):
    path = Path(value)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path.resolve()


def qa_material():
    material = bpy.data.materials.get("AGRT_LOD_QA_亮色检查材质")
    if material is None:
        material = bpy.data.materials.new("AGRT_LOD_QA_亮色检查材质")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    emission = nodes.new(type="ShaderNodeEmission")
    emission.inputs["Color"].default_value = (0.92, 0.96, 0.98, 1.0)
    emission.inputs["Strength"].default_value = 1.75
    output = nodes.new(type="ShaderNodeOutputMaterial")
    material.node_tree.links.new(emission.outputs["Emission"], output.inputs["Surface"])
    return material


def assign_material(obj, material):
    if obj.type != "MESH":
        return
    obj.data.materials.clear()
    obj.data.materials.append(material)
    for polygon in obj.data.polygons:
        polygon.material_index = 0


def render_focus(obj, output_dir, basename, resolution, views):
    from grace_agent_retopo.qa_render import render_views

    return render_views([obj], output_dir, basename, views=views, resolution=resolution)


def main():
    args = parse_args()
    state_path = resolve_project_path(args.state)
    state = json.loads(state_path.read_text(encoding="utf-8"))
    output_html = resolve_project_path(args.output_html) if args.output_html else state_path.with_name("lod_batch_qa_bright.html")
    bright_state = json.loads(json.dumps(state))
    root = state_path.parent
    material = qa_material()
    rendered = 0

    for item in bright_state.get("objects", []):
        for lod in item.get("lods", []):
            status = lod.get("status", "")
            if status in {"source_reference", "source_passthrough"} or status.startswith("failed"):
                continue
            object_name = lod.get("object")
            if not object_name:
                continue
            obj = bpy.data.objects.get(object_name)
            if obj is None:
                continue
            assign_material(obj, material)
            level = lod.get("level", "LOD")
            basename = f"{item['name']}_{level}_bright"
            lod["renders"] = render_focus(
                obj,
                root / item["name"] / "renders_bright" / level,
                basename,
                args.resolution,
                args.views,
            )
            rendered += 1

    bright_state["status"] = f"{state.get('status', '')}_bright_qa"
    bright_state["bright_rendered_lods"] = rendered
    bright_state_path = state_path.with_name("lod_batch_state_bright.json")
    bright_state_path.write_text(json.dumps(bright_state, indent=2, ensure_ascii=False), encoding="utf-8")
    write_html(output_html, bright_state)
    print(f"LOD_BATCH_BRIGHT_STATE={bright_state_path}")
    print(f"LOD_BATCH_BRIGHT_HTML={output_html}")
    print(f"LOD_BATCH_BRIGHT_RENDERED={rendered}")


if __name__ == "__main__":
    main()
