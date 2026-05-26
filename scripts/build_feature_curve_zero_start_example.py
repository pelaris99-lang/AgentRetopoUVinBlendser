from __future__ import annotations

import sys
from pathlib import Path

import bpy
from mathutils import Vector


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_BLEND = PROJECT_ROOT / "runs" / "quadremesher_small_20000_adaptive70" / "quadremesher_candidate.blend"
EXAMPLE_DIR = PROJECT_ROOT / "examples" / "feature_curve_lab"
OUTPUT_BLEND = EXAMPLE_DIR / "GraceRetopo_从零开始练习.blend"


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for datablocks in (
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.curves,
        bpy.data.cameras,
        bpy.data.lights,
        bpy.data.fonts,
    ):
        for item in list(datablocks):
            if item.users == 0:
                datablocks.remove(item)


def append_objects(names: list[str]) -> list[bpy.types.Object]:
    before = set(bpy.data.objects)
    with bpy.data.libraries.load(str(SOURCE_BLEND), link=False) as (data_from, data_to):
        available = set(data_from.objects)
        missing = [name for name in names if name not in available]
        if missing:
            raise RuntimeError(f"Missing objects in source blend: {missing}")
        data_to.objects = names
    loaded = [obj for obj in bpy.data.objects if obj not in before and obj is not None]
    for obj in loaded:
        if obj.name not in bpy.context.scene.collection.objects:
            bpy.context.scene.collection.objects.link(obj)
    return loaded


def make_material(name: str, color: tuple[float, float, float, float]) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = 0.58
    return material


def world_bounds(objects: list[bpy.types.Object]) -> tuple[Vector, float]:
    points = []
    for obj in objects:
        points.extend(obj.matrix_world @ Vector(corner) for corner in obj.bound_box)
    center = sum(points, points[0] * 0.0) / len(points)
    radius = max((point - center).length for point in points)
    return center, radius


def add_camera_and_light(objects: list[bpy.types.Object]) -> None:
    center, radius = world_bounds(objects)
    camera_data = bpy.data.cameras.new("说明视角_Camera")
    camera = bpy.data.objects.new("说明视角_Camera", camera_data)
    bpy.context.scene.collection.objects.link(camera)
    camera.location = center + Vector((radius * 1.2, -radius * 1.6, radius * 0.8))
    direction = center - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = 55
    bpy.context.scene.camera = camera

    light_data = bpy.data.lights.new("说明光源_Key", "AREA")
    light = bpy.data.objects.new("说明光源_Key", light_data)
    bpy.context.scene.collection.objects.link(light)
    light.location = center + Vector((radius, -radius, radius * 1.8))
    light.data.energy = 550
    light.data.size = max(radius * 0.8, 1.0)


def add_instruction_text() -> None:
    font_curve = bpy.data.curves.new("从零开始说明", type="FONT")
    font_curve.body = (
        "从零开始练习\n"
        "1. 保持两个网格都被选中，高模为活动对象。\n"
        "2. 右侧 N 面板 -> Grace Retopo。\n"
        "3. 点 1 采样点云，只看红/蓝/绿点。\n"
        "4. 点 2 生成候选线，再点 3 找到引导头。\n"
        "5. 移动橙色头后，可点 Pin 橙色头为下一点。\n"
        "6. 点 4 增长一段；后悔点 撤回上一段。\n"
        "7. 够用后点 结束当前线 或 闭合当前线，再执行 QR。"
    )
    font_curve.align_x = "LEFT"
    font_curve.align_y = "TOP"
    font_curve.size = 0.055
    obj = bpy.data.objects.new("操作说明_从这里开始", font_curve)
    obj.location = (-0.42, -0.72, 1.68)
    bpy.context.scene.collection.objects.link(obj)


def main() -> None:
    clear_scene()
    objects = append_objects(["Merged_G9o.081", "Retopo_Merged_G9o.081_QRTEST"])
    source = next(obj for obj in objects if obj.name == "Merged_G9o.081")
    low = next(obj for obj in objects if obj.name == "Retopo_Merged_G9o.081_QRTEST")

    source.name = "高模源网格_Merged_G9o.081"
    low.name = "低频QR参考_Retopo_Merged_G9o.081_QRTEST"
    source["grace_zero_start_role"] = "高模源网格：活动对象，用来采样高频细节"
    low["grace_zero_start_role"] = "低频QR参考：同时选中，用来采样稳定大结构"

    source_mat = make_material("高模源网格_白色", (0.92, 0.92, 0.9, 1.0))
    low_mat = make_material("低频QR参考_蓝色线框", (0.18, 0.46, 1.0, 0.42))
    source.data.materials.clear()
    source.data.materials.append(source_mat)
    low.data.materials.clear()
    low.data.materials.append(low_mat)
    low.display_type = "WIRE"
    low.show_wire = True
    low.show_in_front = True
    low.hide_render = True

    add_camera_and_light([source, low])
    add_instruction_text()

    bpy.ops.object.select_all(action="DESELECT")
    source.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = source

    addon_dir = PROJECT_ROOT / "addon"
    sys.path.insert(0, str(addon_dir))
    try:
        import grace_agent_retopo

        if not hasattr(bpy.types, "GRACE_AGENT_RETOPO_PT_panel"):
            grace_agent_retopo.register()
        settings = bpy.context.scene.grace_agent_retopo
        settings.output_dir = str(EXAMPLE_DIR / "agent_retopo_runs")
        settings.selected_only = True
        settings.render_qa = True
        settings.feature_high_angle = 35.0
        settings.feature_low_angle = 42.0
        settings.feature_radius_percent = 1.8
        settings.feature_growth_radius_percent = 3.0
        settings.feature_growth_steps = 5
    except Exception as exc:
        print(f"Could not preconfigure add-on settings: {exc}")

    OUTPUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_BLEND))
    print(f"Saved zero-start example: {OUTPUT_BLEND}")


if __name__ == "__main__":
    main()
