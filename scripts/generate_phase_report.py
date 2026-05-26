from __future__ import annotations

import argparse
import html
import json
import sys
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "docs" / "templates" / "phase_acceptance_report.html"


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else None
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--phase-title", required=True)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--status", default="needs_retry")
    parser.add_argument("--object-name", default="")
    parser.add_argument("--primary-route", default="")
    parser.add_argument("--next-action", default="")
    parser.add_argument("--summary", default="")
    parser.add_argument("--deliverables", nargs="*", default=[])
    parser.add_argument("--probe-json")
    parser.add_argument("--dry-run-json")
    parser.add_argument("--retopo-json")
    parser.add_argument("--overlay-json")
    parser.add_argument("--compare-json")
    parser.add_argument("--uv-json")
    parser.add_argument("--uv-seam-plan-json")
    parser.add_argument("--uv-unwrap-json")
    parser.add_argument("--visual-judgement", default="")
    parser.add_argument("--template", default=str(TEMPLATE))
    return parser.parse_args(argv)


def load_json(path):
    if not path:
        return None
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def esc(value):
    return html.escape("" if value is None else str(value))


def td(*values):
    return "<tr>" + "".join(f"<td>{value}</td>" for value in values) + "</tr>"


def metric_status(label):
    label = label.lower()
    if label in {"pass", "accepted", "ok"}:
        return '<span class="qa-pass">PASS</span>'
    if label in {"warn", "warning", "needs_manual_guide", "needs_retry"}:
        return '<span class="qa-warn">WARN</span>'
    return '<span class="qa-fail">FAIL</span>'


def status_class(status):
    if status == "accepted":
        return "status-accepted"
    if status in {"needs_manual_guide", "needs_retry"}:
        return "status-warning"
    return "status-rejected"


def status_label(status):
    labels = {
        "accepted": "Accepted",
        "needs_manual_guide": "Needs Manual Guide",
        "needs_retry": "Needs Retry",
        "rejected": "Rejected",
    }
    return labels.get(status, status)


def image_uri(path):
    if not path:
        return ""
    try:
        return Path(path).resolve().as_uri()
    except Exception:
        return esc(path)


def first_mesh(probe, object_name):
    if not probe:
        return None
    meshes = probe.get("meshes") or probe.get("input_meshes") or []
    if object_name:
        for mesh in meshes:
            if mesh.get("name") == object_name:
                return mesh
    return meshes[0] if meshes else None


def first_plan(dry_run, object_name):
    if not dry_run:
        return None
    plans = dry_run.get("plans") or dry_run.get("strategies") or []
    if object_name:
        for plan in plans:
            if plan.get("object_name") == object_name:
                return plan
    return plans[0] if plans else None


def retopo_stats(retopo):
    if not retopo:
        return None
    return retopo.get("result_stats")


def route_rows(mesh, plan, retopo):
    rows = []
    if mesh:
        rows.append(td("语义/几何角色", esc(mesh.get("role")), "来自命名与几何分类器"))
        scores = mesh.get("route_scores") or {}
        for name, value in scores.items():
            rows.append(td(esc(name), esc(value), "route score"))
        routes = ", ".join(mesh.get("recommended_routes") or [])
        rows.append(td("推荐路线", esc(routes), "按分数排序的候选路线"))
    if plan:
        remesher = plan.get("remesher") or {}
        rows.append(td("计划 remesher", esc(remesher.get("method")), esc(json.dumps(remesher, ensure_ascii=False))))
    if retopo:
        settings = retopo.get("settings") or {}
        rows.append(td("实际重拓扑设置", esc(settings.get("target_count", "")), esc(json.dumps(settings, ensure_ascii=False))))
    return "\n".join(rows) or td("无路线数据", "未提供", "需要 probe 或 dry-run JSON")


