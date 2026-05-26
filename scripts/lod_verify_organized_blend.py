from __future__ import annotations

import json

import bpy


def walk(coll):
    yield coll
    for child in coll.children:
        yield from walk(child)


root = bpy.data.collections.get("GRACE_LOD_ORGANIZED")
current = bpy.data.collections.get("00_CURRENT_VISIBLE_LOD_SET")
readme = bpy.data.texts.get("GRACE_LOD_ORGANIZATION_README_CN")
collections = list(walk(root)) if root else []
mesh_objects = [obj for obj in bpy.data.objects if obj.type == "MESH"]
candidate_objects = [
    obj
    for obj in mesh_objects
    if bool(obj.get("grace_current_visible_lod_candidate"))
]
top_level = [child.name for child in bpy.context.scene.collection.children]
by_part = bpy.data.collections.get("01_BY_PART_RELATIONSHIPS")
status_counts = {}
if by_part:
    for status_coll in by_part.children:
        status_counts[status_coll.name] = len(status_coll.children)

summary = {
    "file": bpy.data.filepath,
    "root_exists": bool(root),
    "readme_exists": bool(readme),
    "scene_top_level": top_level,
    "organized_collection_count": len(collections),
    "object_count": len(bpy.data.objects),
    "mesh_count": len(mesh_objects),
    "candidate_count": len(candidate_objects),
    "visible_mesh_count": sum(1 for obj in mesh_objects if not obj.hide_viewport),
    "hidden_mesh_count": sum(1 for obj in mesh_objects if obj.hide_viewport),
    "status_part_collection_counts": status_counts,
    "unclassified_object_count": len(bpy.data.collections.get("99_UNCLASSIFIED_OBJECTS").objects)
    if bpy.data.collections.get("99_UNCLASSIFIED_OBJECTS")
    else None,
}
print("GRACE_LOD_VERIFY", json.dumps(summary, ensure_ascii=False))
