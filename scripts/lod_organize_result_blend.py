"""
Organize the generated GraceSwat LOD result blend into supervised collections.

Run with Blender in background, opening the source blend first:
blender --background input.blend --python scripts/lod_organize_result_blend.py -- --state ... --pilot-report ... --output-blend ... --output-html ...
"""

from __future__ import annotations

import argparse
import html
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import bpy


LOD_RE = re.compile(r"^AGRT_LOD_(?P<part>.+)_LOD(?P<level>[0-4])(?:_SOURCE)?$")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True)
    parser.add_argument("--pilot-report")
    parser.add_argument("--output-blend", required=True)
    parser.add_argument("--output-html", required=True)
    parser.add_argument("--output-json", required=True)
    parser.add_argument("--backup-blend")
    argv = []
    if "--" in __import__("sys").argv:
        argv = __import__("sys").argv[__import__("sys").argv.index("--") + 1 :]
    return parser.parse_args(argv)


def load_json(path: str | None) -> dict[str, Any]:
    if not path:
        return {}
    p = Path(path)
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def safe_name(value: str, limit: int = 72) -> str:
    cleaned = re.sub(r"[\\/:*?\"<>|]+", "_", value).strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 8] + "__trim"


def get_collection(name: str, parent: bpy.types.Collection | None = None) -> bpy.types.Collection:
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
    if parent is not None and coll.name not in {child.name for child in parent.children}:
        try:
            parent.children.link(coll)
        except RuntimeError:
            pass
    return coll


def link_object(coll: bpy.types.Collection, obj: bpy.types.Object) -> None:
    if obj.name not in {child.name for child in coll.objects}:
        try:
            coll.objects.link(obj)
        except RuntimeError:
            pass


def collect_collection_tree_names(root: bpy.types.Collection) -> set[str]:
    names = {root.name}
    for child in root.children:
        names.update(collect_collection_tree_names(child))
    return names


def unlink_object_from_all_except(obj: bpy.types.Object, keep_names: set[str]) -> None:
    for coll in list(obj.users_collection):
        if coll.name not in keep_names:
            try:
                coll.objects.unlink(obj)
            except RuntimeError:
                pass


def ensure_scene_root(root: bpy.types.Collection) -> None:
    scene_root = bpy.context.scene.collection
    if root.name not in {child.name for child in scene_root.children}:
        scene_root.children.link(root)
    for child in list(scene_root.children):
        if child.name != root.name:
            scene_root.children.unlink(child)


def collect_entries(batch_state: dict[str, Any], pilot_report: dict[str, Any]) -> dict[str, dict[str, Any]]:
    entries: dict[str, dict[str, Any]] = {}
    for item in batch_state.get("objects", []):
        if item.get("name"):
            item = dict(item)
            item["report_source"] = "batch_all"
            entries[item["name"]] = item

    for item in pilot_report.get("objects", []):
        name = item.get("name")
        if not name or name in entries:
            continue
        item = dict(item)
        item.setdefault("status", infer_status_from_lods(item.get("lods", [])))
        item["report_source"] = "pilot_merge"
        entries[name] = item

    return entries


def infer_status_from_lods(lods: list[dict[str, Any]]) -> str:
    levels = {lod.get("level"): lod for lod in lods if lod.get("object")}
    if "LOD4" in levels:
        return "done"
    if levels:
        return "partial"
    return "failed"


def object_level(obj_name: str, state_entry: dict[str, Any] | None = None) -> tuple[str, str]:
    match = LOD_RE.match(obj_name)
    if match:
        level = "LOD" + match.group("level")
        if obj_name.endswith("_SOURCE"):
            return "LOD0", "source_reference"
        return level, "remesh"
    if state_entry:
        for lod in state_entry.get("lods", []):
            if lod.get("object") == obj_name:
                return lod.get("level", "UNKNOWN"), lod.get("status", "state_object")
    return "UNKNOWN", "unknown"


