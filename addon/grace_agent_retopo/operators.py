from __future__ import annotations

import json
from html import escape
from datetime import datetime
from pathlib import Path

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from mathutils import Vector

from .feature_curve_lab import (
    build_feature_curve_lab,
    complete_curve,
    emphasize_guide_head,
    find_feature_curve_and_head,
    find_first_curve_and_head,
    find_persistent_cloud,
    grow_curve_segment,
    load_feature_points_from_cloud,
    pin_guide_head_as_next_point,
    undo_last_curve_segment,
)
from .mesh_analysis import analyze_scene, mesh_stats
from .quadremesher_adapter import DEFAULT_QR_PARENT, ROLE_LABELS, run_guided_quadremesher
from .quadremesher_guides import prepare_quadremesher_guides
from .qa_render import render_views
from .retopo_runner import available_tools, run_strategy
from .strategy import build_strategies
from .uv_analysis import analyze_uv_scene
from .uv_guides import build_seam_plan
from .uv_overlay import generate_uv_seam_overlay


def default_output_dir():
    blend_dir = bpy.path.abspath("//")
    if blend_dir and blend_dir != "//":
        return str(Path(blend_dir) / "agent_retopo_runs")
    return str(Path.home() / "agent_retopo_runs")


class GRACE_AGENT_RETOPO_PG_settings(bpy.types.PropertyGroup):
    output_dir: StringProperty(
        name="输出目录",
        subtype="DIR_PATH",
        default="",
    )
    quality: EnumProperty(
        name="质量档位",
        items=[
            ("draft", "草稿", "快速探索拓扑"),
            ("balanced", "平衡", "默认拓扑密度"),
            ("high", "高质量", "更慢、更密的候选结果"),
        ],
        default="draft",
    )
    selected_only: BoolProperty(name="仅处理选中对象", default=True)
    execute: BoolProperty(name="实际执行", default=False)
    render_qa: BoolProperty(name="渲染质检图", default=True)
    qr_guide_angle: FloatProperty(name="QR 引导角度", default=45.0, min=1.0, max=179.0)
    qr_guide_boundaries: BoolProperty(name="包含边界引导", default=True)
    qr_addon_parent: StringProperty(
        name="QuadRemesher 路径",
        subtype="DIR_PATH",
        default=DEFAULT_QR_PARENT,
    )
    qr_target_count: IntProperty(name="QR 目标四边面", default=20000, min=100, max=2000000)
    qr_adaptive_size: FloatProperty(name="QR 曲率自适应", default=70.0, min=0.0, max=100.0)
    qr_use_materials: BoolProperty(name="使用材质边界引导", default=True)
    qr_use_normals: BoolProperty(name="使用锐边/法线引导", default=True)
    qr_auto_hard_edges: BoolProperty(name="QR 自动识别硬边", default=True)
    qr_apply_feature_curves: BoolProperty(name="使用 AGRT 引导线", default=True)
    qr_curve_radius_percent: FloatProperty(name="引导线投射半径 %", default=0.6, min=0.05, max=5.0)
    qr_timeout_seconds: IntProperty(name="QR 超时秒数", default=240, min=30, max=3600)
    lod_selected_only: BoolProperty(name="LOD 仅扫描选中", default=True)
    lod_include_hidden: BoolProperty(name="LOD 包含隐藏对象", default=False)
    lod_target_level: EnumProperty(
        name="当前 LOD 档",
        items=[
            ("LOD1", "LOD1", "较高密度的可用重拓扑版本"),
            ("LOD2", "LOD2", "中高密度"),
            ("LOD3", "LOD3", "中低密度"),
            ("LOD4", "LOD4", "最低密度交付候选"),
        ],
        default="LOD4",
    )
    lod_target_override: IntProperty(
        name="手动目标面数",
        description="0 表示使用扫描报告里的目标面数",
        default=0,
        min=0,
        max=2000000,
    )
    lod_apply_feature_curves: BoolProperty(name="LOD 使用已确认引导线", default=False)
    guide_role: EnumProperty(
        name="当前引导线用途",
        items=[
            ("remesh_guide", "重拓扑", "只用来引导 QuadRemesher 保持形体/转折"),
            ("uv_seam", "UV", "只作为之后自动拆 UV 的切线候选"),
            ("both", "两者", "既引导重拓扑，也作为 UV 切线候选"),
            ("reject", "废弃", "这条线不参与后续步骤"),
        ],
        default="both",
    )
    feature_high_angle: FloatProperty(name="高频特征角度", default=35.0, min=1.0, max=179.0)
    feature_low_angle: FloatProperty(name="低频特征角度", default=42.0, min=1.0, max=179.0)
    feature_radius_percent: FloatProperty(name="特征匹配半径 %", default=1.8, min=0.1, max=25.0)
    feature_low_proxy_ratio: FloatProperty(name="低频代理比例", default=0.04, min=0.005, max=1.0)
    feature_max_curves: IntProperty(name="最多候选曲线", default=12, min=1, max=64)
    feature_growth_radius_percent: FloatProperty(name="增长半径 %", default=3.0, min=0.1, max=25.0)
    feature_growth_steps: IntProperty(name="增长步数", default=5, min=1, max=32)
    uv_overlay_angle: FloatProperty(name="UV 锐边角度", default=45.0, min=1.0, max=179.0)
    qa_resolution: IntProperty(name="质检分辨率", default=1280, min=256, max=4096)


def _report_dir(settings):
    base = settings.output_dir or default_output_dir()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = Path(bpy.path.abspath(base)) / stamp
    path.mkdir(parents=True, exist_ok=True)
    return path


def _object_center(obj):
    points = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    return sum(points, points[0] * 0.0) / len(points)


def _main_context_mesh(reference_points=None):
    candidates = [
        obj
        for obj in bpy.data.objects
        if obj.type == "MESH"
        and not obj.name.startswith("AGRT_")
        and not obj.hide_viewport
    ]
    if not candidates:
        return None
    if reference_points:
        center = sum(reference_points, reference_points[0] * 0.0) / len(reference_points)
        return min(candidates, key=lambda obj: (_object_center(obj) - center).length)
    return max(candidates, key=lambda obj: len(obj.data.polygons))


