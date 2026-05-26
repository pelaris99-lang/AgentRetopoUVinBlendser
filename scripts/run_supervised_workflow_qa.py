from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

import addon_utils
import bpy
from mathutils import Vector


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ADDON_DIR = PROJECT_ROOT / "addon"
REPORTS_DIR = PROJECT_ROOT / "reports"
RUN_ROOT = PROJECT_ROOT / "runs" / "supervised_workflow_qa"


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


def select_active(active, *selected):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in selected:
        if obj is not None:
            obj.select_set(True)
    active.select_set(True)
    bpy.context.view_layer.objects.active = active


def find_zero_start_meshes():
    meshes = [obj for obj in bpy.data.objects if obj.type == "MESH" and not obj.name.startswith("AGRT_")]
    source_candidates = [obj for obj in meshes if obj.name.startswith("高模源网格")]
    low_candidates = [obj for obj in meshes if obj.name.startswith("低频QR参考")]
    if not source_candidates:
        source_candidates = sorted(meshes, key=lambda obj: len(obj.data.polygons), reverse=True)[:1]
    if not source_candidates:
        raise RuntimeError("找不到从零示例的高模源网格")
    source = max(source_candidates, key=lambda obj: len(obj.data.polygons))
    low = min(low_candidates, key=lambda obj: len(obj.data.polygons)) if low_candidates else None
    return source, low


def newest_report(run_dir, name):
    matches = sorted(
        run_dir.rglob(name),
        key=lambda path: path.stat().st_mtime,
    )
    if matches:
        return json.loads(matches[-1].read_text(encoding="utf-8"))
    return {}


def rel(path, base):
    return Path(os.path.relpath(path, base)).as_posix()


def image_cell(title, views, view_name, html_dir):
    path = views.get(view_name)
    if not path:
        return f"<td><strong>{title}</strong><p>未生成</p></td>"
    return (
        f"<td><strong>{title}</strong>"
        f"<img src=\"{rel(Path(path), html_dir)}\" alt=\"{title} {view_name}\" />"
        f"</td>"
    )


