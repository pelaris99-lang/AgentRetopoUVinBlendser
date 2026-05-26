from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import addon_utils
import bpy


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ADDON_DIR = PROJECT_ROOT / "addon"

PILOT_TARGETS = {
    "Merged_G9o.081": {
        "label": "大片服装/布料外壳",
        "LOD1": 120_000,
        "LOD2": 60_000,
        "LOD3": 30_000,
        "LOD4": 15_000,
    },
    "Merged_G9o.080": {
        "label": "防弹衣主体",
        "LOD1": 90_000,
        "LOD2": 45_000,
        "LOD3": 22_000,
        "LOD4": 11_000,
    },
    "Merged_G9o.109": {
        "label": "小型硬表面快拔件",
        "LOD1": 60_000,
        "LOD2": 30_000,
        "LOD3": 15_000,
        "LOD4": 7_500,
    },
    "Merged_G9o.148": {
        "label": "背包主体",
        "LOD1": 70_000,
        "LOD2": 35_000,
        "LOD3": 17_000,
        "LOD4": 8_500,
    },
}


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--objects", nargs="*", default=list(PILOT_TARGETS))
    parser.add_argument("--timeout", type=float, default=360.0)
    parser.add_argument("--render-resolution", type=int, default=1000)
    return parser.parse_args(argv)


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


def ensure_collection(name):
    collection = bpy.data.collections.get(name)
    if collection is None:
        collection = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(collection)
    return collection


def link_to_collection(obj, collection):
    if obj.name not in collection.objects:
        collection.objects.link(obj)


def materialize_source_for_lod(source, collection):
    copy = source.copy()
    copy.data = source.data.copy()
    copy.name = f"AGRT_LOD_{source.name}_LOD0_SOURCE"
    copy.data.name = f"{copy.name}_mesh"
    copy.matrix_world = source.matrix_world.copy()
    copy.hide_viewport = False
    copy.hide_render = False
    bpy.context.scene.collection.objects.link(copy)
    link_to_collection(copy, collection)
    copy["agrt_lod_source"] = source.name
    copy["agrt_lod_level"] = "LOD0"
    return copy


