from __future__ import annotations

import argparse
import html
import json
import math
import sys
import time
from datetime import datetime
from pathlib import Path

import addon_utils
import bpy


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ADDON_DIR = PROJECT_ROOT / "addon"


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--density-report", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--timeout", type=float, default=300.0)
    parser.add_argument("--render-resolution", type=int, default=720)
    parser.add_argument("--views", nargs="*", default=["three_quarter", "front", "side", "top"])
    parser.add_argument("--min-remesh-faces", type=int, default=1200)
    parser.add_argument("--max-objects", type=int, default=0)
    parser.add_argument("--max-run-minutes", type=float, default=0.0)
    parser.add_argument("--skip-objects", nargs="*", default=[])
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--no-render", action="store_true")
    return parser.parse_args(argv)


def resolve_project_path(value):
    path = Path(value)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path.resolve()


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


def safe_name(text):
    safe = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in str(text))
    return safe.strip("_") or "object"


def ensure_collection(name):
    collection = bpy.data.collections.get(name)
    if collection is None:
        collection = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(collection)
    return collection


def link_to_collection(obj, collection):
    if obj.name not in collection.objects:
        collection.objects.link(obj)


def select_active(obj):
    bpy.ops.object.mode_set(mode="OBJECT") if bpy.ops.object.mode_set.poll() else None
    bpy.ops.object.select_all(action="DESELECT")
    obj.hide_viewport = False
    obj.hide_render = False
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def unique_object_name(base):
    if base not in bpy.data.objects:
        return base
    index = 1
    while f"{base}.{index:03d}" in bpy.data.objects:
        index += 1
    return f"{base}.{index:03d}"


def materialize_evaluated_source(source, depsgraph, collection):
    evaluated = source.evaluated_get(depsgraph)
    mesh = bpy.data.meshes.new_from_object(evaluated, depsgraph=depsgraph)
    obj = bpy.data.objects.new(unique_object_name(f"AGRT_LOD_EVAL_{safe_name(source.name)}"), mesh)
    obj.matrix_world = source.matrix_world.copy()
    obj["agrt_lod_original_source"] = source.name
    obj["agrt_lod_stage"] = "evaluated_source"
    collection.objects.link(obj)
    return obj


def materialize_lod_source_reference(source, depsgraph, collection, source_level):
    if source.modifiers:
        obj = materialize_evaluated_source(source, depsgraph, collection)
        obj.name = unique_object_name(f"AGRT_LOD_{safe_name(source.name)}_{source_level}_SOURCE")
        obj.data.name = f"{obj.name}_mesh"
    else:
        mesh = source.data.copy()
        obj = source.copy()
        obj.data = mesh
        obj.name = unique_object_name(f"AGRT_LOD_{safe_name(source.name)}_{source_level}_SOURCE")
        obj.data.name = f"{obj.name}_mesh"
        obj.matrix_world = source.matrix_world.copy()
        collection.objects.link(obj)
    obj.hide_viewport = False
    obj.hide_render = False
    obj["agrt_lod_original_source"] = source.name
    obj["agrt_lod_level"] = source_level
    obj["agrt_lod_stage"] = "source_reference"
    return obj


def source_level_for_faces(faces):
    if faces >= 100_000:
        return "LOD0"
    if faces >= 25_000:
        return "LOD1"
    if faces >= 5_000:
        return "LOD2"
    if faces >= 1_200:
        return "LOD3"
    return "LOD4"


def targets_for_faces(faces):
    faces = int(faces)
    if faces >= 1_000_000:
        targets = {"LOD1": 160_000, "LOD2": 80_000, "LOD3": 40_000, "LOD4": 20_000}
    elif faces >= 500_000:
        targets = {"LOD1": 110_000, "LOD2": 55_000, "LOD3": 28_000, "LOD4": 14_000}
    elif faces >= 250_000:
        targets = {"LOD1": 75_000, "LOD2": 38_000, "LOD3": 19_000, "LOD4": 9_500}
    elif faces >= 100_000:
        targets = {"LOD1": 45_000, "LOD2": 22_000, "LOD3": 11_000, "LOD4": 5_500}
    elif faces >= 25_000:
        targets = {"LOD2": min(18_000, int(faces * 0.45)), "LOD3": min(9_000, int(faces * 0.25)), "LOD4": min(4_500, int(faces * 0.14))}
    elif faces >= 5_000:
        targets = {"LOD3": min(5_000, int(faces * 0.5)), "LOD4": min(2_500, int(faces * 0.25))}
    elif faces >= 1_200:
        targets = {"LOD4": max(250, int(faces * 0.5))}
    else:
        targets = {}
    return {level: max(120, int(target)) for level, target in targets.items() if target < faces * 0.9}