def guess_part_from_object(obj_name: str, entries: dict[str, dict[str, Any]]) -> str | None:
    match = LOD_RE.match(obj_name)
    if match:
        return match.group("part")
    if obj_name in entries:
        return obj_name
    for part in entries:
        if obj_name == part or obj_name.startswith(part + "."):
            return part
    return None


def category_for(part: str) -> tuple[str, str]:
    if part.startswith("MH_UI_Handle_"):
        return "90_METAHUMAN_UI_CONTROLS", "MetaHuman 控制器 / UI handle"
    if part.startswith("MH_Face") or part.startswith("MH_Body") or part in {"Body", "GracePurebody", "手"}:
        return "01_BODY_FACE", "身体 / 头脸 / 手部"
    if re.search(r"衣服|裤|鞋|下半身|打底|手臂", part):
        return "02_CLOTHING_BODYWEAR", "服装 / 布料 / 鞋裤"
    if re.search(r"背心|护甲|护膝|腰带|臂架", part):
        return "03_ARMOR_BELT_RIG", "护甲 / 背心 / 腰带 / 支架"
    if re.search(r"包|挂包|背包|快拔|枪套|侧挂包", part):
        return "04_BAGS_HOLSTERS", "包具 / 快拔 / 枪套"
    if re.search(r"电子", part):
        return "05_ELECTRONICS", "电子设备"
    if part.startswith("Merged_G9o."):
        return "06_NUMBERED_MERGED_PARTS", "Merged_G9o 编号部件"
    return "99_UNCLASSIFIED_PARTS", "未分类部件"


def status_collection_name(status: str) -> str:
    return {
        "done": "01_OK_COMPLETE",
        "partial": "02_PARTIAL_NEEDS_REVIEW",
        "failed": "03_FAILED_MANUAL_FIX",
        "skipped": "04_LOW_POLY_PASSTHROUGH",
    }.get(status, "09_OTHER_STATUS")


def get_lod_objects(entry: dict[str, Any]) -> list[dict[str, Any]]:
    lods = []
    for lod in entry.get("lods", []):
        obj_name = lod.get("object")
        if not obj_name:
            continue
        lods.append(
            {
                "level": lod.get("level", "UNKNOWN"),
                "status": lod.get("status", ""),
                "object": obj_name,
                "target_quads": lod.get("target_quads", ""),
                "faces": ((lod.get("stats") or {}).get("faces")),
            }
        )
    return lods


def level_number(level: str) -> int:
    if isinstance(level, str) and level.startswith("LOD") and level[3:].isdigit():
        return int(level[3:])
    return -1


def choose_candidate(entry: dict[str, Any]) -> str | None:
    existing = []
    for lod in get_lod_objects(entry):
        if bpy.data.objects.get(lod["object"]):
            existing.append(lod)
    if not existing:
        return None
    existing.sort(key=lambda item: level_number(item["level"]))
    return existing[-1]["object"]


def hide_for_default_view(obj: bpy.types.Object, visible: bool) -> None:
    obj.hide_viewport = not visible
    obj.hide_render = not visible
    try:
        obj.hide_set(not visible)
    except Exception:
        pass


