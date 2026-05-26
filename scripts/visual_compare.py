from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "addon"))

from grace_agent_retopo.qa_render import (  # noqa: E402
    VIEW_DIRECTIONS,
    _look_at,
    _world_bbox,
    ensure_camera,
    ensure_light,
)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-object", required=True)
    parser.add_argument("--candidate-object", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--basename", default="visual_compare")
    parser.add_argument("--resolution", type=int, default=1024)
    parser.add_argument("--diff-gain", type=float, default=4.0)
    parser.add_argument("--changed-threshold", type=float, default=0.04)
    return parser.parse_args(argv)


def ensure_material(name, color):
    material = bpy.data.materials.get(name)
    if material is None:
        material = bpy.data.materials.new(name)
    material.diffuse_color = color
    return material


def assign_single_material(obj, material):
    obj.data.materials.clear()
    obj.data.materials.append(material)
    for polygon in obj.data.polygons:
        polygon.material_index = 0


def set_mesh_visibility(visible_obj):
    old_state = {}
    for obj in bpy.data.objects:
        old_state[obj.name] = (obj.hide_viewport, obj.hide_render)
        if obj.type == "MESH":
            is_visible = obj.name == visible_obj.name
            obj.hide_viewport = not is_visible
            obj.hide_render = not is_visible
    return old_state


def restore_visibility(old_state):
    for obj in bpy.data.objects:
        if obj.name in old_state:
            obj.hide_viewport, obj.hide_render = old_state[obj.name]


def configure_scene(resolution):
    scene = bpy.context.scene
    scene.render.resolution_x = int(resolution)
    scene.render.resolution_y = int(resolution)
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except Exception:
        pass
    return scene


def render_object_view(obj, filepath):
    old_state = set_mesh_visibility(obj)
    try:
        bpy.context.scene.render.filepath = str(filepath)
        bpy.ops.render.render(write_still=True)
    finally:
        restore_visibility(old_state)


def image_pixels(path):
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        width, height = image.size
        pixels = list(image.pixels[:])
    finally:
        bpy.data.images.remove(image)
    return width, height, pixels


def compare_images(source_path, candidate_path, diff_path, diff_gain, changed_threshold):
    width, height, source = image_pixels(source_path)
    cand_width, cand_height, candidate = image_pixels(candidate_path)
    if (width, height) != (cand_width, cand_height):
        raise ValueError(f"Image size mismatch: {source_path} vs {candidate_path}")

    pixel_count = width * height
    diff_pixels = [0.0] * (pixel_count * 4)
    sum_abs = 0.0
    sum_sq = 0.0
    max_abs = 0.0
    changed = 0

    for index in range(pixel_count):
        base = index * 4
        dr = abs(source[base] - candidate[base])
        dg = abs(source[base + 1] - candidate[base + 1])
        db = abs(source[base + 2] - candidate[base + 2])
        mean = (dr + dg + db) / 3.0
        sum_abs += dr + dg + db
        sum_sq += dr * dr + dg * dg + db * db
        max_abs = max(max_abs, dr, dg, db)
        if mean >= changed_threshold:
            changed += 1
        heat = min(mean * diff_gain, 1.0)
        diff_pixels[base] = heat
        diff_pixels[base + 1] = heat * 0.12
        diff_pixels[base + 2] = heat * 0.02
        diff_pixels[base + 3] = 1.0

    diff_image = bpy.data.images.new(diff_path.stem, width=width, height=height, alpha=True, float_buffer=False)
    try:
        diff_image.pixels.foreach_set(diff_pixels)
        diff_image.filepath_raw = str(diff_path)
        diff_image.file_format = "PNG"
        diff_image.save()
    finally:
        bpy.data.images.remove(diff_image)

    channel_count = pixel_count * 3
    return {
        "mean_abs_rgb": round(sum_abs / channel_count, 6),
        "rms_rgb": round(math.sqrt(sum_sq / channel_count), 6),
        "max_abs_rgb": round(max_abs, 6),
        "changed_pixel_ratio": round(changed / pixel_count, 6),
    }


def main():
    args = parse_args()
    output_dir = Path(args.output_dir)
    source_dir = output_dir / "source"
    candidate_dir = output_dir / "candidate"
    diff_dir = output_dir / "diff"
    for directory in (source_dir, candidate_dir, diff_dir):
        directory.mkdir(parents=True, exist_ok=True)

    source = bpy.data.objects.get(args.source_object)
    candidate = bpy.data.objects.get(args.candidate_object)
    if source is None:
        raise ValueError(f"Source object not found: {args.source_object}")
    if candidate is None:
        raise ValueError(f"Candidate object not found: {args.candidate_object}")

    material = ensure_material("AGRT_QA_Neutral_Compare", (0.5, 0.5, 0.47, 1.0))
    assign_single_material(source, material)
    assign_single_material(candidate, material)

    scene = configure_scene(args.resolution)
    camera = ensure_camera()
    light = ensure_light()
    light.data.energy = 420
    light.data.size = 5
    center, radius = _world_bbox([source, candidate])

    source_renders = {}
    candidate_renders = {}
    diff_renders = {}
    metrics = {}

    for view_name, direction in VIEW_DIRECTIONS.items():
        direction = direction.normalized()
        camera.location = center + direction * (radius * 3.0)
        _look_at(camera, center)
        light.location = center + direction * (radius * 1.2)
        source_path = source_dir / f"{args.basename}_source_{view_name}.png"
        candidate_path = candidate_dir / f"{args.basename}_candidate_{view_name}.png"
        diff_path = diff_dir / f"{args.basename}_diff_{view_name}.png"
        render_object_view(source, source_path)
        render_object_view(candidate, candidate_path)
        metrics[view_name] = compare_images(
            source_path,
            candidate_path,
            diff_path,
            args.diff_gain,
            args.changed_threshold,
        )
        source_renders[view_name] = str(source_path)
        candidate_renders[view_name] = str(candidate_path)
        diff_renders[view_name] = str(diff_path)

    mean_abs = sum(item["mean_abs_rgb"] for item in metrics.values()) / max(len(metrics), 1)
    changed_ratio = sum(item["changed_pixel_ratio"] for item in metrics.values()) / max(len(metrics), 1)
    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "blender_version": bpy.app.version_string,
        "blend": bpy.data.filepath,
        "source_object": source.name,
        "candidate_object": candidate.name,
        "resolution": args.resolution,
        "diff_gain": args.diff_gain,
        "changed_threshold": args.changed_threshold,
        "source_renders": source_renders,
        "candidate_renders": candidate_renders,
        "diff_renders": diff_renders,
        "renders": diff_renders,
        "metrics": metrics,
        "summary": {
            "mean_abs_rgb": round(mean_abs, 6),
            "changed_pixel_ratio": round(changed_ratio, 6),
        },
    }
    report_path = output_dir / "visual_compare_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"ok": True, "output": str(report_path), "summary": report["summary"]}))


if __name__ == "__main__":
    main()
