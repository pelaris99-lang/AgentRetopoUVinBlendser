from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import bpy


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot-blend", required=True)
    parser.add_argument("--pilot-report", required=True)
    parser.add_argument("--output-blend", required=True)
    parser.add_argument("--objects", nargs="*", default=["Merged_G9o.081", "Merged_G9o.080", "Merged_G9o.109"])
    return parser.parse_args(argv)


def resolve_project_path(value):
    path = Path(value)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path.resolve()


def ensure_collection(name):
    collection = bpy.data.collections.get(name)
    if collection is None:
        collection = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(collection)
    return collection


def main():
    args = parse_args()
    pilot_blend = resolve_project_path(args.pilot_blend)
    pilot_report = json.loads(resolve_project_path(args.pilot_report).read_text(encoding="utf-8"))
    output_blend = resolve_project_path(args.output_blend)
    names = []
    wanted = set(args.objects)
    for item in pilot_report.get("objects", []):
        if item.get("name") not in wanted:
            continue
        for lod in item.get("lods", []):
            object_name = lod.get("object")
            if object_name:
                names.append(object_name)

    collection = ensure_collection("AGRT_LOD_Pilot_Merged")
    appended = []
    with bpy.data.libraries.load(str(pilot_blend), link=False) as (data_from, data_to):
        data_to.objects = [name for name in names if name in data_from.objects and name not in bpy.data.objects]

    for obj in data_to.objects:
        if obj is None:
            continue
        collection.objects.link(obj)
        obj["agrt_lod_merged_from"] = str(pilot_blend)
        appended.append(obj.name)

    bpy.ops.wm.save_as_mainfile(filepath=str(output_blend))
    print(f"LOD_MERGED_OUTPUT={output_blend}")
    print(f"LOD_MERGED_COUNT={len(appended)}")
    print("LOD_MERGED_OBJECTS=" + ",".join(appended))


if __name__ == "__main__":
    main()
