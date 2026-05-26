from __future__ import annotations

from pathlib import Path

import bpy
from mathutils import Vector


VIEW_DIRECTIONS = {
    "front": Vector((0, -1, 0.15)),
    "side": Vector((1, 0, 0.15)),
    "top": Vector((0, 0, 1)),
    "three_quarter": Vector((0.8, -0.8, 0.45)),
}


def _world_bbox(objects):
    points = []
    for obj in objects:
        points.extend(obj.matrix_world @ Vector(corner) for corner in obj.bound_box)
    if not points:
        return Vector((0, 0, 0)), 1.0
    min_v = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    max_v = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    center = (min_v + max_v) * 0.5
    radius = max((p - center).length for p in points) or 1.0
    return center, radius


def _look_at(camera, target):
    direction = target - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def ensure_camera(name="AGRT_QA_Camera"):
    camera = bpy.data.objects.get(name)
    if camera is None:
        camera_data = bpy.data.cameras.new(name)
        camera = bpy.data.objects.new(name, camera_data)
        bpy.context.scene.collection.objects.link(camera)
    bpy.context.scene.camera = camera
    camera.data.lens = 70
    return camera


def ensure_light(name="AGRT_QA_Key"):
    light = bpy.data.objects.get(name)
    if light is None:
        light_data = bpy.data.lights.new(name, "AREA")
        light = bpy.data.objects.new(name, light_data)
        bpy.context.scene.collection.objects.link(light)
    light.data.energy = 650
    light.data.size = 4
    return light


def _capture_visibility():
    return {obj.name: (obj.hide_viewport, obj.hide_render) for obj in bpy.data.objects}


def _restore_visibility(state):
    for obj in bpy.data.objects:
        if obj.name in state:
            obj.hide_viewport, obj.hide_render = state[obj.name]


def _is_render_subject(obj):
    return obj.type in {"MESH", "CURVE", "SURFACE", "META", "FONT"}


def _isolate_objects(objects):
    allowed = {obj.name for obj in objects}
    state = _capture_visibility()
    for obj in bpy.data.objects:
        if _is_render_subject(obj):
            visible = obj.name in allowed
            obj.hide_viewport = not visible
            obj.hide_render = not visible
    return state


def render_views(objects, output_dir, basename, views=None, resolution=1280):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    views = views or list(VIEW_DIRECTIONS)
    objects = list(objects)
    center, radius = _world_bbox(objects)

    scene = bpy.context.scene
    scene.render.resolution_x = int(resolution)
    scene.render.resolution_y = int(resolution)
    scene.render.film_transparent = False
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except Exception:
        pass

    camera = ensure_camera()
    light = ensure_light()
    paths = {}
    visibility = _isolate_objects(objects)

    try:
        for view_name in views:
            direction = VIEW_DIRECTIONS.get(view_name, VIEW_DIRECTIONS["three_quarter"]).normalized()
            camera.location = center + direction * (radius * 3.0)
            _look_at(camera, center)
            light.location = center + Vector((radius * 1.5, -radius * 2.0, radius * 2.5))
            filepath = output_dir / f"{basename}_{view_name}.png"
            scene.render.filepath = str(filepath)
            bpy.ops.render.render(write_still=True)
            paths[view_name] = str(filepath)
    finally:
        _restore_visibility(visibility)

    return paths
