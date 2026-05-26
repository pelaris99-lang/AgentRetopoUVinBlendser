from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import addon_utils
import bpy
from mathutils import Vector


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ADDON_DIR = PROJECT_ROOT / "addon"
RUN_ROOT = PROJECT_ROOT / "runs" / "beveled_cube_guidance_smoke"


def load_workspace_addon():
    try:
        addon_utils.disable("grace_agent_retopo", default_set=False)
    except Exception:
        pass
    for name in list(sys.modules):
        if name == "grace_agent_retopo" or name.startswith("grace_agent_retopo."):
            del sys.modules[name]
    sys.path.insert(0, str(ADDON_DIR))
    import grace_agent_retopo

    if hasattr(bpy.types.Scene, "grace_agent_retopo"):
        try:
            grace_agent_retopo.unregister()
        except Exception:
            pass
    grace_agent_retopo.register()
    return grace_agent_retopo


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for item in list(datablocks):
            if item.users == 0:
                datablocks.remove(item)


def make_material(name, color):
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = 0.55
    return material


def set_active(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def create_beveled_subdiv_cube():
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 0))
    obj = bpy.context.object
    obj.name = "测试_倒角细分立方体_源高模"
    obj.data.name = f"{obj.name}_mesh"
    obj.data.materials.append(make_material("测试源高模_暖白", (0.86, 0.84, 0.78, 1.0)))

    bevel = obj.modifiers.new("先倒角", "BEVEL")
    bevel.width = 0.24
    bevel.segments = 4
    bevel.affect = "EDGES"
    bevel.harden_normals = True
    bevel.profile = 0.5
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=bevel.name)

    # Simple subdivision increases density without erasing the bevel-transition edges.
    subdiv = obj.modifiers.new("再细分_SIMPLE", "SUBSURF")
    subdiv.subdivision_type = "SIMPLE"
    subdiv.levels = 2
    subdiv.render_levels = 2
    bpy.ops.object.modifier_apply(modifier=subdiv.name)

    # Triangulate a duplicate-like high-poly source so QR really has to remesh it.
    triangulate = obj.modifiers.new("高模三角化输入", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier=triangulate.name)
    obj["agrt_cube_guidance_smoke"] = "source_high_beveled_subdiv"
    return obj


def create_low_beveled_reference(name, location):
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.data.name = f"{name}_mesh"
    obj.data.materials.append(make_material("测试低频参考_蓝灰", (0.32, 0.44, 0.58, 0.45)))
    bevel = obj.modifiers.new("低频倒角参考", "BEVEL")
    bevel.width = 0.24
    bevel.segments = 1
    bevel.affect = "EDGES"
    bevel.profile = 0.5
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    obj.display_type = "WIRE"
    obj.show_in_front = True
    obj.hide_render = True
    obj["agrt_cube_guidance_smoke"] = "low_reference_beveled_cube"
    return obj


def duplicate_source(obj, name, location):
    copy = obj.copy()
    copy.data = obj.data.copy()
    copy.name = name
    copy.data.name = f"{name}_mesh"
    copy.location = location
    bpy.context.scene.collection.objects.link(copy)
    return copy


