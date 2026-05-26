from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import bpy


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "addon"))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", required=True)
    parser.add_argument("--resolution", type=int, default=1100)
    return parser.parse_args(argv)


def qa_material():
    material = bpy.data.materials.get("AGRT_LOD_QA_浅色检查材质")
    if material is None:
        material = bpy.data.materials.new("AGRT_LOD_QA_浅色检查材质")
    material.diffuse_color = (0.82, 0.84, 0.82, 1.0)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (0.82, 0.84, 0.82, 1.0)
    emission.inputs["Strength"].default_value = 1.65
    material.node_tree.links.new(emission.outputs["Emission"], output.inputs["Surface"])
    return material


def apply_qa_material(obj):
    material = qa_material()
    obj.data.materials.clear()
    obj.data.materials.append(material)
    obj.hide_viewport = False
    obj.hide_render = False
    obj.show_in_front = False


def main():
    args = parse_args()
    from grace_agent_retopo.qa_render import render_views
    from lod_quadremesher_pilot import write_html

    report_path = Path(args.report)
    if not report_path.is_absolute():
        report_path = PROJECT_ROOT / report_path
    report_path = report_path.resolve()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    root = report_path.parent
    for item in report.get("objects", []):
        if "lods" not in item:
            continue
        object_dir = root / item["name"]
        for lod in item["lods"]:
            object_name = lod.get("object")
            obj = bpy.data.objects.get(object_name) if object_name else None
            if obj is None or obj.type != "MESH":
                continue
            apply_qa_material(obj)
            level = lod["level"]
            render_dir = object_dir / "renders_bright" / level
            lod["renders"] = render_views(
                [obj],
                render_dir,
                f"{item['name']}_{level}_bright",
                resolution=args.resolution,
            )

    bright_report = root / "lod_quadremesher_pilot_report_bright.json"
    bright_report.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    html_path = root / "lod_quadremesher_pilot_report_bright.html"
    write_html(html_path, report)
    print(f"LOD_BRIGHT_REPORT={bright_report}")
    print(f"LOD_BRIGHT_HTML={html_path}")


if __name__ == "__main__":
    main()