def _choose_retopo_source(context):
    active = context.object
    if (
        active is not None
        and active.type == "MESH"
        and not active.name.startswith("AGRT_")
        and not active.get("agrt_visible_guide_lines")
        and not active.get("agrt_guide_head")
    ):
        return active
    selected = [
        obj
        for obj in context.selected_objects
        if obj.type == "MESH"
        and not obj.name.startswith("AGRT_")
        and not obj.get("agrt_visible_guide_lines")
        and not obj.get("agrt_guide_head")
    ]
    if selected:
        return max(selected, key=lambda obj: len(obj.data.polygons))
    named = [
        obj
        for obj in bpy.data.objects
        if obj.type == "MESH"
        and not obj.name.startswith("AGRT_")
        and (obj.name.startswith("高模源网格") or obj.get("grace_zero_start_role") == "source")
    ]
    if named:
        return max(named, key=lambda obj: len(obj.data.polygons))
    return _main_context_mesh()


def _safe_name(name):
    safe = "".join(ch if ch.isalnum() or ch in ("-", "_", ".") else "_" for ch in name)
    return safe.strip("_") or "object"


def _world_bbox_detail(obj):
    points = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    if not points:
        zero = Vector((0.0, 0.0, 0.0))
        return zero, zero, zero, 0.0, 0.0
    min_v = Vector((min(point.x for point in points), min(point.y for point in points), min(point.z for point in points)))
    max_v = Vector((max(point.x for point in points), max(point.y for point in points), max(point.z for point in points)))
    dims = max_v - min_v
    diagonal = float(dims.length)
    volume = max(float(dims.x * dims.y * dims.z), 0.0)
    return min_v, max_v, dims, diagonal, volume