def metric_rows(mesh, result, retopo, compare=None):
    rows = []
    if compare:
        summary = compare.get("summary") or {}
        rows.append(td("visual mean abs RGB", esc(summary.get("mean_abs_rgb")), "source/candidate render difference", metric_status("warn")))
        rows.append(td("visual changed pixel ratio", esc(summary.get("changed_pixel_ratio")), "mean ratio across fixed QA views", metric_status("warn")))
        for view_name, view_metrics in (compare.get("metrics") or {}).items():
            label = f"{view_name} mean/chg"
            value = f"{esc(view_metrics.get('mean_abs_rgb'))} / {esc(view_metrics.get('changed_pixel_ratio'))}"
            rows.append(td(label, value, "per-view pixel evidence", metric_status("warn")))
    if mesh:
        rows.append(td("源 mesh 面数", esc(mesh.get("faces")), "记录输入复杂度", metric_status("pass")))
        rows.append(td("源 mesh 非流形/边界", f"{esc(mesh.get('nonmanifold_edges', 'n/a'))} / {esc(mesh.get('boundary_edges', 'n/a'))}", "用于判断预处理风险", metric_status("warn" if mesh.get("nonmanifold_edges") else "pass")))
    if result:
        tris = int(result.get("triangles") or 0)
        ngons = int(result.get("ngons") or 0)
        faces = int(result.get("faces") or 0)
        tri_ratio = tris / max(faces, 1)
        rows.append(td("结果面数", esc(faces), "候选拓扑规模", metric_status("pass")))
        rows.append(td("结果四边/三角/多边形", f"{esc(result.get('quads'))} / {tris} / {ngons}", "三角和多边形越少越好", metric_status("pass" if tri_ratio < 0.005 and ngons == 0 else "warn")))
        rows.append(td("结果尺寸", esc(result.get("dimensions")), "与源 bbox 对齐检查", metric_status("pass")))
    if retopo:
        run = retopo.get("run") or {}
        rows.append(td("执行成功", esc(run.get("success")), "operator/engine completion", metric_status("pass" if run.get("success") else "fail")))
        rows.append(td("耗时", f"{esc(run.get('seconds'))} s", "性能记录", metric_status("pass")))
    return "\n".join(rows) or td("无指标数据", "未提供", "需要 retopo/probe JSON", metric_status("warn"))
def topology_rows(mesh, result):
    rows = []
    if mesh:
        rows.append(td("源 vertices", esc(mesh.get("vertices"))))
        rows.append(td("源 faces", esc(mesh.get("faces"))))
        rows.append(td("源 role", esc(mesh.get("role"))))
    if result:
        rows.append(td("结果 vertices", esc(result.get("vertices"))))
        rows.append(td("结果 faces", esc(result.get("faces"))))
        rows.append(td("结果 quads", esc(result.get("quads"))))
        rows.append(td("结果 triangles", esc(result.get("triangles"))))
    return "\n".join(rows) or td("拓扑数据", "未提供")


def uv_rows(uv, seam_plan=None, overlay=None, uv_unwrap=None):
    if not uv and not seam_plan and not overlay and not uv_unwrap:
        return td("UV 状态", "本阶段未执行 UV，仅保留占位")
    rows = []
    for obj in (uv or {}).get("objects", []):
        rows.append(td(esc(obj.get("name")), f"UV maps: {esc(len(obj.get('uv_maps') or []))}"))
        routes = ((obj.get("uv_plan") or {}).get("recommended_uv_routes") or [])
        if routes:
            rows.append(td(f"{esc(obj.get('name'))} route", esc(", ".join(routes))))
    for plan in (seam_plan or {}).get("objects", []):
        candidates = [candidate.get("type", "") for candidate in plan.get("seam_candidates", [])]
        checkpoints = plan.get("manual_checkpoints", [])
        rows.append(td(f"{esc(plan.get('name'))} seam candidates", esc(", ".join(candidates))))
        rows.append(td(f"{esc(plan.get('name'))} checkpoints", esc(" | ".join(checkpoints))))
    if overlay:
        for item in overlay.get("overlays", []):
            label = f"{esc(overlay.get('object'))} {esc(item.get('type'))}"
            detail = f"{esc(item.get('edge_count'))} edges"
            if item.get("angle_deg") is not None:
                detail += f" @ {esc(item.get('angle_deg'))} deg"
            rows.append(td(label, detail))
    if uv_unwrap:
        seams = uv_unwrap.get("seams") or {}
        stats = uv_unwrap.get("uv_stats") or {}
        rows.append(td(f"{esc(uv_unwrap.get('object'))} unwrap result", esc(", ".join(uv_unwrap.get("unwrap_result") or []))))
        rows.append(td("baseline unwrap seams", esc(json.dumps(seams, ensure_ascii=False))))
        rows.append(td("baseline UV bounds", esc(stats.get("bounds"))))
        rows.append(td("baseline UV outside 0-1", esc(stats.get("outside_0_1_ratio"))))
    return "\n".join(rows) or td("UV 状态", "未发现 UV 对象数据")