def add_readme(summary: dict[str, Any]) -> None:
    text = bpy.data.texts.get("GRACE_LOD_ORGANIZATION_README_CN")
    if text is None:
        text = bpy.data.texts.new("GRACE_LOD_ORGANIZATION_README_CN")
    text.clear()
    lines = [
        "GraceSwat LOD 整理说明",
        "",
        "这个文件是从全量 LOD 结果复制并重新整理出来的版本。",
        "原始整合文件没有被覆盖；备份路径和整理报告见下方。",
        "",
        "集合结构：",
        "00_CURRENT_VISIBLE_LOD_SET：每个部件当前最可用的候选网格，默认只显示这些。",
        "01_BY_PART_RELATIONSHIPS：按部件分组，保留每个源件和 LOD 链的关系。",
        "02_WORKING_SETS_BY_LEVEL：按 LOD0/1/2/3/4 档位分组。",
        "03_WORKING_SETS_BY_CATEGORY：按身体、服装、护甲、包具、电子设备等工作集分组。",
        "90_QA_SCENE_OBJECTS：相机、灯光和其它 QA 辅助对象。",
        "99_UNCLASSIFIED_OBJECTS：脚本无法可靠归属的对象。",
        "",
        "默认可见规则：",
        "每个部件只显示最高可用 LOD 候选。完整件通常是 LOD4；部分件显示已有最高档；失败件显示源参考。",
        "其它源网格和中间 LOD 都还在文件里，只是默认隐藏，方便手动展开检查。",
        "",
        f"整理时间：{summary.get('organized_at', '')}",
        f"输入文件：{summary.get('input_blend', '')}",
        f"输出文件：{summary.get('output_blend', '')}",
        f"备份文件：{summary.get('backup_blend', '')}",
        f"HTML 报告：{summary.get('output_html', '')}",
        "",
        "计数：",
        f"部件数：{summary.get('parts_total')}",
        f"完整：{summary.get('status_counts', {}).get('done', 0)}",
        f"部分完成：{summary.get('status_counts', {}).get('partial', 0)}",
        f"低模直通：{summary.get('status_counts', {}).get('skipped', 0)}",
        f"失败需手修：{summary.get('status_counts', {}).get('failed', 0)}",
        f"当前可见候选：{summary.get('visible_candidates')}",
    ]
    text.write("\n".join(lines))