def write_qa_html(html_path, summary, renders):
    html_dir = html_path.parent
    rows = []
    view_labels = {
        "three_quarter": "三分之四",
        "front": "正面",
        "side": "侧面",
        "top": "顶面",
    }
    for view_name, label in view_labels.items():
        rows.append(
            "<tr>"
            f"<th>{label}</th>"
            f"{image_cell('源高模', renders['source'], view_name, html_dir)}"
            f"{image_cell('QR 结果', renders['result'], view_name, html_dir)}"
            f"{image_cell('引导线覆盖', renders['guides'], view_name, html_dir)}"
            f"{image_cell('源 + QR + 引导', renders['combined'], view_name, html_dir)}"
            "</tr>"
        )

    curve_guidance = summary.get("qr_report", {}).get("curve_guidance", {})
    curves = curve_guidance.get("curves", [])
    curve_rows = []
    for item in curves:
        curve_rows.append(
            "<tr>"
            f"<td>{item.get('name')}</td>"
            f"<td>{item.get('role_label', item.get('role'))}</td>"
            f"<td>{item.get('projection_method')}</td>"
            f"<td>{item.get('surface_path_edges')}</td>"
            f"<td>{item.get('fallback_edges')}</td>"
            f"<td>{item.get('marked_edges')}</td>"
            f"</tr>"
        )
    curve_table = "\n".join(curve_rows) if curve_rows else "<tr><td colspan=\"6\">没有可用 AGRT 引导线</td></tr>"

    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Grace Retopo 监督式 QR QA</title>
  <style>
    :root {{
      color-scheme: dark;
      --bg: #101418;
      --panel: #182027;
      --panel2: #202a33;
      --text: #edf3f7;
      --muted: #aab7c2;
      --line: #35424d;
      --accent: #ffd24a;
      --ok: #60e68b;
      --warn: #ffae42;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: "Segoe UI", "Microsoft YaHei", Arial, sans-serif;
      line-height: 1.55;
    }}
    main {{ max-width: 1440px; margin: 0 auto; padding: 28px; }}
    h1 {{ margin: 0 0 6px; font-size: 30px; }}
    h2 {{ margin: 0 0 12px; font-size: 21px; }}
    p {{ margin: 0 0 10px; color: var(--muted); }}
    code {{ padding: 2px 6px; border: 1px solid var(--line); border-radius: 5px; background: #26313a; color: var(--text); }}
    .panel {{ margin-top: 16px; padding: 18px; border: 1px solid var(--line); border-radius: 8px; background: var(--panel); }}
    .metrics {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }}
    .metric {{ padding: 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--panel2); }}
    .metric b {{ display: block; font-size: 22px; color: var(--accent); }}
    table {{ width: 100%; border-collapse: collapse; table-layout: fixed; }}
    th, td {{ border: 1px solid var(--line); padding: 10px; vertical-align: top; color: var(--muted); }}
    th {{ background: var(--panel2); color: var(--text); width: 88px; }}
    td strong {{ display: block; color: var(--text); margin-bottom: 8px; }}
    img {{ width: 100%; display: block; border-radius: 6px; border: 1px solid var(--line); background: #0c0f12; }}
    .curve-table th {{ width: auto; }}
    .ok {{ color: var(--ok); font-weight: 700; }}
    .warn {{ color: var(--warn); font-weight: 700; }}
    @media (max-width: 900px) {{
      .metrics {{ grid-template-columns: 1fr 1fr; }}
      table {{ table-layout: auto; }}
    }}
  </style>
</head>
<body>
  <main>
    <h1>Grace Retopo 监督式 QR QA</h1>
    <p>这份报告从 <code>GraceRetopo_从零开始练习.blend</code> 后台跑完整流程生成：采样点云、生成候选线、找到引导头、Pin 橙色头、增长一段、结束当前线、标记用途、执行 QR。</p>
    <section class="panel">
      <h2>流程状态</h2>
      <div class="metrics">
        <div class="metric"><span>源网格</span><b>{summary.get('source_object')}</b></div>
        <div class="metric"><span>候选线数</span><b>{summary.get('candidate_curve_count')}</b></div>
        <div class="metric"><span>QR 结果</span><b>{summary.get('qr_result_object') or '未生成'}</b></div>
        <div class="metric"><span>表面路径标记边</span><b>{curve_guidance.get('marked_edges', 0)}</b></div>
      </div>
      <p class="ok">引导线投射方法：<code>{curve_guidance.get('projection_method', '未执行')}</code></p>
      <p>运行目录：<code>{summary.get('run_dir')}</code></p>
    </section>
    <section class="panel">
      <h2>前后并排视图</h2>
      <table>
        <tbody>
          {''.join(rows)}
        </tbody>
      </table>
    </section>
    <section class="panel">
      <h2>引导线投射证据</h2>
      <table class="curve-table">
        <thead><tr><th>曲线</th><th>用途</th><th>方法</th><th>表面路径边</th><th>Fallback 边</th><th>最终标记边</th></tr></thead>
        <tbody>{curve_table}</tbody>
      </table>
    </section>
  </main>
</body>
</html>
"""
    html_path.write_text(html, encoding="utf-8")


def main():
    addon = load_workspace_addon()
    from grace_agent_retopo.feature_curve_lab import curve_world_points, find_first_curve_and_head
    from grace_agent_retopo.qa_render import render_views

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = RUN_ROOT / stamp
    run_dir.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    source, low = find_zero_start_meshes()
    settings = bpy.context.scene.grace_agent_retopo
    settings.output_dir = str(run_dir)
    settings.selected_only = True
    settings.render_qa = True
    settings.qa_resolution = 1280
    settings.feature_high_angle = 35.0
    settings.feature_low_angle = 42.0
    settings.feature_radius_percent = 1.8
    settings.feature_low_proxy_ratio = 0.04
    settings.feature_max_curves = 10
    settings.feature_growth_radius_percent = 3.0
    settings.feature_growth_steps = 5
    settings.qr_target_count = 8000
    settings.qr_adaptive_size = 70.0
    settings.qr_apply_feature_curves = True
    settings.qr_curve_radius_percent = 0.8
    settings.qr_timeout_seconds = 300

    stale_agrt = [obj.name for obj in bpy.data.objects if obj.name.startswith("AGRT_")]
    if stale_agrt:
        raise RuntimeError(f"从零工程不应预置 AGRT 对象：{stale_agrt[:8]}")

    select_active(source, source, low)
    bpy.ops.grace_agent_retopo.sample_feature_clouds()
    cloud_report = newest_report(run_dir, "feature_curve_lab_report.json")

    select_active(source, source, low)
    bpy.ops.grace_agent_retopo.feature_curve_lab()
    candidate_report = newest_report(run_dir, "feature_curve_lab_report.json")

    curve, head = find_first_curve_and_head()
    if curve is None or head is None:
        raise RuntimeError("生成候选线后没有找到 AGRT 曲线和橙色引导头")

    select_active(head, curve, head)
    bpy.ops.grace_agent_retopo.select_guide_head()
    curve, head = find_first_curve_and_head()
    points = curve_world_points(curve)
    if len(points) >= 2:
        tangent = points[-1] - points[-2]
        if tangent.length == 0:
            tangent = Vector((0, 0, 1))
        tangent.normalize()
        head.location = points[-1] + tangent * max(float(value) for value in source.dimensions) * 0.012

    select_active(head, curve, head)
    bpy.ops.grace_agent_retopo.pin_guide_head()
    pin_report = newest_report(run_dir, "guide_head_pin_report.json")

    select_active(head, curve, head)
    bpy.ops.grace_agent_retopo.grow_guide_segment()
    growth_report = newest_report(run_dir, "guide_segment_growth_report.json")

    select_active(head, curve, head)
    bpy.ops.grace_agent_retopo.complete_guide_curve(action="finish")
    completion_report = newest_report(run_dir, "guide_curve_completion_report.json")

    select_active(curve, curve, head)
    bpy.ops.grace_agent_retopo.set_curve_role(role="both")

    select_active(source, source)
    bpy.ops.grace_agent_retopo.run_guided_quadremesher()
    qr_report = newest_report(run_dir, "guided_quadremesher_report.json")
    result_obj = bpy.data.objects.get(qr_report.get("result_object", ""))
    if result_obj is None:
        raise RuntimeError("QR 没有生成结果对象")

    guide_objects = [
        obj
        for obj in bpy.data.objects
        if obj.name.startswith("AGRT_CURVE_") or obj.name.startswith("AGRT_GUIDE_HEAD_")
    ]
    qa_dir = run_dir / "qa_renders"
    renders = {
        "source": render_views([source], qa_dir / "source", "source_high", resolution=1280),
        "result": render_views([result_obj], qa_dir / "result", "qr_result", resolution=1280),
        "guides": render_views([source, *guide_objects], qa_dir / "guides", "guide_overlay", resolution=1280),
        "combined": render_views([source, result_obj, *guide_objects], qa_dir / "combined", "combined", resolution=1280),
    }

    summary = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "blend": bpy.data.filepath,
        "run_dir": str(run_dir),
        "source_object": source.name,
        "low_object": low.name if low else None,
        "candidate_curve_count": candidate_report.get("counts", {}).get("candidate_curves"),
        "qr_result_object": result_obj.name,
        "cloud_report": cloud_report,
        "candidate_report": candidate_report,
        "pin_report": pin_report,
        "growth_report": growth_report,
        "completion_report": completion_report,
        "qr_report": qr_report,
        "renders": renders,
    }
    summary_path = run_dir / "supervised_workflow_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    html_path = REPORTS_DIR / "phase_09_supervised_qr_qa.html"
    write_qa_html(html_path, summary, renders)
    bpy.ops.wm.save_as_mainfile(filepath=str(run_dir / "supervised_workflow_result.blend"))
    print(f"SUPERVISED_WORKFLOW_QA={html_path}")
    print(f"SUPERVISED_WORKFLOW_SUMMARY={summary_path}")


if __name__ == "__main__":
    main()
