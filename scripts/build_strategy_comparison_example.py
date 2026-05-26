from __future__ import annotations

import html
import json
import math
import shutil
from datetime import datetime
from pathlib import Path

import bpy
from mathutils import Matrix, Vector


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUNS_DIR = PROJECT_ROOT / "runs"
EXAMPLE_DIR = PROJECT_ROOT / "examples" / "strategy_comparison"
PRESENTATION_SCALE = 3.0
SOURCE_BLEND = Path(
    r"C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend"
)


STRATEGIES = [
    {
        "id": "source",
        "title": "01 Source",
        "subtitle": "高密度原始网格",
        "blend": SOURCE_BLEND,
        "object": "Merged_G9o.081",
        "report": RUNS_DIR / "voxel_calibration_30_corrected_small" / "voxel_report.json",
        "gallery_image": RUNS_DIR
        / "visual_compare_small_20000_adaptive70_v2"
        / "source"
        / "small_20000_adaptive70_source_three_quarter.png",
        "stats_path": ["input_meshes", 0],
        "verdict": "715k verts / 728k faces；只作为保形参考，不直接交付。",
        "scene_note": "保形参考",
        "color": (0.62, 0.64, 0.67, 1.0),
    },
    {
        "id": "voxel30",
        "title": "02 Voxel 30",
        "subtitle": "体素粗代理",
        "blend": RUNS_DIR / "voxel_calibration_30_corrected_small" / "voxel_candidate.blend",
        "object": "Merged_G9o.081_VOXEL",
        "report": RUNS_DIR / "voxel_calibration_30_corrected_small" / "voxel_report.json",
        "gallery_image": RUNS_DIR
        / "voxel_calibration_30_corrected_small"
        / "renders"
        / "voxel_result_three_quarter.png",
        "stats_path": ["results", 0, "result_stats"],
        "verdict": "502 quads；极快但过度简化，只适合代理/预处理。",
        "scene_note": "粗代理反例",
        "color": (0.96, 0.67, 0.25, 1.0),
    },
    {
        "id": "qr8k",
        "title": "03 QuadRemesher 8k",
        "subtitle": "低密度快速基线",
        "blend": RUNS_DIR / "quadremesher_small_8000" / "quadremesher_candidate.blend",
        "object": "Retopo_Merged_G9o.081_QRTEST",
        "report": RUNS_DIR / "quadremesher_small_8000" / "quadremesher_report.json",
        "gallery_image": RUNS_DIR
        / "quadremesher_small_8000"
        / "renders"
        / "quadremesher_result_three_quarter.png",
        "stats_path": ["result_stats"],
        "verdict": "10,391 faces；轮廓可读，但局部细节较稀。",
        "scene_note": "快速低模",
        "color": (0.42, 0.73, 0.95, 1.0),
    },
    {
        "id": "qr20k",
        "title": "04 QuadRemesher 20k",
        "subtitle": "当前全局最佳基线",
        "blend": RUNS_DIR / "quadremesher_small_20000_adaptive70" / "quadremesher_candidate.blend",
        "object": "Retopo_Merged_G9o.081_QRTEST",
        "report": RUNS_DIR / "quadremesher_small_20000_adaptive70" / "quadremesher_report.json",
        "gallery_image": RUNS_DIR
        / "quadremesher_small_20000_adaptive70"
        / "renders"
        / "quadremesher_result_three_quarter.png",
        "stats_path": ["result_stats"],
        "verdict": "25,380 faces；轮廓最稳，是后续分区/UV 的主候选。",
        "scene_note": "全局主基线",
        "color": (0.54, 0.83, 0.54, 1.0),
    },
    {
        "id": "sharp35",
        "title": "05 Sharp 35 + QR",
        "subtitle": "自动锐边引导测试",
        "blend": RUNS_DIR / "quadremesher_small_20000_sharp35_normals" / "quadremesher_candidate.blend",
        "object": "Retopo_Merged_G9o.081_QRTEST",
        "report": RUNS_DIR / "quadremesher_small_20000_sharp35_normals" / "quadremesher_report.json",
        "gallery_image": RUNS_DIR
        / "quadremesher_small_20000_sharp35_normals"
        / "renders"
        / "quadremesher_result_three_quarter.png",
        "stats_path": ["result_stats"],
        "verdict": "25,140 faces / 92 tris；引导有效接入，但拓扑质量未优于基线。",
        "scene_note": "锐边引导待改",
        "color": (0.74, 0.61, 0.92, 1.0),
    },
    {
        "id": "cleaned",
        "title": "06 Tiny Cleanup",
        "subtitle": "小碎片清理后",
        "blend": RUNS_DIR / "cleanup_small_tiny_components" / "cleaned_candidate.blend",
        "object": "Retopo_Merged_G9o.081_QRTEST",
        "report": RUNS_DIR / "cleanup_small_tiny_components" / "tiny_component_cleanup_report.json",
        "gallery_image": RUNS_DIR
        / "cleanup_small_tiny_components"
        / "renders"
        / "tiny_component_cleanup_three_quarter.png",
        "stats_path": ["after"],
        "verdict": "25,201 faces / 2 tris；清掉 11 个伪边界碎片，最适合给你试插件。",
        "scene_note": "推荐试用",
        "color": (0.34, 0.78, 0.68, 1.0),
    },
    {
        "id": "uv_baseline",
        "title": "07 UV Baseline",
        "subtitle": "机械展开基线",
        "blend": RUNS_DIR / "uv_01_unwrap_baseline_small_v2" / "uv_baseline_candidate.blend",
        "object": "Retopo_Merged_G9o.081_QRTEST",
        "report": RUNS_DIR / "uv_01_unwrap_baseline_small_v2" / "uv_unwrap_report.json",
        "gallery_image": RUNS_DIR
        / "uv_01_unwrap_baseline_small_v2"
        / "renders"
        / "uv_checker_three_quarter.png",
        "stats_path": ["after"],
        "verdict": "展开能跑通，但视觉分区失败；作为下一阶段反例。",
        "scene_note": "UV 反例",
        "color": (0.95, 0.48, 0.48, 1.0),
    },
]


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for datablock in (
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.images,
        bpy.data.curves,
        bpy.data.cameras,
        bpy.data.lights,
    ):
        for item in list(datablock):
            if item.users == 0:
                datablock.remove(item)