def write_html(path: Path, summary: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    status_labels = {
        "done": "完整",
        "partial": "部分完成 / 待复查",
        "skipped": "低模直通",
        "failed": "失败 / 手动处理",
    }
    css = """
    body{font-family:"Microsoft YaHei",Arial,sans-serif;margin:0;background:#f6f7f8;color:#20242a}
    header{background:#111827;color:white;padding:28px 34px}
    h1{margin:0 0 8px;font-size:26px}
    main{padding:24px 34px}
    .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin:18px 0}
    .card{background:white;border:1px solid #dfe3e8;border-radius:6px;padding:14px}
    .num{font-size:26px;font-weight:700}
    table{width:100%;border-collapse:collapse;background:white;border:1px solid #dfe3e8}
    th,td{padding:8px 10px;border-bottom:1px solid #e8ebef;text-align:left;font-size:13px;vertical-align:top}
    th{background:#eef1f4;position:sticky;top:0}
    code{font-family:Consolas,monospace;background:#eef1f4;padding:1px 4px;border-radius:3px}
    .done{color:#116329}.partial{color:#8a5a00}.failed{color:#b42318}.skipped{color:#475467}
    """
    cards = [
        ("部件数", summary["parts_total"]),
        ("完整 LOD 链", summary["status_counts"].get("done", 0)),
        ("部分完成", summary["status_counts"].get("partial", 0)),
        ("低模直通", summary["status_counts"].get("skipped", 0)),
        ("失败需手修", summary["status_counts"].get("failed", 0)),
        ("默认可见候选", summary["visible_candidates"]),
        ("缺失引用", summary["missing_reference_count"]),
        ("未分类对象", summary["unclassified_objects"]),
    ]
    html_rows = []
    for row in rows:
        status = html.escape(row.get("status", ""))
        lods = "<br>".join(
            f"{html.escape(l['level'])}: <code>{html.escape(l['object'])}</code> ({html.escape(str(l.get('faces') or ''))})"
            for l in row.get("lods", [])
        )
        missing = "<br>".join(html.escape(x) for x in row.get("missing", []))
        html_rows.append(
            "<tr>"
            f"<td><code>{html.escape(row['part'])}</code></td>"
            f"<td class='{status}'>{html.escape(status_labels.get(status, status))}</td>"
            f"<td>{html.escape(row.get('category_label',''))}</td>"
            f"<td><code>{html.escape(str(row.get('candidate') or ''))}</code></td>"
            f"<td>{lods}</td>"
            f"<td>{missing}</td>"
            "</tr>"
        )
    body = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>GraceSwat LOD 整理报告</title>
<style>{css}</style>
</head>
<body>
<header>
<h1>GraceSwat LOD 整理报告</h1>
<div>整理时间：{html.escape(summary['organized_at'])}</div>
<div>输出 blend：<code>{html.escape(summary['output_blend'])}</code></div>
<div>备份 blend：<code>{html.escape(summary.get('backup_blend') or '')}</code></div>
</header>
<main>
<section class="grid">
{''.join(f"<div class='card'><div>{html.escape(k)}</div><div class='num'>{html.escape(str(v))}</div></div>" for k, v in cards)}
</section>
<section class="card">
<p>整理版没有删除网格数据。脚本只重建集合关系、写入自定义属性，并把默认视图改成“每个部件最高可用 LOD 候选”。源高模和中间档位仍可在 <code>01_BY_PART_RELATIONSHIPS</code> 或 <code>02_WORKING_SETS_BY_LEVEL</code> 中展开查看。</p>
</section>
<table>
<thead><tr><th>部件</th><th>状态</th><th>类别</th><th>默认候选</th><th>LOD 链</th><th>缺失引用</th></tr></thead>
<tbody>
{''.join(html_rows)}
</tbody>
</table>
</main>
</body>
</html>"""
    path.write_text(body, encoding="utf-8")


def main() -> None:
    args = parse_args()
    batch_state = load_json(args.state)
    pilot_report = load_json(args.pilot_report)
    entries = collect_entries(batch_state, pilot_report)

    root = get_collection("GRACE_LOD_ORGANIZED")
    current = get_collection("00_CURRENT_VISIBLE_LOD_SET", root)
    by_part_root = get_collection("01_BY_PART_RELATIONSHIPS", root)
    by_level_root = get_collection("02_WORKING_SETS_BY_LEVEL", root)
    by_category_root = get_collection("03_WORKING_SETS_BY_CATEGORY", root)
    qa_root = get_collection("90_QA_SCENE_OBJECTS", root)
    unclassified_root = get_collection("99_UNCLASSIFIED_OBJECTS", root)

    status_roots = {
        key: get_collection(status_collection_name(key), by_part_root)
        for key in ("done", "partial", "failed", "skipped")
    }
    status_roots["other"] = get_collection("09_OTHER_STATUS", by_part_root)

    level_colls = {
        "LOD0": get_collection("LOD0_SOURCE_REFERENCE", by_level_root),
        "LOD1": get_collection("LOD1_HIGH", by_level_root),
        "LOD2": get_collection("LOD2_MEDIUM", by_level_root),
        "LOD3": get_collection("LOD3_LOW", by_level_root),
        "LOD4": get_collection("LOD4_FINAL_OR_PASSTHROUGH", by_level_root),
        "UNKNOWN": get_collection("UNKNOWN_LEVEL", by_level_root),
    }
    category_colls: dict[str, bpy.types.Collection] = {}

    candidate_names = set()
    rows: list[dict[str, Any]] = []
    missing_references: list[tuple[str, str]] = []

    for index, (part, entry) in enumerate(sorted(entries.items()), 1):
        status = entry.get("status") or infer_status_from_lods(entry.get("lods", []))
        status_root = status_roots.get(status, status_roots["other"])
        part_coll_name = f"{index:03d}_{safe_name(part, 52)}"
        part_coll = get_collection(part_coll_name, status_root)
        category_key, category_label = category_for(part)
        category_coll = category_colls.get(category_key)
        if category_coll is None:
            category_coll = get_collection(f"{category_key}__{category_label}", by_category_root)
            category_colls[category_key] = category_coll

        lod_rows = get_lod_objects(entry)
        candidate = choose_candidate(entry)
        if candidate:
            candidate_names.add(candidate)

        row_missing = []
        for lod in lod_rows:
            obj = bpy.data.objects.get(lod["object"])
            if obj is None:
                row_missing.append(lod["object"])
                missing_references.append((part, lod["object"]))
                continue
            link_object(part_coll, obj)
            level_coll = level_colls.get(lod["level"], level_colls["UNKNOWN"])
            link_object(level_coll, obj)
            link_object(category_coll, obj)
            obj["grace_lod_part"] = part
            obj["grace_lod_level"] = lod["level"]
            obj["grace_lod_status"] = lod["status"]
            obj["grace_lod_chain_status"] = status
            if lod.get("target_quads") != "":
                obj["grace_target_quads"] = str(lod.get("target_quads"))
            if lod.get("faces") is not None:
                obj["grace_faces"] = int(lod["faces"])

        rows.append(
            {
                "part": part,
                "status": status,
                "category": category_key,
                "category_label": category_label,
                "candidate": candidate,
                "lods": lod_rows,
                "missing": row_missing,
            }
        )

    known_part_objects = set()
    for entry in entries.values():
        for lod in get_lod_objects(entry):
            known_part_objects.add(lod["object"])

    for obj in bpy.data.objects:
        if obj.name in known_part_objects:
            continue
        part = guess_part_from_object(obj.name, entries)
        if part:
            category_key, category_label = category_for(part)
            category_coll = category_colls.get(category_key)
            if category_coll is None:
                category_coll = get_collection(f"{category_key}__{category_label}", by_category_root)
                category_colls[category_key] = category_coll
            link_object(category_coll, obj)
            level, role = object_level(obj.name, entries.get(part))
            link_object(level_colls.get(level, level_colls["UNKNOWN"]), obj)
            obj["grace_lod_part"] = part
            obj["grace_lod_level"] = level
            obj["grace_lod_status"] = role
        elif obj.type in {"CAMERA", "LIGHT"}:
            link_object(qa_root, obj)
        else:
            link_object(unclassified_root, obj)

    for obj_name in candidate_names:
        obj = bpy.data.objects.get(obj_name)
        if obj:
            link_object(current, obj)
            obj["grace_current_visible_lod_candidate"] = True

    for obj in bpy.data.objects:
        is_candidate = obj.name in candidate_names
        if obj.type in {"MESH", "CURVE", "SURFACE", "FONT", "META"}:
            hide_for_default_view(obj, is_candidate)
        elif obj.type in {"CAMERA", "LIGHT"}:
            hide_for_default_view(obj, True)

    ensure_scene_root(root)
    organized_collection_names = collect_collection_tree_names(root)
    for obj in bpy.data.objects:
        unlink_object_from_all_except(obj, organized_collection_names)

    # Drop now-unlinked empty legacy collection containers from the saved file.
    for coll in list(bpy.data.collections):
        if coll.name not in organized_collection_names and not coll.users:
            bpy.data.collections.remove(coll)

    status_counts = Counter((entry.get("status") or infer_status_from_lods(entry.get("lods", []))) for entry in entries.values())
    type_counts = Counter(obj.type for obj in bpy.data.objects)
    visible_candidates = sum(1 for name in candidate_names if bpy.data.objects.get(name))
    unclassified_count = len(unclassified_root.objects)

    output_blend = Path(args.output_blend)
    output_html = Path(args.output_html)
    output_json = Path(args.output_json)
    output_blend.parent.mkdir(parents=True, exist_ok=True)
    summary = {
        "organized_at": datetime.now().isoformat(timespec="seconds"),
        "input_blend": bpy.data.filepath,
        "backup_blend": args.backup_blend or "",
        "output_blend": str(output_blend),
        "output_html": str(output_html),
        "parts_total": len(entries),
        "status_counts": dict(status_counts),
        "visible_candidates": visible_candidates,
        "missing_reference_count": len(missing_references),
        "missing_references": missing_references,
        "object_type_counts": dict(type_counts),
        "unclassified_objects": unclassified_count,
        "current_visible_candidate_names": sorted(candidate_names),
    }
    add_readme(summary)
    write_html(output_html, summary, rows)
    output_json.write_text(json.dumps({"summary": summary, "parts": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(output_blend))
    print("GRACE_LOD_ORGANIZE_SUMMARY", json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