def select_active(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.hide_viewport = False
    obj.hide_render = False
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def safe_name(text):
    return "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in text)


def render_focus(obj, output_dir, basename, resolution):
    from grace_agent_retopo.qa_render import render_views

    return render_views([obj], output_dir, basename, resolution=resolution)


def write_html(html_path, report):
    html_dir = html_path.parent

    def rel(path):
        try:
            return Path(path).resolve().relative_to(html_dir.resolve()).as_posix()
        except ValueError:
            return Path(path).as_posix()

    sections = []
    for item in report["objects"]:
        if "lods" not in item:
            sections.append(
                f"""
                <section class="panel">
                  <h2>{item.get('name', 'unknown')}</h2>
                  <p>状态：{item.get('status', 'unknown')}</p>
                </section>
                """
            )
            continue
        rows = []
        for lod in item["lods"]:
            renders = lod.get("renders") or {}
            imgs = []
            for view in ("three_quarter", "front", "side", "top"):
                if view in renders:
                    imgs.append(f"<img src=\"{rel(renders[view])}\" alt=\"{lod['level']} {view}\" />")
            rows.append(
                "<tr>"
                f"<td>{lod['level']}</td>"
                f"<td>{lod.get('target_quads', 'source')}</td>"
                f"<td>{int((lod.get('stats') or {}).get('faces') or 0):,}</td>"
                f"<td>{int((lod.get('stats') or {}).get('quads') or 0):,}</td>"
                f"<td>{int((lod.get('stats') or {}).get('triangles') or 0):,}</td>"
                f"<td>{lod.get('status')}</td>"
                f"<td><div class=\"thumbs\">{''.join(imgs)}</div></td>"
                "</tr>"
            )
        sections.append(
            f"""
            <section class="panel">
              <h2>{item['name']} <small>{item['label']}</small></h2>
              <p>源面数：{item['source_stats']['faces']:,}；源顶点：{item['source_stats']['vertices']:,}</p>
              <table>
                <thead><tr><th>LOD</th><th>目标</th><th>结果面</th><th>四边面</th><th>三角面</th><th>状态</th><th>多角度检查</th></tr></thead>
                <tbody>{''.join(rows)}</tbody>
              </table>
            </section>
            """
        )

    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>GraceSwat LOD Pilot QA</title>
  <style>
    body {{ margin: 0; background: #101418; color: #edf3f7; font-family: "Segoe UI", "Microsoft YaHei", Arial, sans-serif; }}
    main {{ max-width: 1440px; margin: 0 auto; padding: 28px; }}
    h1 {{ margin: 0 0 8px; }}
    h2 {{ margin: 0 0 8px; }}
    small {{ color: #aab7c2; font-weight: 400; }}
    p {{ color: #aab7c2; }}
    .panel {{ margin-top: 18px; padding: 18px; background: #182027; border: 1px solid #35424d; border-radius: 8px; }}
    table {{ width: 100%; border-collapse: collapse; table-layout: fixed; }}
    th, td {{ border: 1px solid #35424d; padding: 8px; vertical-align: top; color: #aab7c2; }}
    th {{ background: #202a33; color: #edf3f7; }}
    .thumbs {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; }}
    img {{ width: 100%; border-radius: 5px; border: 1px solid #35424d; display: block; }}
  </style>
</head>
<body>
<main>
  <h1>GraceSwat LOD Pilot QA</h1>
  <p>源文件：{report['source_blend']}</p>
  <p>输出 blend：{report.get('output_blend')}</p>
  {''.join(sections)}
</main>
</body>
</html>
"""
    html_path.write_text(html, encoding="utf-8")


def main():
    args = parse_args()
    load_workspace_addon()
    from grace_agent_retopo.mesh_analysis import mesh_stats
    from grace_agent_retopo.quadremesher_adapter import run_guided_quadremesher

    output_dir = Path(args.output_dir)
    if not output_dir.is_absolute():
        output_dir = PROJECT_ROOT / output_dir
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    lod_collection = ensure_collection("AGRT_LOD_Pilot_Results")

    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "source_blend": bpy.data.filepath,
        "objects": [],
    }

    for object_name in args.objects:
        original_source = bpy.data.objects.get(object_name)
        if original_source is None or original_source.type != "MESH":
            report["objects"].append({"name": object_name, "status": "missing"})
            continue
        targets = PILOT_TARGETS.get(object_name)
        if targets is None:
            continue

        source = materialize_source_for_lod(original_source, lod_collection)
        select_active(source)
        source_stats = mesh_stats(source, detailed=True)
        object_dir = output_dir / safe_name(object_name)
        renders_dir = object_dir / "renders"
        object_dir.mkdir(parents=True, exist_ok=True)
        object_report = {
            "name": object_name,
            "label": targets["label"],
            "source_stats": source_stats,
            "lods": [
                {
                    "level": "LOD0",
                    "target_quads": "source",
                    "object": source.name,
                    "stats": source_stats,
                    "status": "source_reference",
                    "renders": render_focus(source, renders_dir / "LOD0", f"{safe_name(object_name)}_LOD0", args.render_resolution),
                }
            ],
        }

        for level in ("LOD1", "LOD2", "LOD3", "LOD4"):
            target = int(targets[level])
            lod_dir = object_dir / level
            try:
                qr_report, working, result = run_guided_quadremesher(
                    source,
                    lod_dir,
                    target_count=target,
                    adaptive_size=55.0,
                    guide_angle_deg=38.0,
                    apply_curves=False,
                    use_materials=True,
                    use_normals=True,
                    autodetect_hard_edges=True,
                    timeout=args.timeout,
                )
            except Exception as exc:
                object_report["lods"].append(
                    {
                        "level": level,
                        "target_quads": target,
                        "status": f"failed: {type(exc).__name__}: {exc}",
                        "stats": {},
                    }
                )
                break

            if result is None:
                object_report["lods"].append(
                    {
                        "level": level,
                        "target_quads": target,
                        "status": "failed: no_result",
                        "stats": {},
                        "qr_report": qr_report,
                    }
                )
                break

            result.name = f"AGRT_LOD_{object_name}_{level}"
            result.data.name = f"{result.name}_mesh"
            result["agrt_lod_source"] = object_name
            result["agrt_lod_level"] = level
            result["agrt_lod_target_quads"] = target
            link_to_collection(result, lod_collection)
            result_stats = mesh_stats(result, detailed=True)
            status = "needs_visual_review"
            if result_stats["faces"] <= 0:
                status = "failed_empty_mesh"
            elif result_stats["triangles"] > result_stats["quads"] * 0.35:
                status = "review_triangles_high"
            object_report["lods"].append(
                {
                    "level": level,
                    "target_quads": target,
                    "object": result.name,
                    "stats": result_stats,
                    "status": status,
                    "qr_report_path": str(lod_dir / "guided_quadremesher_report.json"),
                    "renders": render_focus(result, renders_dir / level, f"{safe_name(object_name)}_{level}", args.render_resolution),
                }
            )

            if working is not None and working.name in bpy.data.objects:
                bpy.data.objects.remove(working, do_unlink=True)

        report["objects"].append(object_report)

    output_blend = output_dir / "GraceSwat_LOD_Pilot_Result.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(output_blend))
    report["output_blend"] = str(output_blend)
    report_path = output_dir / "lod_quadremesher_pilot_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    html_path = output_dir / "lod_quadremesher_pilot_report.html"
    write_html(html_path, report)
    print(f"LOD_PILOT_REPORT={report_path}")
    print(f"LOD_PILOT_HTML={html_path}")
    print(f"LOD_PILOT_BLEND={output_blend}")


if __name__ == "__main__":
    main()