def ensure_collection(name: str) -> bpy.types.Collection:
    collection = bpy.data.collections.get(name)
    if collection is None:
        collection = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(collection)
    return collection


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def get_nested(data: dict, path: list):
    value = data
    for key in path:
        if isinstance(value, dict):
            value = value.get(key, {})
        elif isinstance(value, list) and isinstance(key, int) and key < len(value):
            value = value[key]
        else:
            return {}
    return value or {}


def make_material(name: str, color: tuple[float, float, float, float]) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = 0.62
        bsdf.inputs["Metallic"].default_value = 0.0
    mat.diffuse_color = color
    return mat


def mesh_world_bounds(obj: bpy.types.Object) -> tuple[Vector, Vector]:
    corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    min_v = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    max_v = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
    return min_v, max_v


def bake_transform_and_center_origin(obj: bpy.types.Object) -> None:
    bpy.context.view_layer.update()
    obj.data.transform(obj.matrix_world)
    obj.matrix_world = Matrix.Identity(4)
    coords = [vertex.co.copy() for vertex in obj.data.vertices]
    min_v = Vector((min(v.x for v in coords), min(v.y for v in coords), min(v.z for v in coords)))
    max_v = Vector((max(v.x for v in coords), max(v.y for v in coords), max(v.z for v in coords)))
    center = (min_v + max_v) * 0.5
    for vertex in obj.data.vertices:
        vertex.co -= center
    obj.location = center
    obj.data.update()
    bpy.context.view_layer.update()