def render_html(html_path, report, renders):
    html_dir = html_path.parent

    def rel(path):
        return Path(path).resolve().relative_to(html_dir.resolve()).as_posix() if Path(path).is_relative_to(html_dir) else Path(path).as_posix()

    def img(label, path):
        if not path:
            return f"<td><strong>{label}</strong><p>未生成</p></td>"
        try:
            src = Path(path).resolve().relative_to(html_dir.resolve()).as_posix()
        except ValueError:
            src = Path(path).as_posix()
        return f"<td><strong>{label}</strong><img src=\"{src}\" alt=\"{label}\" /></td>"

    rows = []
    for view in ("three_quarter", "front", "side", "top"):
        rows.append(
            "<tr>"
            f"<th>{view}</th>"
            f"{img('源高模 + 自动候选线', renders['guides'].get(view))}"
            f"{img('无引导 QR', renders['baseline'].get(view))}"
            f"{img('AGRT 引导 QR', renders['guided'].get(view))}"
            "</tr>"
        )
    curve_guidance = report["guided_qr"]["curve_guidance"]
    rows_text = "\n".join(rows)
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>倒角细分立方体 AGRT 引导 QR 烟测</title>
  <style>
    body {{ margin: 0; background: #101418; color: #edf3f7; font-family: "Segoe UI", "Microsoft YaHei", Arial, sans-serif; }}
    main {{ max-width: 1280px; margin: 0 auto; padding: 28px; }}
    h1 {{ margin: 0 0 8px; font-size: 30px; }}
    p {{ color: #aab7c2; line-height: 1.6; }}
    code {{ background: #26313a; border: 1px solid #35424d; border-radius: 5px; padding: 2px 6px; }}
    .panel {{ margin-top: 16px; background: #182027; border: 1px solid #35424d; border-radius: 8px; padding: 18px; }}
    .metrics {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }}
    .metric {{ background: #202a33; border: 1px solid #35424d; border-radius: 8px; padding: 12px; }}
    .metric b {{ display: block; color: #ffd24a; font-size: 22px; }}
    table {{ width: 100%; border-collapse: collapse; table-layout: fixed; margin-top: 12px; }}
    th, td {{ border: 1px solid #35424d; padding: 10px; vertical-align: top; color: #aab7c2; }}
    th {{ color: #edf3f7; background: #202a33; width: 110px; }}
    strong {{ display: block; color: #edf3f7; margin-bottom: 8px; }}
    img {{ width: 100%; display: block; border-radius: 6px; border: 1px solid #35424d; }}
  </style>
</head>
<body>
<main>
  <h1>倒角细分立方体 AGRT 引导 QR 烟测</h1>
  <p>这不是服装复杂例子，而是一个新建立方体经过倒角、Simple 细分和三角化后的高模。流程直接用插件生成 <code>AGRT_CURVE_*</code>，再分别运行无引导 QR 和 AGRT 引导 QR。</p>
  <section class="panel">
    <div class="metrics">
      <div class="metric"><span>候选线</span><b>{report['candidate_curve_count']}</b></div>
      <div class="metric"><span>AGRT 投射方法</span><b>{curve_guidance.get('projection_method')}</b></div>
      <div class="metric"><span>表面路径边</span><b>{curve_guidance.get('marked_edges')}</b></div>
      <div class="metric"><span>Fallback 边</span><b>{sum(item.get('fallback_edges', 0) for item in curve_guidance.get('curves', []))}</b></div>
    </div>
    <p>无引导结果：{report['baseline_qr'].get('result_object')}；AGRT 引导结果：{report['guided_qr'].get('result_object')}</p>
  </section>
  <section class="panel">
    <table><tbody>{rows_text}</tbody></table>
  </section>
</main>
</body>
</html>
"""
    html_path.write_text(html, encoding="utf-8")


def main():
    load_workspace_addon()
    from grace_agent_retopo.feature_curve_lab import build_feature_curve_lab
    from grace_agent_retopo.mesh_analysis import mesh_stats
    from grace_agent_retopo.qa_render import render_views
    from grace_agent_retopo.quadremesher_adapter import run_guided_quadremesher

    clear_scene()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = RUN_ROOT / stamp
    out_dir.mkdir(parents=True, exist_ok=True)

    source = create_beveled_subdiv_cube()
    source.location = (0, 0, 0)
    baseline_source = duplicate_source(source, "测试_无引导QR输入", (-3.1, 0, 0))
    guided_source = duplicate_source(source, "测试_AGRT引导QR输入", (3.1, 0, 0))
    low_reference = create_low_beveled_reference("测试_AGRT低频倒角参考", guided_source.location)

    report, overlays = build_feature_curve_lab(
        guided_source,
        out_dir / "feature_curves",
        low_obj=low_reference,
        high_angle_deg=22.0,
        low_angle_deg=20.0,
        persistence_radius_ratio=0.1,
        low_proxy_ratio=0.35,
        max_curves=24,
        max_visual_points=1200,
        create_curves=True,
    )
    for curve in bpy.data.objects:
        if curve.name.startswith("AGRT_CURVE_"):
            curve["agrt_curve_role"] = "both"
            curve["agrt_curve_role_user_set"] = True

    baseline_report, baseline_working, baseline_result = run_guided_quadremesher(
        baseline_source,
        out_dir / "baseline_qr",
        target_count=1200,
        adaptive_size=50.0,
        guide_angle_deg=35.0,
        apply_curves=False,
        use_materials=True,
        use_normals=True,
        autodetect_hard_edges=True,
        timeout=240,
    )
    guided_report, guided_working, guided_result = run_guided_quadremesher(
        guided_source,
        out_dir / "guided_qr",
        target_count=1200,
        adaptive_size=50.0,
        guide_angle_deg=35.0,
        apply_curves=True,
        curve_radius_ratio=0.01,
        use_materials=True,
        use_normals=True,
        autodetect_hard_edges=True,
        timeout=240,
    )

    render_subjects = [guided_source, *[obj for obj in bpy.data.objects if obj.name.startswith("AGRT_CURVE_")]]
    renders = {
        "guides": render_views(render_subjects, out_dir / "renders" / "guides", "beveled_cube_guides", resolution=1200),
        "baseline": render_views([baseline_result], out_dir / "renders" / "baseline", "baseline_qr", resolution=1200)
        if baseline_result
        else {},
        "guided": render_views([guided_result], out_dir / "renders" / "guided", "guided_qr", resolution=1200)
        if guided_result
        else {},
    }

    final_report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "source_stats": mesh_stats(source, detailed=False),
        "candidate_curve_count": report.get("counts", {}).get("candidate_curves"),
        "feature_report": report,
        "baseline_qr": baseline_report,
        "guided_qr": guided_report,
        "renders": renders,
    }
    report_path = out_dir / "beveled_cube_guidance_smoke.json"
    report_path.write_text(json.dumps(final_report, indent=2, ensure_ascii=False), encoding="utf-8")
    html_path = out_dir / "beveled_cube_guidance_smoke.html"
    render_html(html_path, final_report, renders)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "beveled_cube_guidance_smoke.blend"))
    print(f"BEVELED_CUBE_GUIDANCE_REPORT={report_path}")
    print(f"BEVELED_CUBE_GUIDANCE_HTML={html_path}")


if __name__ == "__main__":
    main()