def _evaluated_surface_stats(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        world = obj.matrix_world
        area = 0.0
        polygon_sides = {}
        for polygon in mesh.polygons:
            sides = len(polygon.vertices)
            polygon_sides[sides] = polygon_sides.get(sides, 0) + 1
        for tri in mesh.loop_triangles:
            verts = [world @ mesh.vertices[index].co for index in tri.vertices]
            area += ((verts[1] - verts[0]).cross(verts[2] - verts[0])).length * 0.5
        return {
            "vertices": len(mesh.vertices),
            "edges": len(mesh.edges),
            "faces": len(mesh.polygons),
            "triangles": polygon_sides.get(3, 0),
            "quads": polygon_sides.get(4, 0),
            "ngons": sum(count for sides, count in polygon_sides.items() if sides > 4),
            "polygon_sides": dict(sorted(polygon_sides.items())),
            "triangles_evaluated": len(mesh.loop_triangles),
            "surface_area": round(float(area), 6),
        }
    finally:
        evaluated.to_mesh_clear()


def _classify_lod_targets(item):
    faces = max(int(item.get("faces") or 0), 1)
    area = max(float(item.get("surface_area") or 0.0), 0.000001)
    diag = max(float(item.get("bbox_diagonal") or 0.0), 0.000001)
    density = faces / area
    size_weight = max(0.35, min(1.8, diag))

    if faces >= 500_000:
        lod0 = min(faces, int(180_000 * size_weight))
    elif faces >= 150_000:
        lod0 = min(faces, int(90_000 * size_weight))
    elif faces >= 40_000:
        lod0 = min(faces, int(35_000 * size_weight))
    elif faces >= 10_000:
        lod0 = min(faces, int(12_000 * size_weight))
    else:
        lod0 = faces

    lod0 = max(300, int(lod0))
    targets = [lod0]
    for ratio in (0.55, 0.32, 0.18, 0.10):
        targets.append(max(120, int(lod0 * ratio)))

    if faces < 8_000:
        active_start = 2
    elif faces < 25_000:
        active_start = 1
    else:
        active_start = 0

    risk = []
    if faces > 250_000:
        risk.append("very_dense")
    if density > 150_000:
        risk.append("high_spatial_density")
    if item.get("bbox_volume", 0.0) <= 0.000001:
        risk.append("flat_or_tiny_bbox")
    if item.get("has_shape_keys"):
        risk.append("shape_keys")
    if int(item.get("modifier_count") or 0) > 0:
        risk.append("modifiers")
    if int(item.get("nonmanifold_edges") or 0) > 0:
        risk.append("nonmanifold_edges")

    return {
        "lod_targets": {
            "LOD0": targets[0],
            "LOD1": targets[1],
            "LOD2": targets[2],
            "LOD3": targets[3],
            "LOD4": targets[4],
        },
        "recommended_start_lod": f"LOD{active_start}",
        "surface_density": round(float(density), 4),
        "risk": risk,
    }


def _lod_density_item(obj, depsgraph):
    min_v, max_v, dims, diagonal, volume = _world_bbox_detail(obj)
    item = mesh_stats(obj, detailed=True)
    item.update(_evaluated_surface_stats(obj, depsgraph))
    item.update(
        {
            "data_name": obj.data.name,
            "visible": not (obj.hide_viewport or obj.hide_get()),
            "selected": obj.select_get(),
            "has_shape_keys": obj.data.shape_keys is not None,
            "modifier_count": len(obj.modifiers),
            "bbox_min": [round(float(value), 6) for value in min_v],
            "bbox_max": [round(float(value), 6) for value in max_v],
            "bbox_dimensions": [round(float(value), 6) for value in dims],
            "bbox_diagonal": round(float(diagonal), 6),
            "bbox_volume": round(float(volume), 6),
        }
    )
    item.update(_classify_lod_targets(item))
    return item


def _materialize_evaluated_lod_source(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    mesh = bpy.data.meshes.new_from_object(evaluated, depsgraph=depsgraph)
    mesh.name = f"AGRT_LOD_EVAL_{_safe_name(obj.data.name)}"
    copy = bpy.data.objects.new(f"AGRT_LOD_EVAL_{_safe_name(obj.name)}", mesh)
    copy.matrix_world = obj.matrix_world.copy()
    copy["agrt_lod_original_source"] = obj.name
    copy["agrt_lod_stage"] = "evaluated_source"
    collection = obj.users_collection[0] if obj.users_collection else bpy.context.scene.collection
    collection.objects.link(copy)
    return copy


def _lod_scan_objects(context, settings):
    objects = context.selected_objects if settings.lod_selected_only else context.scene.objects
    result = []
    depsgraph = context.evaluated_depsgraph_get()
    for obj in objects:
        if obj.type != "MESH" or obj.name.startswith("AGRT_"):
            continue
        if not settings.lod_include_hidden and (obj.hide_viewport or obj.hide_get()):
            continue
        if len(obj.data.polygons) == 0:
            continue
        item = _lod_density_item(obj, depsgraph)
        result.append(item)
        obj["agrt_lod_source_faces"] = item["faces"]
        obj["agrt_lod_recommended_start"] = item["recommended_start_lod"]
        for level, target in item["lod_targets"].items():
            obj[f"agrt_lod_target_{level.lower()}"] = target
    result.sort(key=lambda entry: (entry["surface_density"], entry["faces"]), reverse=True)
    return result


def _write_lod_scan_html(report, html_path):
    rows = []
    for item in report["meshes"][:120]:
        targets = item["lod_targets"]
        risks = ", ".join(item["risk"]) if item["risk"] else "none"
        rows.append(
            "<tr>"
            f"<td>{escape(item['name'])}</td>"
            f"<td>{item['faces']:,}</td>"
            f"<td>{item['vertices']:,}</td>"
            f"<td>{item['surface_density']}</td>"
            f"<td>{escape(str(item['bbox_dimensions']))}</td>"
            f"<td>{escape(item['recommended_start_lod'])}</td>"
            f"<td>{targets['LOD0']:,} / {targets['LOD1']:,} / {targets['LOD2']:,} / {targets['LOD3']:,} / {targets['LOD4']:,}</td>"
            f"<td>{escape(risks)}</td>"
            "</tr>"
        )
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <title>Grace Retopo LOD 密度扫描</title>
  <style>
    body {{ margin: 0; background: #101418; color: #edf3f7; font-family: "Segoe UI", "Microsoft YaHei", Arial, sans-serif; }}
    main {{ max-width: 1440px; margin: 0 auto; padding: 28px; }}
    h1 {{ margin: 0 0 8px; }}
    p {{ color: #aab7c2; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; table-layout: fixed; }}
    th, td {{ border: 1px solid #35424d; padding: 8px; vertical-align: top; overflow-wrap: anywhere; }}
    th {{ background: #202a33; }}
  </style>
</head>
<body>
<main>
  <h1>Grace Retopo LOD 密度扫描</h1>
  <p>源文件：{escape(report.get('blend') or '')}</p>
  <p>Mesh 数：{report['mesh_count']}；总面数：{report['total_faces']:,}；总顶点：{report['total_vertices']:,}</p>
  <p>LOD0 在这里表示当前高模/最高可用源；LOD1-LOD4 是给 QuadRemesher 的逐档目标。低密度部件会给出更靠后的起始档，避免无意义地重复重拓扑。</p>
  <table>
    <thead><tr><th>部件</th><th>面</th><th>顶点</th><th>空间密度</th><th>尺寸</th><th>建议起始档</th><th>目标 LOD0-4</th><th>风险</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>
</main>
</body>
</html>
"""
    html_path.write_text(html, encoding="utf-8")
    return html_path


def _relative_img(html_path, image_path):
    try:
        return escape(Path(image_path).relative_to(html_path.parent).as_posix())
    except ValueError:
        return escape(str(image_path).replace("\\", "/"))


def _write_lod_single_html(report, html_path):
    renders = report.get("renders") or {}
    rows = []
    for view in ("front", "side", "top", "three_quarter"):
        src = (renders.get("source") or {}).get(view)
        result = (renders.get("result") or {}).get(view)
        src_html = f'<img src="{_relative_img(html_path, src)}" />' if src else ""
        result_html = f'<img src="{_relative_img(html_path, result)}" />' if result else ""
        rows.append(
            "<tr>"
            f"<td>{escape(view)}</td>"
            f"<td>{src_html}</td>"
            f"<td>{result_html}</td>"
            "</tr>"
        )
    source_stats = report.get("source_stats") or {}
    result_stats = report.get("result_stats") or {}
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <title>Grace Retopo 单部件 LOD QA</title>
  <style>
    body {{ margin: 0; background: #101418; color: #edf3f7; font-family: "Segoe UI", "Microsoft YaHei", Arial, sans-serif; }}
    main {{ max-width: 1320px; margin: 0 auto; padding: 28px; }}
    h1 {{ margin: 0 0 8px; }}
    p {{ color: #aab7c2; }}
    table {{ width: 100%; border-collapse: collapse; table-layout: fixed; }}
    th, td {{ border: 1px solid #35424d; padding: 8px; vertical-align: top; overflow-wrap: anywhere; }}
    th {{ background: #202a33; }}
    img {{ width: 100%; display: block; background: #252b31; }}
  </style>
</head>
<body>
<main>
  <h1>Grace Retopo 单部件 LOD QA</h1>
  <p>部件：{escape(report.get('source_name') or '')}；档位：{escape(report.get('level') or '')}；目标面数：{report.get('target_count', 0):,}；状态：{escape(report.get('status') or '')}</p>
  <p>源面数：{int(source_stats.get('faces') or 0):,}；结果面数：{int(result_stats.get('faces') or 0):,}；结果四边面：{int(result_stats.get('quads') or 0):,}；结果三角面：{int(result_stats.get('triangles') or 0):,}</p>
  <table>
    <thead><tr><th>视角</th><th>源高模</th><th>LOD 结果</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>
</main>
</body>
</html>
"""
    html_path.write_text(html, encoding="utf-8")
    return html_path


class GRACE_AGENT_RETOPO_OT_probe(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.probe"
    bl_label = "探测网格"
    bl_description = "为选中对象或场景网格写出 JSON 清单"

    def execute(self, context):
        settings = context.scene.grace_agent_retopo
        out_dir = _report_dir(settings)
        stats = analyze_scene(context, selected_only=settings.selected_only, detailed=False)
        report = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "blend": bpy.data.filepath,
            "tools": available_tools(headless=False),
            "meshes": stats,
        }
        report_path = out_dir / "probe.json"
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        self.report({"INFO"}, f"Wrote {report_path}")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_OT_plan(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.plan"
    bl_label = "规划重拓扑"
    bl_description = "只生成重拓扑策略，不修改网格"

    def execute(self, context):
        settings = context.scene.grace_agent_retopo
        out_dir = _report_dir(settings)
        stats = analyze_scene(context, selected_only=settings.selected_only, detailed=False)
        tools = available_tools(headless=False)
        plans = build_strategies(stats, tools=tools, quality=settings.quality)
        report = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "blend": bpy.data.filepath,
            "tools": tools,
            "plans": plans,
        }
        report_path = out_dir / "plan.json"
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        self.report({"INFO"}, f"Wrote {report_path}")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_OT_batch(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.batch"
    bl_label = "批量重拓扑"
    bl_description = "运行或预演 Agent 选择的重拓扑策略"

    def execute(self, context):
        settings = context.scene.grace_agent_retopo
        out_dir = _report_dir(settings)
        mesh_objects = [
            obj
            for obj in (context.selected_objects if settings.selected_only else context.scene.objects)
            if obj.type == "MESH"
        ]
        tools = available_tools(headless=False)
        stats = [mesh_stats(obj) for obj in mesh_objects]
        plans = build_strategies(stats, tools=tools, quality=settings.quality)

        results = []
        result_objects = []
        for obj, plan in zip(mesh_objects, plans):
            run = run_strategy(obj, plan, execute=settings.execute)
            results.append(run)
            result_name = run.get("result_object")
            if run.get("success") and result_name and bpy.data.objects.get(result_name):
                result_objects.append(bpy.data.objects[result_name])

        renders = {}
        if settings.execute and settings.render_qa and result_objects:
            renders = render_views(result_objects, out_dir / "renders", "batch_result")

        report = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "blend": bpy.data.filepath,
            "execute": settings.execute,
            "tools": tools,
            "results": results,
            "renders": renders,
        }
        report_path = out_dir / "batch_report.json"
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        if settings.execute and result_objects:
            bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "candidate.blend"))
        self.report({"INFO"}, f"Wrote {report_path}")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_OT_prepare_qr_guides(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.prepare_qr_guides"
    bl_label = "准备 QR 引导"
    bl_description = "创建可编辑的 QuadRemesher 引导副本，标出锐边、边界和转折面候选"

    def execute(self, context):
        settings = context.scene.grace_agent_retopo
        out_dir = _report_dir(settings)
        mesh_objects = [
            obj
            for obj in (context.selected_objects if settings.selected_only else context.scene.objects)
            if obj.type == "MESH"
        ]
        if not mesh_objects:
            self.report({"ERROR"}, "请至少选择一个网格")
            return {"CANCELLED"}

        guides = []
        reports = []
        for obj in mesh_objects:
            guide, report = prepare_quadremesher_guides(
                obj,
                out_dir,
                angle_deg=settings.qr_guide_angle,
                include_boundaries=settings.qr_guide_boundaries,
            )
            guides.append(guide)
            reports.append(report)

        bpy.ops.object.select_all(action="DESELECT")
        for guide in guides:
            guide.select_set(True)
        context.view_layer.objects.active = guides[0]

        report = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "blend": bpy.data.filepath,
            "guide_angle": settings.qr_guide_angle,
            "include_boundaries": settings.qr_guide_boundaries,
            "guides": reports,
        }
        report_path = out_dir / "quadremesher_manual_guide_stage.json"
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "manual_quadremesher_guides.blend"))
        self.report({"INFO"}, f"Wrote {report_path}")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_OT_feature_curve_lab(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.feature_curve_lab"
    bl_label = "特征曲线实验室"
    bl_description = "生成多尺度特征点云、持久候选曲线和人工引导头"

    def execute(self, context):
        settings = context.scene.grace_agent_retopo
        source = context.object
        if source is None or source.type != "MESH":
            self.report({"ERROR"}, "活动对象必须是高精度源网格")
            return {"CANCELLED"}

        selected_meshes = [
            obj
            for obj in context.selected_objects
            if obj.type == "MESH" and obj.name != source.name
        ]
        low_obj = None
        if selected_meshes:
            low_obj = min(selected_meshes, key=lambda obj: len(obj.data.polygons))

        out_dir = _report_dir(settings)
        report, overlays = build_feature_curve_lab(
            source,
            out_dir,
            low_obj=low_obj,
            high_angle_deg=settings.feature_high_angle,
            low_angle_deg=settings.feature_low_angle,
            persistence_radius_ratio=settings.feature_radius_percent / 100.0,
            low_proxy_ratio=settings.feature_low_proxy_ratio,
            max_curves=settings.feature_max_curves,
        )

        if settings.render_qa and overlays:
            report["renders"] = render_views(
                [source, *overlays],
                out_dir / "renders",
                "feature_curve_lab",
                resolution=settings.qa_resolution,
            )
            report_path = out_dir / "feature_curve_lab_report.json"
            report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

        bpy.ops.object.select_all(action="DESELECT")
        for overlay in overlays:
            overlay.select_set(True)
        if overlays:
            context.view_layer.objects.active = overlays[-1]
        bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "feature_curve_lab.blend"))
        self.report({"INFO"}, f"Wrote {out_dir / 'feature_curve_lab_report.json'}")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_OT_sample_feature_clouds(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.sample_feature_clouds"
    bl_label = "1 采样点云"
    bl_description = "只生成高频、低频、持久特征点云，不生成候选线"

    def execute(self, context):
        settings = context.scene.grace_agent_retopo
        source = context.object
        if source is None or source.type != "MESH":
            self.report({"ERROR"}, "请先选中高模源网格")
            return {"CANCELLED"}

        selected_meshes = [
            obj
            for obj in context.selected_objects
            if obj.type == "MESH" and obj.name != source.name
        ]
        low_obj = min(selected_meshes, key=lambda obj: len(obj.data.polygons)) if selected_meshes else None

        out_dir = _report_dir(settings)
        report, overlays = build_feature_curve_lab(
            source,
            out_dir,
            low_obj=low_obj,
            high_angle_deg=settings.feature_high_angle,
            low_angle_deg=settings.feature_low_angle,
            persistence_radius_ratio=settings.feature_radius_percent / 100.0,
            low_proxy_ratio=settings.feature_low_proxy_ratio,
            max_curves=settings.feature_max_curves,
            create_curves=False,
        )
        if settings.render_qa and overlays:
            report["renders"] = render_views(
                [source, *overlays],
                out_dir / "renders",
                "feature_cloud_sampling",
                resolution=settings.qa_resolution,
            )
            (out_dir / "feature_curve_lab_report.json").write_text(
                json.dumps(report, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        bpy.ops.object.select_all(action="DESELECT")
        for overlay in overlays:
            overlay.select_set(True)
        if overlays:
            context.view_layer.objects.active = overlays[-1]
        bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "feature_cloud_sampling.blend"))
        self.report({"INFO"}, f"采样完成：{out_dir / 'feature_curve_lab_report.json'}")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_OT_select_guide_head(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.select_guide_head"
    bl_label = "3 找到引导头"
    bl_description = "选中当前曲线对应的橙色引导头；如果没选曲线，就选第一条候选线的头"

    def execute(self, context):
        curve, head = find_feature_curve_and_head(context)
        if curve is None or head is None:
            curve, head = find_first_curve_and_head()
        if curve is None or head is None:
            self.report({"ERROR"}, "场景里还没有候选线和引导头。请先点击 2 生成候选线。")
            return {"CANCELLED"}
        emphasize_guide_head(head)
        bpy.ops.object.select_all(action="DESELECT")
        curve.select_set(True)
        head.select_set(True)
        context.view_layer.objects.active = head
        self.report({"INFO"}, f"已选中引导头：{head.name}")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_OT_pin_guide_head(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.pin_guide_head"
    bl_label = "Pin 橙色头为下一点"
    bl_description = "把当前橙色引导头明确写入黄线尾端，作为下一次增长的强制目标"

    def execute(self, context):
        settings = context.scene.grace_agent_retopo
        curve, head = find_feature_curve_and_head(context)
        if curve is None:
            self.report({"ERROR"}, "请选择 AGRT_CURVE_* 曲线或它的 AGRT_GUIDE_HEAD_* 引导头")
            return {"CANCELLED"}
        if head is None:
            self.report({"ERROR"}, "找不到所选曲线对应的橙色引导头")
            return {"CANCELLED"}
        try:
            result = pin_guide_head_as_next_point(curve, head)
        except ValueError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}

        out_dir = _report_dir(settings)
        report = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "blend": bpy.data.filepath,
            "pin": result,
            "manual_checkpoint": {
                "state": result["state"],
                "next_actions": [
                    "橙色头已经写入黄线尾端，下一次增长会从这个点继续。",
                    "如果 pin 错了，点 撤回上一段。",
                    "如果这条线已经够用，点 结束当前线 或 闭合当前线。",
                ],
            },
        }
        report_path = out_dir / "guide_head_pin_report.json"
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        self.report({"INFO"}, f"已 Pin 橙色头：{report_path}")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_OT_grow_guide_segment(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.grow_guide_segment"
    bl_label = "增长一段引导线"
    bl_description = "从选中曲线的引导头增长一小段，然后停止等待检查"

    def execute(self, context):
        settings = context.scene.grace_agent_retopo
        curve, head = find_feature_curve_and_head(context)
        if curve is None:
            self.report({"ERROR"}, "请选择 AGRT_CURVE_* 曲线或它的 AGRT_GUIDE_HEAD_* 引导头")
            return {"CANCELLED"}
        if head is None:
            self.report({"ERROR"}, "找不到所选曲线对应的引导头")
            return {"CANCELLED"}

        cloud = find_persistent_cloud()
        if cloud is None:
            self.report({"ERROR"}, "找不到 AGRT_PERSISTENT_FEATURE_CLOUD_* 持久点云对象")
            return {"CANCELLED"}
        persistent_points = load_feature_points_from_cloud(cloud)
        if not persistent_points:
            self.report({"ERROR"}, "持久点云里没有可读取的点")
            return {"CANCELLED"}

        out_dir = _report_dir(settings)
        try:
            result = grow_curve_segment(
                curve,
                head,
                persistent_points,
                search_radius_ratio=settings.feature_growth_radius_percent / 100.0,
                max_steps=settings.feature_growth_steps,
            )
        except ValueError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        report = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "blend": bpy.data.filepath,
            "persistent_cloud": cloud.name,
            "growth": result,
            "manual_checkpoint": {
                "state": result["state"],
                "next_actions": [
                    "Inspect the new yellow curve segment.",
                    "Move the orange guide head if the next local direction is wrong.",
                    "Run Grow Guide Segment again to continue.",
                    "Change agrt_curve_role to remesh_guide, uv_seam, both, or reject when the curve is clear.",
                ],
            },
        }
        if settings.render_qa:
            render_subjects = [curve, head, cloud]
            main_mesh = _main_context_mesh([head.location])
            if main_mesh is not None:
                render_subjects.insert(0, main_mesh)
            report["renders"] = render_views(
                render_subjects,
                out_dir / "renders",
                "guide_segment_growth",
                resolution=settings.qa_resolution,
            )
        report_path = out_dir / "guide_segment_growth_report.json"
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "guide_segment_growth.blend"))
        self.report({"INFO"}, f"Wrote {report_path}")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_OT_complete_guide_curve(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.complete_guide_curve"
    bl_label = "结束当前线"
    bl_description = "把当前黄线标记为完成；也可以强制闭合为环线"

    action: EnumProperty(
        name="动作",
        items=[
            ("finish", "结束", "保持开放曲线，标记为已完成"),
            ("close", "闭合", "把当前曲线设置为闭合环线并标记为已完成"),
        ],
        default="finish",
    )

    def execute(self, context):
        settings = context.scene.grace_agent_retopo
        curve, head = find_feature_curve_and_head(context)
        if curve is None:
            self.report({"ERROR"}, "请选择要结束的 AGRT_CURVE_* 曲线或它的引导头")
            return {"CANCELLED"}
        try:
            result = complete_curve(curve, head, close=self.action == "close")
        except ValueError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        out_dir = _report_dir(settings)
        report = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "blend": bpy.data.filepath,
            "completion": result,
            "manual_checkpoint": {
                "state": result["state"],
                "next_actions": [
                    "现在可以给这条线标记用途：给 QR、给 UV、两者或废弃。",
                    "如果还有下一条线，点 3 找到引导头 切到下一条。",
                    "所有关键线确认后，点 5 执行重拓扑。",
                ],
            },
        }
        report_path = out_dir / "guide_curve_completion_report.json"
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        action_label = "闭合" if self.action == "close" else "结束"
        self.report({"INFO"}, f"{curve.name} 已{action_label}：{report_path}")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_OT_undo_guide_segment(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.undo_guide_segment"
    bl_label = "撤回上一段"
    bl_description = "撤回当前候选线最近一次由插件增长出来的段"

    def execute(self, context):
        settings = context.scene.grace_agent_retopo
        curve, head = find_feature_curve_and_head(context)
        if curve is None:
            self.report({"ERROR"}, "请选择要撤回的 AGRT_CURVE_* 曲线或它的引导头")
            return {"CANCELLED"}
        try:
            result = undo_last_curve_segment(curve, head)
        except ValueError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        out_dir = _report_dir(settings)
        report = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "blend": bpy.data.filepath,
            "undo": result,
            "manual_checkpoint": {
                "state": result["state"],
                "next_actions": [
                    "如果撤回后方向仍不对，移动橙色引导头。",
                    "点 增长一段引导线 重新尝试。",
                ],
            },
        }
        report_path = out_dir / "guide_segment_undo_report.json"
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "guide_segment_undo.blend"))
        self.report({"INFO"}, f"已撤回上一段：{report_path}")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_OT_set_curve_role(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.set_curve_role"
    bl_label = "设置引导线用途"
    bl_description = "把当前选中的 AGRT 曲线标记为重拓扑引导、UV 切线、两者或废弃"

    role: EnumProperty(
        name="用途",
        items=[
            ("remesh_guide", "重拓扑", "只用来引导 QuadRemesher"),
            ("uv_seam", "UV", "只作为之后自动拆 UV 的切线候选"),
            ("both", "两者", "既引导重拓扑，也作为 UV 切线候选"),
            ("reject", "废弃", "不参与后续步骤"),
        ],
        default="both",
    )

    def execute(self, context):
        curve, head = find_feature_curve_and_head(context)
        if curve is None:
            self.report({"ERROR"}, "请选择 AGRT_CURVE_* 曲线或它的橙色引导头")
            return {"CANCELLED"}
        curve["agrt_curve_role"] = self.role
        curve["agrt_curve_role_label"] = ROLE_LABELS.get(self.role, self.role)
        curve["agrt_curve_role_user_set"] = True
        curve["agrt_curve_role_set_at"] = datetime.now().isoformat(timespec="seconds")
        if head is not None:
            head["agrt_curve_role"] = self.role
            head["agrt_curve_role_label"] = ROLE_LABELS.get(self.role, self.role)
            head["agrt_curve_role_user_set"] = True
        self.report({"INFO"}, f"{curve.name} 已标为：{ROLE_LABELS.get(self.role, self.role)}")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_OT_run_guided_quadremesher(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.run_guided_quadremesher"
    bl_label = "5 执行重拓扑"
    bl_description = "在 Grace Retopo 面板内直接加载并执行 QuadRemesher，使用锐边、材质和 AGRT 引导线"

    def execute(self, context):
        settings = context.scene.grace_agent_retopo
        source = _choose_retopo_source(context)
        if source is None or source.type != "MESH":
            self.report({"ERROR"}, "找不到可重拓扑的源网格。请选中高模源网格。")
            return {"CANCELLED"}

        out_dir = _report_dir(settings)
        try:
            report, working, result_obj = run_guided_quadremesher(
                source,
                out_dir,
                addon_parent=settings.qr_addon_parent,
                target_count=settings.qr_target_count,
                adaptive_size=settings.qr_adaptive_size,
                guide_angle_deg=settings.qr_guide_angle,
                apply_curves=settings.qr_apply_feature_curves,
                curve_radius_ratio=settings.qr_curve_radius_percent / 100.0,
                use_materials=settings.qr_use_materials,
                use_normals=settings.qr_use_normals,
                autodetect_hard_edges=settings.qr_auto_hard_edges,
                timeout=settings.qr_timeout_seconds,
            )
        except Exception as exc:
            self.report({"ERROR"}, f"QuadRemesher 执行失败：{type(exc).__name__}: {exc}")
            return {"CANCELLED"}

        render_subjects = [obj for obj in (source, result_obj) if obj is not None]
        if settings.render_qa and render_subjects:
            report["renders"] = render_views(
                render_subjects,
                out_dir / "renders",
                "guided_quadremesher",
                resolution=settings.qa_resolution,
            )
            (out_dir / "guided_quadremesher_report.json").write_text(
                json.dumps(report, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

        bpy.ops.object.select_all(action="DESELECT")
        if source:
            source.select_set(True)
        if result_obj:
            result_obj.select_set(True)
            context.view_layer.objects.active = result_obj
        else:
            working.select_set(True)
            context.view_layer.objects.active = working
        bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "guided_quadremesher.blend"))

        if result_obj is None:
            self.report({"ERROR"}, f"QuadRemesher 没有返回结果：{out_dir / 'guided_quadremesher_report.json'}")
            return {"CANCELLED"}
        self.report({"INFO"}, f"重拓扑完成：{result_obj.name}")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_OT_lod_density_scan(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.lod_density_scan"
    bl_label = "扫描 LOD 密度"
    bl_description = "扫描部件空间密度，写出中文 HTML 和 JSON，并把 LOD 目标写到对象自定义属性"

    def execute(self, context):
        settings = context.scene.grace_agent_retopo
        out_dir = _report_dir(settings)
        meshes = _lod_scan_objects(context, settings)
        if not meshes:
            self.report({"ERROR"}, "没有找到可扫描的网格。请选中部件，或关闭 LOD 仅扫描选中。")
            return {"CANCELLED"}

        report = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "blend": bpy.data.filepath,
            "selected_only": settings.lod_selected_only,
            "include_hidden": settings.lod_include_hidden,
            "mesh_count": len(meshes),
            "total_faces": sum(item["faces"] for item in meshes),
            "total_vertices": sum(item["vertices"] for item in meshes),
            "meshes": meshes,
        }
        json_path = out_dir / "lod_density_scan.json"
        html_path = out_dir / "lod_density_scan.html"
        json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        _write_lod_scan_html(report, html_path)
        self.report({"INFO"}, f"LOD 密度扫描完成：{html_path}")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_OT_lod_run_active_quadremesher(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.lod_run_active_quadremesher"
    bl_label = "执行当前部件 LOD"
    bl_description = "只对当前聚焦部件执行一个 LOD 档的 QuadRemesher，失败会停手并写出报告"

    def execute(self, context):
        settings = context.scene.grace_agent_retopo
        source = _choose_retopo_source(context)
        if source is None or source.type != "MESH":
            self.report({"ERROR"}, "找不到当前 LOD 源部件。请选中一个高模部件。")
            return {"CANCELLED"}

        out_dir = _report_dir(settings)
        depsgraph = context.evaluated_depsgraph_get()
        source_stats = _lod_density_item(source, depsgraph)
        level = settings.lod_target_level
        target_count = int(settings.lod_target_override or source_stats["lod_targets"].get(level, settings.qr_target_count))
        report = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "blend": bpy.data.filepath,
            "source_name": source.name,
            "level": level,
            "target_count": target_count,
            "source_stats": source_stats,
            "status": "running",
        }

        qr_source = source
        evaluated_source = None
        if source.modifiers:
            evaluated_source = _materialize_evaluated_lod_source(source, depsgraph)
            qr_source = evaluated_source
            report["qr_source_name"] = evaluated_source.name
            report["preflight"] = ["materialize_evaluated_mesh_for_modifiers"]

        try:
            qr_report, working, result_obj = run_guided_quadremesher(
                qr_source,
                out_dir,
                addon_parent=settings.qr_addon_parent,
                target_count=target_count,
                adaptive_size=settings.qr_adaptive_size,
                guide_angle_deg=settings.qr_guide_angle,
                apply_curves=settings.lod_apply_feature_curves,
                curve_radius_ratio=settings.qr_curve_radius_percent / 100.0,
                use_materials=settings.qr_use_materials,
                use_normals=settings.qr_use_normals,
                autodetect_hard_edges=settings.qr_auto_hard_edges,
                timeout=settings.qr_timeout_seconds,
            )
            report["qr_report"] = qr_report
        except Exception as exc:
            if evaluated_source is not None:
                evaluated_source.hide_viewport = True
                evaluated_source.hide_render = True
            report["status"] = "failed"
            report["error"] = f"{type(exc).__name__}: {exc}"
            json_path = out_dir / "lod_single_part_report.json"
            html_path = out_dir / "lod_single_part_qa.html"
            json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
            _write_lod_single_html(report, html_path)
            self.report({"ERROR"}, f"LOD QR 失败：{report['error']}")
            return {"CANCELLED"}

        if evaluated_source is not None:
            evaluated_source.hide_viewport = True
            evaluated_source.hide_render = True

        if result_obj is None:
            report["status"] = "no_result"
            json_path = out_dir / "lod_single_part_report.json"
            html_path = out_dir / "lod_single_part_qa.html"
            json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
            _write_lod_single_html(report, html_path)
            self.report({"ERROR"}, f"QuadRemesher 没有返回结果：{html_path}")
            return {"CANCELLED"}

        result_obj.name = f"AGRT_LOD_{_safe_name(source.name)}_{level}"
        result_obj.data.name = f"{result_obj.name}_mesh"
        result_obj["agrt_lod_source"] = source.name
        result_obj["agrt_lod_level"] = level
        result_obj["agrt_lod_target_count"] = target_count
        result_obj["agrt_lod_source_faces"] = source_stats["faces"]
        result_stats = mesh_stats(result_obj, detailed=True)
        report["result_name"] = result_obj.name
        report["result_stats"] = result_stats
        report["status"] = "ok"

        if settings.render_qa:
            report["renders"] = {
                "source": render_views(
                    [source],
                    out_dir / "renders" / "source",
                    f"{_safe_name(source.name)}_source",
                    resolution=settings.qa_resolution,
                ),
                "result": render_views(
                    [result_obj],
                    out_dir / "renders" / level,
                    f"{_safe_name(source.name)}_{level}",
                    resolution=settings.qa_resolution,
                ),
            }

        json_path = out_dir / "lod_single_part_report.json"
        html_path = out_dir / "lod_single_part_qa.html"
        json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        _write_lod_single_html(report, html_path)

        bpy.ops.object.select_all(action="DESELECT")
        source.select_set(True)
        result_obj.select_set(True)
        context.view_layer.objects.active = result_obj
        bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / f"lod_{_safe_name(source.name)}_{level}.blend"))

        self.report({"INFO"}, f"{level} 完成：{result_obj.name}，QA：{html_path}")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_OT_uv_plan(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.uv_plan"
    bl_label = "规划 UV"
    bl_description = "为选中对象或场景网格写出 UV 清单和语义切线计划"

    def execute(self, context):
        settings = context.scene.grace_agent_retopo
        out_dir = _report_dir(settings)
        inventory = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "blend": bpy.data.filepath,
            "selected_only": settings.selected_only,
            "objects": analyze_uv_scene(context, selected_only=settings.selected_only, detailed=True),
        }
        seam_plan = build_seam_plan(inventory)
        inventory_path = out_dir / "uv_inventory.json"
        seam_plan_path = out_dir / "uv_seam_plan.json"
        inventory_path.write_text(json.dumps(inventory, indent=2), encoding="utf-8")
        seam_plan_path.write_text(json.dumps(seam_plan, indent=2), encoding="utf-8")
        self.report({"INFO"}, f"Wrote {inventory_path} and {seam_plan_path}")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_OT_uv_overlay(bpy.types.Operator):
    bl_idname = "grace_agent_retopo.uv_overlay"
    bl_label = "渲染 UV 引导"
    bl_description = "为活动网格渲染边界和锐角 UV 切线引导图"

    def execute(self, context):
        settings = context.scene.grace_agent_retopo
        obj = context.object
        if obj is None or obj.type != "MESH":
            self.report({"ERROR"}, "活动对象必须是网格")
            return {"CANCELLED"}
        out_dir = _report_dir(settings)
        report, overlays = generate_uv_seam_overlay(
            obj,
            out_dir,
            mark_boundary=True,
            sharp_angle_deg=settings.uv_overlay_angle,
            resolution=settings.qa_resolution,
        )
        bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "uv_seam_overlay.blend"))
        report_path = out_dir / "uv_seam_overlay_report.json"
        self.report({"INFO"}, f"Wrote {report_path} with {len(overlays)} overlays")
        return {"FINISHED"}