def load_mesh_object(strategy: dict, collection: bpy.types.Collection) -> bpy.types.Object:
    blend = Path(strategy["blend"])
    wanted = strategy.get("object")
    if not blend.exists():
        raise FileNotFoundError(blend)

    before = set(bpy.data.objects)
    with bpy.data.libraries.load(str(blend), link=False) as (data_from, data_to):
        names = list(data_from.objects)
        if wanted in names:
            data_to.objects = [wanted]
        else:
            data_to.objects = names

    loaded = [obj for obj in bpy.data.objects if obj not in before and obj is not None]
    for obj in loaded:
        if obj.name not in collection.objects:
            collection.objects.link(obj)

    mesh_objects = [obj for obj in loaded if obj.type == "MESH"]
    if not mesh_objects:
        raise RuntimeError(f"No mesh object loaded from {blend}")

    if wanted:
        chosen = next((obj for obj in mesh_objects if obj.name == wanted or obj.name.startswith(wanted + ".")), None)
    else:
        chosen = None
    if chosen is None:
        chosen = max(mesh_objects, key=lambda obj: len(obj.data.polygons))

    for obj in loaded:
        if obj != chosen:
            bpy.data.objects.remove(obj, do_unlink=True)

    chosen.name = f"EXAMPLE_{strategy['id']}_{chosen.name}"
    chosen.data.name = f"{chosen.name}_mesh"
    bake_transform_and_center_origin(chosen)
    return chosen


def move_object_center_to(obj: bpy.types.Object, target: Vector) -> None:
    min_v, max_v = mesh_world_bounds(obj)
    center = (min_v + max_v) * 0.5
    obj.location += target - center


def add_label(body: str, location: Vector, size: float, collection: bpy.types.Collection) -> bpy.types.Object:
    curve = bpy.data.curves.new(f"Label_{body.splitlines()[0]}", type="FONT")
    curve.body = body
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = size
    curve.space_line = 0.9
    obj = bpy.data.objects.new(curve.name, curve)
    obj.location = location
    obj.rotation_euler = (math.radians(-90), 0.0, 0.0)
    collection.objects.link(obj)
    return obj


def look_at(obj: bpy.types.Object, target: Vector) -> None:
    direction = target - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def count_stats(obj: bpy.types.Object) -> dict:
    sides: dict[str, int] = {}
    for poly in obj.data.polygons:
        key = str(len(poly.vertices))
        sides[key] = sides.get(key, 0) + 1
    return {
        "vertices": len(obj.data.vertices),
        "edges": len(obj.data.edges),
        "faces": len(obj.data.polygons),
        "triangles": sides.get("3", 0),
        "quads": sides.get("4", 0),
        "ngons": sum(count for side, count in sides.items() if int(side) > 4),
        "polygon_sides": sides,
    }


def stat_line(stats: dict) -> str:
    faces = stats.get("faces", "?")
    quads = stats.get("quads", "?")
    tris = stats.get("triangles", "?")
    return f"{faces} faces | {quads} quads | {tris} tris"


def short_stat_line(stats: dict) -> str:
    faces = stats.get("faces", "?")
    quads = stats.get("quads", "?")
    tris = stats.get("triangles", "?")
    return f"F {faces} / Q {quads} / T {tris}"