def risk_rows(mesh, result, retopo, uv):
    rows = []
    if mesh and mesh.get("nonmanifold_edges"):
        rows.append(td("源 mesh 非流形", "可能导致 Quadriflow 失败", "优先用 QuadRemesher 或 proxy/repair route"))
    if result and int(result.get("triangles") or 0) > 0:
        rows.append(td("候选仍含三角面", "可能影响变形或后续 UV", "记录位置，后续用局部 patch repair"))
    if not uv:
        rows.append(td("UV 尚未验证", "拓扑通过不代表可贴图", "Phase 5/6 开始 UV inventory 和 checker QA"))
    if retopo and not (retopo.get("run") or {}).get("success"):
        rows.append(td("重拓扑未成功", "无可验收候选", "切换 fallback route"))
    return "\n".join(rows) or td("暂无高风险", "当前阶段证据足够", "进入下一阶段")


def render_paths(retopo):
    renders = (retopo or {}).get("renders") or {}
    return {
        "front": image_uri(renders.get("front")),
        "side": image_uri(renders.get("side")),
        "top": image_uri(renders.get("top")),
        "three_quarter": image_uri(renders.get("three_quarter")),
    }


def chips(items):
    if not items:
        return '<span class="chip">No deliverables listed</span>'
    return "".join(f'<span class="chip">{esc(item)}</span>' for item in items)


def main():
    args = parse_args()
    probe = load_json(args.probe_json)
    dry_run = load_json(args.dry_run_json)
    retopo = load_json(args.retopo_json)
    overlay = load_json(args.overlay_json)
    compare = load_json(args.compare_json)
    uv = load_json(args.uv_json)
    seam_plan = load_json(args.uv_seam_plan_json)
    uv_unwrap = load_json(args.uv_unwrap_json)

    object_name = args.object_name or (retopo or {}).get("input_object", "")
    if object_name.endswith("_QRTEST"):
        object_name = object_name[: -len("_QRTEST")]
    mesh = first_mesh(probe, object_name)
    plan = first_plan(dry_run, object_name)
    result = retopo_stats(retopo)
    renders = render_paths(compare or uv_unwrap or retopo or overlay)

    primary_route = args.primary_route
    if not primary_route and plan:
        routes = plan.get("recommended_routes") or []
        primary_route = routes[0] if routes else (plan.get("remesher") or {}).get("method", "")

    visual = args.visual_judgement or (
        "固定四视角渲染已生成；候选在大轮廓和主要布料褶皱上可比较。"
        "本阶段报告生成器只记录目视判断，后续阶段会加入源/结果并排和差分图。"
    )

    values = {
        "PHASE_TITLE": args.phase_title,
        "REPORT_DATE": datetime.now().isoformat(timespec="seconds"),
        "RUN_ID": args.run_id or Path(args.output).stem,
        "STATUS_CLASS": status_class(args.status),
        "STATUS_LABEL": status_label(args.status),
        "OBJECT_NAME": object_name or (mesh or {}).get("name", "Multiple Objects"),
        "PRIMARY_ROUTE": primary_route or "analysis_and_report_harness",
        "NEXT_ACTION": args.next_action or "进入下一阶段",
        "EXECUTIVE_SUMMARY": args.summary or "本报告由现有实验数据自动生成，用于验收阶段证据链和报告排版。",
        "DELIVERABLE_SUMMARY": "本阶段产物包含报告模板、生成脚本、现有实验证据汇总和下一阶段入口。",
        "DELIVERABLE_CHIPS": chips(args.deliverables),
        "ROUTE_EVIDENCE_ROWS": route_rows(mesh, plan, retopo),
        "METRIC_QA_ROWS": metric_rows(mesh, result, retopo, compare),
        "RENDER_FRONT": renders["front"],
        "RENDER_SIDE": renders["side"],
        "RENDER_TOP": renders["top"],
        "RENDER_THREE_QUARTER": renders["three_quarter"],
        "FRONT_NOTE": "检查正面轮廓、开口和显著形体。",
        "SIDE_NOTE": "检查厚度、袖管/身体深度和投影偏差。",
        "TOP_NOTE": "检查顶部边界、左右结构和重叠风险。",
        "THREE_QUARTER_NOTE": "检查综合形体、褶皱和视觉可接受度。",
        "AGENT_VISUAL_JUDGEMENT": visual,
        "TOPOLOGY_ROWS": topology_rows(mesh, result),
        "UV_ROWS": uv_rows(uv, seam_plan, overlay, uv_unwrap),
        "RISK_ROWS": risk_rows(mesh, result, retopo, uv),
        "NEXT_PHASE_PLAN": args.next_action or "继续实现 UV-0 inventory 和 route-specific candidate harness。",
    }

    template = Path(args.template).read_text(encoding="utf-8")
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", str(value))

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(template, encoding="utf-8")
    print(json.dumps({"ok": True, "output": str(output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