class GRACE_AGENT_RETOPO_PT_panel(bpy.types.Panel):
    bl_label = "Grace Agent Retopo"
    bl_idname = "GRACE_AGENT_RETOPO_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Grace Retopo"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.grace_agent_retopo
        box = layout.box()
        box.label(text="先从采样开始")
        box.prop(settings, "output_dir")
        box.prop(settings, "selected_only")
        box.prop(settings, "render_qa")
        box.prop(settings, "qa_resolution")
        box.prop(settings, "feature_high_angle")
        box.prop(settings, "feature_low_angle")
        box.prop(settings, "feature_radius_percent")
        box.operator("grace_agent_retopo.sample_feature_clouds")

        box = layout.box()
        box.label(text="生成和监督引导线")
        box.prop(settings, "feature_low_proxy_ratio")
        box.prop(settings, "feature_max_curves")
        box.operator("grace_agent_retopo.feature_curve_lab", text="2 生成候选线")
        box.operator("grace_agent_retopo.select_guide_head")
        box.prop(settings, "feature_growth_radius_percent")
        box.prop(settings, "feature_growth_steps")
        box.operator("grace_agent_retopo.grow_guide_segment", text="4 增长一段引导线")
        box.operator("grace_agent_retopo.pin_guide_head", text="Pin 橙色头为下一点")
        box.operator("grace_agent_retopo.undo_guide_segment")
        complete_row = box.row(align=True)
        complete_row.operator("grace_agent_retopo.complete_guide_curve", text="闭合当前线").action = "close"
        complete_row.operator("grace_agent_retopo.complete_guide_curve", text="结束当前线").action = "finish"
        box.prop(settings, "guide_role")
        role_row = box.row(align=True)
        role_row.operator("grace_agent_retopo.set_curve_role", text="给 QR").role = "remesh_guide"
        role_row.operator("grace_agent_retopo.set_curve_role", text="给 UV").role = "uv_seam"
        role_row.operator("grace_agent_retopo.set_curve_role", text="两者").role = "both"
        role_row.operator("grace_agent_retopo.set_curve_role", text="废弃").role = "reject"

        box = layout.box()
        box.label(text="LOD / QR 批处理入口")
        box.prop(settings, "lod_selected_only")
        box.prop(settings, "lod_include_hidden")
        box.operator("grace_agent_retopo.lod_density_scan", icon="VIEWZOOM")
        box.prop(settings, "lod_target_level")
        box.prop(settings, "lod_target_override")
        box.prop(settings, "lod_apply_feature_curves")
        box.operator("grace_agent_retopo.lod_run_active_quadremesher", icon="MOD_REMESH")

        box = layout.box()
        box.label(text="后续重拓扑 / UV")
        box.prop(settings, "quality")
        box.prop(settings, "execute")
        box.operator("grace_agent_retopo.probe", icon="VIEWZOOM")
        box.operator("grace_agent_retopo.plan", icon="PRESET")
        box.prop(settings, "qr_guide_angle")
        box.prop(settings, "qr_guide_boundaries")
        box.operator("grace_agent_retopo.prepare_qr_guides", icon="MOD_EDGESPLIT")
        box.prop(settings, "qr_target_count")
        box.prop(settings, "qr_adaptive_size")
        box.prop(settings, "qr_apply_feature_curves")
        box.prop(settings, "qr_curve_radius_percent")
        box.prop(settings, "qr_use_materials")
        box.prop(settings, "qr_use_normals")
        box.prop(settings, "qr_auto_hard_edges")
        box.prop(settings, "qr_timeout_seconds")
        box.prop(settings, "qr_addon_parent")
        box.operator("grace_agent_retopo.run_guided_quadremesher", icon="MOD_REMESH")
        box.operator("grace_agent_retopo.batch", icon="MOD_REMESH", text="旧版批量策略")
        box.prop(settings, "uv_overlay_angle")
        box.operator("grace_agent_retopo.uv_plan", icon="UV")
        box.operator("grace_agent_retopo.uv_overlay", icon="MOD_EDGESPLIT")


