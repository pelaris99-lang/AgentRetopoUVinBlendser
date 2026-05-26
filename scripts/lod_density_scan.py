from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import bpy
from mathutils import Vector


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--include-hidden", action="store_true")
    return parser.parse_args(argv)


def world_bbox(obj):
    points = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    if not points:
        zero = Vector((0, 0, 0))
        return zero, zero, zero, 0.0, 0.0
    min_v = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    max_v = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    dims = max_v - min_v
    diagonal = dims.length
    volume = max(dims.x * dims.y * dims.z, 0.0)
    return min_v, max_v, dims, diagonal, volume


def evaluated_stats(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        world = obj.matrix_world
        area = 0.0
        for tri in mesh.loop_triangles:
            verts = [world @ mesh.vertices[index].co for index in tri.vertices]
            area += ((verts[1] - verts[0]).cross(verts[2] - verts[0])).length * 0.5
        return {
            "vertices": len(mesh.vertices),
            "edges": len(mesh.edges),
            "faces": len(mesh.polygons),
            "triangles": len(mesh.loop_triangles),
            "surface_area": float(area),
        }
    finally:
        evaluated.to_mesh_clear()


def classify_lod_targets(item):
    faces = item["faces"]
    area = max(item["surface_area"], 0.000001)
    tri_density = item["triangles"] / area
    diag = max(item["bbox_diagonal"], 0.000001)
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
    if tri_density > 150_000:
        risk.append("high_spatial_density")
    if item["bbox_volume"] <= 0.000001:
        risk.append("flat_or_tiny_bbox")
    if item["has_shape_keys"]:
        risk.append("shape_keys")
    if item["modifier_count"] > 0:
        risk.append("modifiers")

    return {
        "lod_targets": {
            "LOD0": targets[0],
            "LOD1": targets[1],
            "LOD2": targets[2],
            "LOD3": targets[3],
            "LOD4": targets[4],
        },
        "recommended_start_lod": f"LOD{active_start}",
        "tri_density_per_area": round(float(tri_density), 4),
        "risk": risk,
    }


def collection_names(obj):
    return sorted(collection.name for collection in obj.users_collection)


def main():
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    meshes = []
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        if not args.include_hidden and (obj.hide_viewport or obj.hide_get()):
            continue
        if len(obj.data.polygons) == 0:
            continue
        min_v, max_v, dims, diagonal, volume = world_bbox(obj)
        stats = evaluated_stats(obj, depsgraph)
        item = {
            "name": obj.name,
            "data_name": obj.data.name,
            "collections": collection_names(obj),
            "visible": not (obj.hide_viewport or obj.hide_get()),
            "selected": obj.select_get(),
            "has_shape_keys": obj.data.shape_keys is not None,
            "modifier_count": len(obj.modifiers),
            "material_slots": [slot.material.name if slot.material else "" for slot in obj.material_slots],
            "bbox_min": [round(float(v), 6) for v in min_v],
            "bbox_max": [round(float(v), 6) for v in max_v],
            "bbox_dimensions": [round(float(v), 6) for v in dims],
            "bbox_diagonal": float(diagonal),
            "bbox_volume": float(volume),
            **stats,
        }
        item.update(classify_lod_targets(item))
        meshes.append(item)

    meshes.sort(key=lambda item: (item["tri_density_per_area"], item["faces"]), reverse=True)
    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "blend": bpy.data.filepath,
        "mesh_count": len(meshes),
        "total_faces": sum(item["faces"] for item in meshes),
        "total_vertices": sum(item["vertices"] for item in meshes),
        "meshes": meshes,
    }
    json_path = output_dir / "lod_density_scan.json"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    rows = []
    for item in meshes[:80]:
        targets = item["lod_targets"]
        rows.append(
            "<tr>"
            f"<td>{item['name']}</td>"
            f"<td>{item['faces']:,}</td>"
            f"<td>{item['vertices']:,}</td>"
            f"<td>{item['tri_density_per_area']}</td>"
            f"<td>{item['bbox_dimensions']}</td>"
            f"<td>{item['recommended_start_lod']}</td>"
            f"<td>{targets['LOD0']:,} / {targets['LOD1']:,} / {targets['LOD2']:,} / {targets['LOD3']:,} / {targets['LOD4']:,}</td>"
            f"<td>{', '.join(item['risk'])}</td>"
            "</tr>"
        )
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <title>GraceSwat LOD 密度扫描</title>
  <style>
    body {{ margin: 0; background: #101418; color: #edf3f7; font-family: "Segoe UI", "Microsoft YaHei", Arial, sans-serif; }}
    main {{ max-width: 1440px; margin: 0 auto; padding: 28px; }}
    h1 {{ margin: 0 0 8px; }}
    p {{ color: #aab7c2; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ border: 1px solid #35424d; padding: 8px; vertical-align: top; }}
    th {{ background: #202a33; }}
  </style>
</head>
<body>
<main>
  <h1>GraceSwat LOD 密度扫描</h1>
  <p>源文件：{bpy.data.filepath}</p>
  <p>Mesh 数：{len(meshes)}；总面数：{report['total_faces']:,}；总顶点：{report['total_vertices']:,}</p>
  <table>
    <thead><tr><th>部件</th><th>面</th><th>顶点</th><th>空间密度</th><th>尺寸</th><th>起始 LOD</th><th>目标 LOD0-4</th><th>风险</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>
</main>
</body>
</html>
"""
    html_path = output_dir / "lod_density_scan.html"
    html_path.write_text(html, encoding="utf-8")
    print(f"LOD_DENSITY_SCAN={json_path}")
    print(f"LOD_DENSITY_HTML={html_path}")


if __name__ == "__main__":
    main()