def queue_priority(item):
    faces = int(item["faces"])
    # Keep huge body-level meshes for later so the batch produces many finished assets first.
    if faces >= 1_000_000:
        bucket = 4
    elif faces >= 5_000:
        bucket = 1
    elif faces >= 1_200:
        bucket = 2
    else:
        bucket = 3
    return (bucket, -faces, item["name"])


def build_queue(density_report, skip_names):
    skip_names = set(skip_names)
    items = []
    for item in density_report["meshes"]:
        name = item["name"]
        if name in skip_names:
            continue
        faces = int(item["faces"])
        obj = bpy.data.objects.get(name)
        if obj is None or obj.type != "MESH":
            status = "missing_in_blend"
        elif faces < 1_200:
            status = "passthrough_low_poly"
        else:
            status = "queued"
        source_level = source_level_for_faces(faces)
        targets = targets_for_faces(faces)
        items.append(
            {
                "name": name,
                "faces": faces,
                "vertices": int(item.get("vertices") or 0),
                "source_level": source_level,
                "targets": targets,
                "queue_status": status,
                "collections": item.get("collections") or [],
                "risk": item.get("risk") or [],
            }
        )
    return sorted(items, key=queue_priority)


def load_state(path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")


def render_focus(obj, output_dir, basename, resolution, views):
    from grace_agent_retopo.qa_render import render_views

    return render_views([obj], output_dir, basename, views=views, resolution=resolution)


def relpath(html_path, path):
    try:
        return Path(path).resolve().relative_to(html_path.parent.resolve()).as_posix()
    except Exception:
        return str(path).replace("\\", "/")


def write_html(html_path, state):
    rows = []
    for item in state.get("objects", []):
        lod_bits = []
        for lod in item.get("lods", []):
            status = lod.get("status", "")
            cls = "ok" if status in {"ok", "source_reference", "source_passthrough"} else ("warn" if "failed" in status or "no_result" in status else "")
            stats = lod.get("stats") or {}
            render = ""
            renders = lod.get("renders") or {}
            if "three_quarter" in renders:
                render = f'<a href="{html.escape(relpath(html_path, renders["three_quarter"]))}">三角视图</a>'
            lod_bits.append(
                f"<div class=\"{cls}\"><code>{html.escape(lod.get('level', ''))}</code> "
                f"{html.escape(status)} | 面 {int(stats.get('faces') or 0):,} | 四边 {int(stats.get('quads') or 0):,} {render}</div>"
            )
        rows.append(
            "<tr>"
            f"<td>{html.escape(item.get('name', ''))}</td>"
            f"<td>{int(item.get('source_faces') or item.get('faces') or 0):,}</td>"
            f"<td>{html.escape(item.get('source_level', ''))}</td>"
            f"<td>{html.escape(item.get('status', ''))}</td>"
            f"<td>{''.join(lod_bits)}</td>"
            "</tr>"
        )

    page = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <title>GraceSwat 全量 LOD 批处理 QA</title>
  <style>
    body {{ margin: 0; background: #101418; color: #edf3f7; font-family: "Segoe UI", "Microsoft YaHei", Arial, sans-serif; }}
    main {{ max-width: 1480px; margin: 0 auto; padding: 28px; }}
    h1 {{ margin: 0 0 8px; }}
    p {{ color: #aab7c2; }}
    table {{ width: 100%; border-collapse: collapse; table-layout: fixed; font-size: 13px; }}
    th, td {{ border: 1px solid #35424d; padding: 8px; vertical-align: top; overflow-wrap: anywhere; }}
    th {{ background: #202a33; }}
    code {{ color: #d8ecff; }}
    a {{ color: #8fd4ff; }}
    .ok {{ color: #a5f3c2; }}
    .warn {{ color: #ffd38a; }}
  </style>
</head>
<body>
<main>
  <h1>GraceSwat 全量 LOD 批处理 QA</h1>
  <p>源文件：{html.escape(state.get('source_blend') or '')}</p>
  <p>状态：{html.escape(state.get('status') or '')}；完成/部分完成/跳过/失败：{state.get('full_done_count', 0)} / {state.get('partial_count', 0)} / {state.get('skip_count', 0)} / {state.get('fail_count', 0)}；总队列：{state.get('queue_count', 0)}</p>
  <p>输出 blend：{html.escape(state.get('output_blend') or '')}</p>
  <table>
    <thead><tr><th>部件</th><th>源面数</th><th>最高档</th><th>状态</th><th>LOD 明细</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>
</main>
</body>
</html>
"""
    html_path.write_text(page, encoding="utf-8")


def find_existing_processed(state):
    processed = set()
    for item in state.get("objects", []):
        if item.get("status") in {"done", "partial", "skipped", "failed", "missing"}:
            processed.add(item.get("name"))
    return processed


def cleanup_working_objects(working, evaluated_source):
    for obj in (working, evaluated_source):
        if obj is not None and obj.name in bpy.data.objects:
            bpy.data.objects.remove(obj, do_unlink=True)


def result_status(stats, target):
    if not stats or int(stats.get("faces") or 0) <= 0:
        return "failed_empty_mesh"
    faces = int(stats.get("faces") or 0)
    if faces > int(target) * 2.5:
        return "review_over_target"
    if int(stats.get("triangles") or 0) > int(stats.get("quads") or 0) * 0.35:
        return "review_triangles_high"
    return "ok"


def process_object(entry, output_dir, args, lod_collection):
    from grace_agent_retopo.mesh_analysis import mesh_stats
    from grace_agent_retopo.quadremesher_adapter import run_guided_quadremesher

    source = bpy.data.objects.get(entry["name"])
    if source is None or source.type != "MESH":
        return {"name": entry["name"], "status": "missing", "source_level": entry["source_level"], "source_faces": entry["faces"], "lods": []}

    depsgraph = bpy.context.evaluated_depsgraph_get()
    source_ref = None
    if entry["queue_status"] != "passthrough_low_poly" and entry["targets"]:
        source_ref = materialize_lod_source_reference(source, depsgraph, lod_collection, entry["source_level"])
        select_active(source_ref)
        stats_source = source_ref
    else:
        stats_source = source
    source_stats = mesh_stats(stats_source, detailed=True)
    object_dir = output_dir / safe_name(source.name)
    object_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "name": source.name,
        "status": "running",
        "source_level": entry["source_level"],
        "source_faces": source_stats["faces"],
        "source_stats": source_stats,
        "targets": entry["targets"],
        "risk": entry["risk"],
        "lods": [
            {
                "level": entry["source_level"],
                "status": "source_reference",
                "object": stats_source.name,
                "stats": source_stats,
            }
        ],
    }

    if entry["queue_status"] == "passthrough_low_poly" or not entry["targets"]:
        report["status"] = "skipped"
        report["lods"][0]["status"] = "source_passthrough"
        return report

    qr_source = source_ref or source
    report["preflight"] = ["materialize_source_reference_for_view_layer"]
    if source.modifiers:
        report["preflight"].append("materialize_evaluated_mesh_for_modifiers")

    current_qr_source = qr_source
    had_success = False
    had_failure = False
    for level in ("LOD1", "LOD2", "LOD3", "LOD4"):
        if level not in entry["targets"]:
            continue
        target = int(entry["targets"][level])
        lod_dir = object_dir / level
        working = None
        try:
            qr_report, working, result = run_guided_quadremesher(
                current_qr_source,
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
            had_failure = True
            report["lods"].append(
                {
                    "level": level,
                    "target_quads": target,
                    "status": f"failed: {type(exc).__name__}: {exc}",
                    "stats": {},
                }
            )
            cleanup_working_objects(working, None)
            continue

        if result is None:
            had_failure = True
            report["lods"].append(
                {
                    "level": level,
                    "target_quads": target,
                    "status": "failed: no_result",
                    "stats": {},
                    "qr_report_path": str(lod_dir / "guided_quadremesher_report.json"),
                }
            )
            cleanup_working_objects(working, None)
            continue

        result.name = unique_object_name(f"AGRT_LOD_{safe_name(source.name)}_{level}")
        result.data.name = f"{result.name}_mesh"
        result["agrt_lod_source"] = source.name
        result["agrt_lod_level"] = level
        result["agrt_lod_target_quads"] = target
        result["agrt_lod_source_faces"] = source_stats["faces"]
        link_to_collection(result, lod_collection)
        stats = mesh_stats(result, detailed=True)
        renders = {}
        if not args.no_render:
            renders = render_focus(
                result,
                object_dir / "renders" / level,
                f"{safe_name(source.name)}_{level}",
                args.render_resolution,
                args.views,
            )
        report["lods"].append(
            {
                "level": level,
                "target_quads": target,
                "object": result.name,
                "status": result_status(stats, target),
                "stats": stats,
                "qr_report_path": str(lod_dir / "guided_quadremesher_report.json"),
                "renders": renders,
            }
        )
        current_qr_source = result
        had_success = True
        if working is not None and working.name in bpy.data.objects:
            bpy.data.objects.remove(working, do_unlink=True)

    cleanup_working_objects(None, None)
    if had_success and had_failure:
        report["status"] = "partial"
    elif had_success:
        report["status"] = "done"
    else:
        report["status"] = "failed"
    return report


def update_counts(state):
    objects = state.get("objects", [])
    state["done_count"] = sum(1 for item in objects if item.get("status") in {"done", "partial"})
    state["full_done_count"] = sum(1 for item in objects if item.get("status") == "done")
    state["partial_count"] = sum(1 for item in objects if item.get("status") == "partial")
    state["skip_count"] = sum(1 for item in objects if item.get("status") == "skipped")
    state["fail_count"] = sum(1 for item in objects if item.get("status") == "failed")
    state["missing_count"] = sum(1 for item in objects if item.get("status") == "missing")
    return state


def main():
    args = parse_args()
    load_workspace_addon()

    density_path = resolve_project_path(args.density_report)
    output_dir = resolve_project_path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    state_path = output_dir / "lod_batch_state.json"
    html_path = output_dir / "lod_batch_qa.html"
    queue_path = output_dir / "lod_batch_queue.json"

    density_report = json.loads(density_path.read_text(encoding="utf-8"))
    queue = build_queue(density_report, args.skip_objects)
    if args.max_objects > 0:
        queue = queue[: args.max_objects]
    save_json(queue_path, {"created_at": datetime.now().isoformat(timespec="seconds"), "queue": queue})

    state = load_state(state_path) if args.resume else None
    if state is None:
        state = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "source_blend": bpy.data.filepath,
            "density_report": str(density_path),
            "queue_count": len(queue),
            "status": "planned" if args.plan_only else "running",
            "objects": [],
        }
    else:
        state["status"] = "running"
        state["queue_count"] = len(queue)

    update_counts(state)
    save_json(state_path, state)
    write_html(html_path, state)

    if args.plan_only:
        state["status"] = "planned"
        update_counts(state)
        save_json(state_path, state)
        write_html(html_path, state)
        print(f"LOD_BATCH_QUEUE={queue_path}")
        print(f"LOD_BATCH_STATE={state_path}")
        print(f"LOD_BATCH_HTML={html_path}")
        return

    processed = find_existing_processed(state) if args.resume else set()
    lod_collection = ensure_collection("AGRT_LOD_Batch_Results")
    start_time = time.monotonic()

    for index, entry in enumerate(queue, start=1):
        if entry["name"] in processed:
            continue
        if args.max_run_minutes > 0 and (time.monotonic() - start_time) / 60.0 >= args.max_run_minutes:
            state["status"] = "paused_time_limit"
            break

        print(f"LOD_BATCH_OBJECT {index}/{len(queue)} {entry['name']} faces={entry['faces']} targets={entry['targets']}")
        object_report = process_object(entry, output_dir, args, lod_collection)
        state["objects"].append(object_report)
        state["updated_at"] = datetime.now().isoformat(timespec="seconds")
        update_counts(state)
        save_json(state_path, state)
        write_html(html_path, state)
        if index % 8 == 0:
            bpy.ops.wm.save_as_mainfile(filepath=str(output_dir / "GraceSwat_LOD_Batch_in_progress.blend"))

    if state.get("status") == "running":
        state["status"] = "complete"
    output_blend = output_dir / "GraceSwat_LOD_Batch_Result.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(output_blend))
    state["output_blend"] = str(output_blend)
    state["updated_at"] = datetime.now().isoformat(timespec="seconds")
    update_counts(state)
    save_json(state_path, state)
    write_html(html_path, state)
    print(f"LOD_BATCH_STATE={state_path}")
    print(f"LOD_BATCH_HTML={html_path}")
    print(f"LOD_BATCH_BLEND={output_blend}")


if __name__ == "__main__":
    main()