def create_scene() -> dict:
    clear_scene()
    EXAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    collection = ensure_collection("Grace Strategy Comparison")

    materials = {
        item["id"]: make_material(f"MAT_{item['id']}", item["color"])
        for item in STRATEGIES
    }
    label_mat = make_material("MAT_label_dark", (0.06, 0.07, 0.08, 1.0))
    floor_mat = make_material("MAT_warm_gray_floor", (0.78, 0.79, 0.76, 1.0))

    placed = []
    spacing = 1.35
    start_x = -spacing * (len(STRATEGIES) - 1) * 0.5
    for index, strategy in enumerate(STRATEGIES):
        obj = load_mesh_object(strategy, collection)
        obj.data.materials.clear()
        obj.data.materials.append(materials[strategy["id"]])
        obj.rotation_euler = (0.0, math.radians(-90), 0.0)
        obj.scale = tuple(float(value) * PRESENTATION_SCALE for value in obj.scale)
        obj.show_wire = True
        obj.show_in_front = False
        obj["grace_strategy_id"] = strategy["id"]
        obj["grace_strategy_verdict"] = strategy["verdict"]
        obj["grace_source_blend"] = str(strategy["blend"])
        move_object_center_to(obj, Vector((start_x + index * spacing, 0.0, 0.0)))
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        placed.append((strategy, obj))
        obj.select_set(False)

    bpy.context.view_layer.update()

    global_min = Vector((999, 999, 999))
    global_max = Vector((-999, -999, -999))
    bounds = {}
    for strategy, obj in placed:
        min_v, max_v = mesh_world_bounds(obj)
        bounds[strategy["id"]] = (min_v, max_v)
        global_min.x = min(global_min.x, min_v.x)
        global_min.y = min(global_min.y, min_v.y)
        global_min.z = min(global_min.z, min_v.z)
        global_max.x = max(global_max.x, max_v.x)
        global_max.y = max(global_max.y, max_v.y)
        global_max.z = max(global_max.z, max_v.z)

    front_y = global_min.y - 0.28
    label_records = []
    for strategy, obj in placed:
        report = load_json(Path(strategy["report"]))
        report_stats = get_nested(report, strategy.get("stats_path", []))
        live_stats = count_stats(obj)
        stats = report_stats if report_stats else live_stats
        min_v, max_v = bounds[strategy["id"]]
        center_x = (min_v.x + max_v.x) * 0.5
        body = "\n".join(
            [
                strategy["title"],
                strategy["scene_note"],
            ]
        )
        label = add_label(body, Vector((center_x, front_y, global_max.z + 0.38)), 0.12, collection)
        label.data.materials.append(label_mat)
        label_records.append(
            {
                "id": strategy["id"],
                "title": strategy["title"],
                "subtitle": strategy["subtitle"],
                "object": obj.name,
                "stats": stats,
                "verdict": strategy["verdict"],
                "source_blend": str(strategy["blend"]),
                "gallery_image": str(strategy.get("gallery_image", "")),
            }
        )

    bpy.ops.mesh.primitive_plane_add(
        size=1,
        location=((global_min.x + global_max.x) * 0.5, 0.04, global_min.z - 0.035),
    )
    floor = bpy.context.object
    floor.name = "EXAMPLE_floor_scale_reference"
    floor.dimensions = (global_max.x - global_min.x + 1.0, global_max.y - global_min.y + 0.6, 1.0)
    floor.data.materials.append(floor_mat)
    floor.hide_render = True
    collection.objects.link(floor)
    try:
        bpy.context.scene.collection.objects.unlink(floor)
    except RuntimeError:
        pass

    light_data = bpy.data.lights.new("EXAMPLE_key_area", type="AREA")
    light_data.energy = 450
    light_data.size = 5.0
    light = bpy.data.objects.new("EXAMPLE_key_area", light_data)
    light.location = ((global_min.x + global_max.x) * 0.5, front_y - 2.2, global_max.z + 2.8)
    collection.objects.link(light)

    camera_data = bpy.data.cameras.new("EXAMPLE_overview_camera")
    camera = bpy.data.objects.new("EXAMPLE_overview_camera", camera_data)
    target = Vector(((global_min.x + global_max.x) * 0.5, 0.0, (global_min.z + global_max.z) * 0.5 + 0.25))
    camera.location = (target.x, front_y - 5.0, target.z)
    look_at(camera, target)
    width = global_max.x - global_min.x + 1.2
    height = (global_max.z - global_min.z) + 1.4
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = max(height, width / (3200 / 1600)) * 1.35
    collection.objects.link(camera)
    bpy.context.scene.camera = camera

    bpy.context.scene.render.engine = "BLENDER_WORKBENCH"
    if hasattr(bpy.context.scene, "display"):
        shading = bpy.context.scene.display.shading
        shading.light = "STUDIO"
        shading.color_type = "MATERIAL"
        shading.background_type = "VIEWPORT"
        shading.background_color = (1.0, 1.0, 1.0)
    bpy.context.scene.render.resolution_x = 3200
    bpy.context.scene.render.resolution_y = 1600
    bpy.context.scene.view_settings.view_transform = "Standard"
    bpy.context.scene.view_settings.look = "Medium High Contrast"
    bpy.context.scene.world.color = (1.0, 1.0, 1.0)

    for obj in bpy.context.scene.objects:
        obj.select_set(False)
    source_obj = next((obj for strategy, obj in placed if strategy["id"] == "source"), None)
    if source_obj:
        source_obj.select_set(True)
        bpy.context.view_layer.objects.active = source_obj

    blend_path = EXAMPLE_DIR / "GraceRetopo_StrategyComparison.blend"
    preview_path = EXAMPLE_DIR / "strategy_comparison_preview.png"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    bpy.context.scene.render.filepath = str(preview_path)
    bpy.ops.render.render(write_still=True)

    manifest = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "blend": str(blend_path),
        "preview": str(preview_path),
        "source_scene": str(SOURCE_BLEND),
        "addon_zip": str(next((PROJECT_ROOT / "dist").glob("grace_agent_retopo_*.zip"), "")),
        "strategies": label_records,
    }
    copy_support_files(manifest)
    (EXAMPLE_DIR / "strategy_comparison_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    write_readme(manifest)
    write_html(manifest)
    return manifest


def latest_file(path: Path, pattern: str) -> Path | None:
    files = sorted(path.glob(pattern), key=lambda item: item.stat().st_mtime, reverse=True)
    return files[0] if files else None


def latest_manual_guide_run() -> Path | None:
    root = RUNS_DIR / "manual_qr_guides_small"
    if not root.exists():
        return None
    runs = [
        item for item in root.iterdir()
        if item.is_dir() and (item / "manual_quadremesher_guides.blend").exists()
    ]
    runs.sort(key=lambda item: item.stat().st_mtime, reverse=True)
    return runs[0] if runs else None


def copy_support_files(manifest: dict) -> None:
    plugin_dir = EXAMPLE_DIR / "plugin"
    plugin_dir.mkdir(parents=True, exist_ok=True)
    latest_zip = latest_file(PROJECT_ROOT / "dist", "grace_agent_retopo_*.zip")
    if latest_zip:
        copied_zip = plugin_dir / latest_zip.name
        shutil.copy2(latest_zip, copied_zip)
        manifest["example_plugin_zip"] = str(copied_zip)
        manifest["addon_zip"] = str(copied_zip)

    addon_source = PROJECT_ROOT / "addon" / "grace_agent_retopo"
    addon_copy = plugin_dir / "grace_agent_retopo"
    if addon_source.exists():
        if addon_copy.exists():
            shutil.rmtree(addon_copy)
        shutil.copytree(
            addon_source,
            addon_copy,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        manifest["example_addon_source"] = str(addon_copy)

    guide_run = latest_manual_guide_run()
    if guide_run:
        guide_dir = EXAMPLE_DIR / "guides"
        guide_dir.mkdir(parents=True, exist_ok=True)
        files = {
            "guide_blend": guide_run / "manual_quadremesher_guides.blend",
            "guide_report": guide_run / "quadremesher_manual_guide_stage.json",
            "guide_preview": guide_run / "renders" / "manual_qr_guides_three_quarter.png",
        }
        copied = {}
        for key, source in files.items():
            if source.exists():
                target = guide_dir / source.name
                shutil.copy2(source, target)
                copied[key] = str(target)
        if copied:
            manifest["manual_guide_example"] = copied


def write_readme(manifest: dict) -> None:
    rows = []
    for item in manifest["strategies"]:
        stats = item["stats"]
        topology = stat_line(stats).replace("|", "/")
        rows.append(
            f"| {item['title']} | {item['subtitle']} | {topology} | {item['verdict']} |"
        )
    text = f"""# Grace Agent Retopo Strategy Comparison Example

这个范例工程用于快速上手插件，也用于肉眼比较不同自动重拓扑路线。

## 打开方式

1. 在 Blender 安装 `dist/grace_agent_retopo_0.1.0_20260525_094822.zip`。
2. 打开 `GraceRetopo_StrategyComparison.blend`。
3. 在 `View3D > Sidebar > Grace Retopo` 里使用 `Probe Meshes`、`Plan Retopo`、`Batch Retopo`、`Plan UV` 或 `Render UV Guides`。
4. 默认选中的 `01 Source` 是原始高密度测试物体；如果要试跑插件，先只选这一列，避免把对比结果也一起处理。

## 文件

- Blend: `{manifest['blend']}`
- Preview: `{manifest['preview']}`
- HTML: `{EXAMPLE_DIR / 'strategy_comparison.html'}`
- Manifest: `{EXAMPLE_DIR / 'strategy_comparison_manifest.json'}`
- Plugin zip: `{manifest.get('example_plugin_zip', manifest.get('addon_zip', ''))}`
- Plugin source copy: `{manifest.get('example_addon_source', '')}`
- Manual guide blend: `{(manifest.get('manual_guide_example') or {}).get('guide_blend', '')}`
- Manual guide report: `{(manifest.get('manual_guide_example') or {}).get('guide_report', '')}`
- Manual guide preview: `{(manifest.get('manual_guide_example') or {}).get('guide_preview', '')}`

## 横向策略对比

| Column | Meaning | Topology | Verdict |
| --- | --- | --- | --- |
{chr(10).join(rows)}

## 使用建议

- 这个示例目录已经包含插件安装包；先安装 `plugin/` 里的最新 zip。
- 如果想直接看人工引导阶段，打开 `guides/manual_quadremesher_guides.blend`。
- 先看 `06 Tiny Cleanup`：这是目前最适合继续做分区、锐边引导和 UV 实验的候选。
- `04 QuadRemesher 20k` 是当前全局自动重拓扑基线。
- `02 Voxel 30` 和 `07 UV Baseline` 故意保留为反例，用来提醒哪些路线会丢形或丢语义。
"""
    (EXAMPLE_DIR / "README.md").write_text(text, encoding="utf-8")


def write_html(manifest: dict) -> None:
    assets_dir = EXAMPLE_DIR / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    cards = []
    for item in manifest["strategies"]:
        stats = item["stats"]
        image_path = Path(item.get("gallery_image", ""))
        if image_path.exists():
            asset_name = f"{item['id']}_{image_path.name}"
            asset_path = assets_dir / asset_name
            shutil.copy2(image_path, asset_path)
            image_src = f"assets/{asset_name}"
        else:
            image_src = "strategy_comparison_preview.png"
        cards.append(
            f"""
      <article class="card">
        <h2>{html.escape(item['title'])}</h2>
        <p class="sub">{html.escape(item['subtitle'])}</p>
        <p class="metric">{html.escape(stat_line(stats))}</p>
        <p>{html.escape(item['verdict'])}</p>
        <img src="{html.escape(image_src)}" alt="{html.escape(item['title'])}">
      </article>"""
        )
    text = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Grace Agent Retopo Strategy Comparison</title>
  <style>
    :root {{
      color-scheme: light;
      font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
      background: #f3f1ec;
      color: #222;
    }}
    body {{
      margin: 0;
      padding: 32px;
    }}
    main {{
      max-width: 1800px;
      margin: 0 auto;
    }}
    h1 {{
      margin: 0 0 8px;
      font-size: 28px;
      font-weight: 700;
      letter-spacing: 0;
    }}
    .lead {{
      max-width: 920px;
      margin: 0 0 24px;
      color: #555;
      line-height: 1.7;
    }}
    .preview {{
      width: 100%;
      border: 1px solid #d6d1c8;
      background: white;
      display: block;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(7, minmax(180px, 1fr));
      gap: 12px;
      margin-top: 18px;
    }}
    .card {{
      background: white;
      border: 1px solid #d9d5ce;
      border-radius: 8px;
      padding: 14px;
      min-height: 150px;
    }}
    .card img {{
      width: 100%;
      display: block;
      margin-top: 12px;
      background: #f8f8f6;
      border: 1px solid #ece8df;
    }}
    .card h2 {{
      margin: 0 0 6px;
      font-size: 16px;
    }}
    .sub {{
      margin: 0 0 10px;
      color: #666;
      font-size: 13px;
    }}
    .metric {{
      margin: 0 0 10px;
      font-family: Consolas, monospace;
      font-size: 12px;
      color: #111;
    }}
    .card p:last-child {{
      margin-bottom: 0;
      line-height: 1.55;
      font-size: 13px;
    }}
    .paths {{
      margin-top: 24px;
      padding: 14px 16px;
      background: #fff;
      border: 1px solid #d9d5ce;
      border-radius: 8px;
      font-family: Consolas, monospace;
      font-size: 12px;
      line-height: 1.7;
      overflow-x: auto;
    }}
    .files {{
      margin-top: 18px;
      display: grid;
      grid-template-columns: repeat(3, minmax(220px, 1fr));
      gap: 12px;
    }}
    .file-box {{
      background: #fff;
      border: 1px solid #d9d5ce;
      border-radius: 8px;
      padding: 14px;
      line-height: 1.6;
    }}
    .file-box h2 {{
      margin: 0 0 8px;
      font-size: 15px;
    }}
    .file-box code {{
      font-size: 12px;
      word-break: break-all;
    }}
    .guide-preview {{
      width: 100%;
      margin-top: 18px;
      display: block;
      border: 1px solid #d9d5ce;
    }}
    @media (max-width: 1200px) {{
      .grid {{
        grid-template-columns: repeat(2, minmax(220px, 1fr));
      }}
      .files {{
        grid-template-columns: 1fr;
      }}
    }}
    @media (max-width: 700px) {{
      body {{
        padding: 18px;
      }}
      .grid {{
        grid-template-columns: 1fr;
      }}
    }}
  </style>
</head>
<body>
  <main>
    <h1>Grace Agent Retopo 策略对比范例工程</h1>
    <p class="lead">这个目录现在是自包含范例：`plugin/` 里有插件安装包和源码副本，`guides/` 里有已经生成好的 QuadRemesher 人工引导工程；下方每列是不同策略的结果对比。</p>
    <section class="files">
      <article class="file-box">
        <h2>插件</h2>
        <code>{html.escape(str(Path(manifest.get('example_plugin_zip', manifest.get('addon_zip', ''))).relative_to(EXAMPLE_DIR) if manifest.get('example_plugin_zip') else 'plugin/'))}</code>
      </article>
      <article class="file-box">
        <h2>引导工程</h2>
        <code>{html.escape(str(Path((manifest.get('manual_guide_example') or {}).get('guide_blend', '')).relative_to(EXAMPLE_DIR) if (manifest.get('manual_guide_example') or {}).get('guide_blend') else 'guides/'))}</code>
      </article>
      <article class="file-box">
        <h2>策略对比 Blend</h2>
        <code>{html.escape(Path(manifest['blend']).name)}</code>
      </article>
    </section>
    {guide_preview_html(manifest)}
    <section class="grid">
{''.join(cards)}
    </section>
    <img class="preview" src="strategy_comparison_preview.png" alt="Strategy comparison preview">
    <section class="paths">
      Blend: {html.escape(manifest['blend'])}<br>
      Preview: {html.escape(manifest['preview'])}<br>
      Manifest: {html.escape(str(EXAMPLE_DIR / 'strategy_comparison_manifest.json'))}
    </section>
  </main>
</body>
</html>
"""
    (EXAMPLE_DIR / "strategy_comparison.html").write_text(text, encoding="utf-8")


def guide_preview_html(manifest: dict) -> str:
    guide = manifest.get("manual_guide_example") or {}
    preview = guide.get("guide_preview")
    if not preview:
        return ""
    try:
        src = Path(preview).relative_to(EXAMPLE_DIR).as_posix()
    except ValueError:
        src = preview
    return f'<img class="guide-preview" src="{html.escape(src)}" alt="Manual QuadRemesher guide preview">'


if __name__ == "__main__":
    result = create_scene()
    print(json.dumps(result, indent=2, ensure_ascii=False))