classes = (
    GRACE_AGENT_RETOPO_PG_settings,
    GRACE_AGENT_RETOPO_OT_probe,
    GRACE_AGENT_RETOPO_OT_plan,
    GRACE_AGENT_RETOPO_OT_batch,
    GRACE_AGENT_RETOPO_OT_prepare_qr_guides,
    GRACE_AGENT_RETOPO_OT_feature_curve_lab,
    GRACE_AGENT_RETOPO_OT_sample_feature_clouds,
    GRACE_AGENT_RETOPO_OT_select_guide_head,
    GRACE_AGENT_RETOPO_OT_pin_guide_head,
    GRACE_AGENT_RETOPO_OT_grow_guide_segment,
    GRACE_AGENT_RETOPO_OT_complete_guide_curve,
    GRACE_AGENT_RETOPO_OT_undo_guide_segment,
    GRACE_AGENT_RETOPO_OT_set_curve_role,
    GRACE_AGENT_RETOPO_OT_run_guided_quadremesher,
    GRACE_AGENT_RETOPO_OT_lod_density_scan,
    GRACE_AGENT_RETOPO_OT_lod_run_active_quadremesher,
    GRACE_AGENT_RETOPO_OT_uv_plan,
    GRACE_AGENT_RETOPO_OT_uv_overlay,
    GRACE_AGENT_RETOPO_PT_panel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.grace_agent_retopo = bpy.props.PointerProperty(type=GRACE_AGENT_RETOPO_PG_settings)


def unregister():
    if hasattr(bpy.types.Scene, "grace_agent_retopo"):
        del bpy.types.Scene.grace_agent_retopo
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
