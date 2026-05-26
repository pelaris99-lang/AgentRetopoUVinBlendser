from __future__ import annotations

import time

import bpy

from .mesh_analysis import mesh_stats


def operator_exists(idname):
    group_name, operator_name = idname.split(".", 1)
    group = getattr(bpy.ops, group_name, None)
    if group is None:
        return False
    operator = getattr(group, operator_name, None)
    if operator is None:
        return False
    try:
        operator.get_rna_type()
    except Exception:
        return False
    return True


def available_tools(headless=False):
    return {
        "headless": bool(headless),
        "quadriflow": operator_exists("object.quadriflow_remesh"),
        "voxel_remesh": operator_exists("object.voxel_remesh"),
        "quadremesher": operator_exists("qremesher.remesh"),
        "easy_patch": operator_exists("blender_easy_patch.start"),
        "machin3_clean_up": operator_exists("machin3.clean_up"),
    }


def duplicate_source(obj, suffix="_AGRT"):
    mesh_copy = obj.data.copy()
    mesh_copy.name = f"{obj.data.name}{suffix}"
    obj_copy = obj.copy()
    obj_copy.data = mesh_copy
    obj_copy.name = f"{obj.name}{suffix}"
    obj.users_collection[0].objects.link(obj_copy)
    return obj_copy


def set_active(obj):
    bpy.ops.object.mode_set(mode="OBJECT") if bpy.ops.object.mode_set.poll() else None
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def _supported_operator_kwargs(operator, kwargs):
    try:
        properties = {prop.identifier for prop in operator.get_rna_type().properties}
    except Exception:
        return kwargs
    return {key: value for key, value in kwargs.items() if key in properties}


def apply_scale_on_duplicate(obj):
    if all(abs(float(value) - 1.0) < 1e-6 for value in obj.scale):
        return None
    set_active(obj)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return "apply_scale"


def _estimate_voxel_size(obj, remesher):
    explicit = remesher.get("voxel_size")
    if explicit:
        return float(explicit)
    divisions = max(8.0, float(remesher.get("voxel_divisions", 80)))
    return max(float(max(obj.dimensions)) / divisions, 1e-5)


def run_voxel_remesh(obj, remesher):
    set_active(obj)
    voxel_size = _estimate_voxel_size(obj, remesher)
    adaptivity = float(remesher.get("voxel_adaptivity", 0.0))
    started = time.time()
    obj.data.remesh_voxel_size = voxel_size
    obj.data.remesh_voxel_adaptivity = adaptivity
    result = bpy.ops.object.voxel_remesh()
    return {
        "operator_result": sorted(result),
        "seconds": round(time.time() - started, 3),
        "voxel_size": voxel_size,
        "adaptivity": adaptivity,
        "success": "FINISHED" in result,
    }


def repair_nonmanifold_for_quadriflow(obj, merge_threshold=1e-6):
    set_active(obj)
    actions = []
    try:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.remove_doubles(threshold=float(merge_threshold))
        bpy.ops.mesh.fill_holes(sides=0)
        bpy.ops.mesh.normals_make_consistent(inside=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        actions.append("remove_doubles")
        actions.append("fill_holes")
        actions.append("normals_make_consistent_after_repair")
    except Exception as exc:
        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            pass
        actions.append(f"repair_nonmanifold_failed:{type(exc).__name__}:{exc}")
    return actions


def prepare_mesh_for_quadriflow(obj, repair_nonmanifold=False, merge_threshold=1e-6):
    set_active(obj)
    actions = []
    applied = apply_scale_on_duplicate(obj)
    if applied:
        actions.append(applied)
    try:
        obj.data.validate(clean_customdata=False)
        obj.data.update()
        actions.append("validate_mesh")
    except Exception as exc:
        actions.append(f"validate_mesh_failed:{type(exc).__name__}:{exc}")

    try:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.normals_make_consistent(inside=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        actions.append("normals_make_consistent")
    except Exception as exc:
        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            pass
        actions.append(f"normals_make_consistent_failed:{type(exc).__name__}:{exc}")
    if repair_nonmanifold:
        actions.extend(repair_nonmanifold_for_quadriflow(obj, merge_threshold=merge_threshold))
    return actions


def _invoke_quadriflow(obj, remesher):
    set_active(obj)
    preflight = prepare_mesh_for_quadriflow(
        obj,
        repair_nonmanifold=bool(remesher.get("repair_nonmanifold", False)),
        merge_threshold=float(remesher.get("merge_threshold", 1e-6)),
    )
    operator = bpy.ops.object.quadriflow_remesh
    kwargs = {
        "mode": remesher.get("mode", "FACES"),
        "target_faces": int(remesher.get("target_faces", 10000)),
        "use_preserve_sharp": bool(remesher.get("use_preserve_sharp", False)),
        "use_preserve_boundary": bool(remesher.get("use_preserve_boundary", False)),
        "preserve_attributes": bool(remesher.get("preserve_attributes", False)),
        "smooth_normals": bool(remesher.get("smooth_normals", True)),
        "seed": int(remesher.get("seed", 0)),
    }
    kwargs = _supported_operator_kwargs(operator, kwargs)
    started = time.time()
    result = operator(**kwargs)
    return {
        "operator_result": sorted(result),
        "seconds": round(time.time() - started, 3),
        "kwargs": kwargs,
        "preflight": preflight,
        "success": "FINISHED" in result,
    }


def run_quadriflow(obj, remesher):
    attempts = []
    first = _invoke_quadriflow(obj, remesher)
    attempts.append({"name": "quadriflow", **first})
    if first.get("success"):
        first["attempts"] = attempts
        return first

    if remesher.get("voxel_fallback"):
        voxel_info = run_voxel_remesh(obj, remesher)
        attempts.append({"name": "voxel_remesh", **voxel_info})
        if voxel_info.get("success"):
            second = _invoke_quadriflow(obj, remesher)
            attempts.append({"name": "quadriflow_after_voxel", **second})
            second["attempts"] = attempts
            return second

    first["attempts"] = attempts
    return first


def run_quadremesher(obj, remesher):
    if not hasattr(bpy.context.scene, "qremesher"):
        raise RuntimeError("QuadRemesher settings not registered on scene.")
    props = bpy.context.scene.qremesher
    for key, value in {
        "target_count": int(remesher.get("target_count", 10000)),
        "adaptive_size": remesher.get("adaptive_size", 50),
        "adapt_quad_count": remesher.get("adapt_quad_count", True),
        "use_materials": remesher.get("use_materials", False),
        "use_normals": remesher.get("use_normals", False),
        "autodetect_hard_edges": remesher.get("autodetect_hard_edges", True),
    }.items():
        if hasattr(props, key):
            setattr(props, key, value)

    set_active(obj)
    started = time.time()
    result = bpy.ops.qremesher.remesh()
    return {
        "operator_result": sorted(result),
        "seconds": round(time.time() - started, 3),
        "settings": {key: getattr(props, key) for key in dir(props) if not key.startswith("_")},
        "success": "FINISHED" in result,
    }


def add_shrinkwrap(result_obj, source_obj, offset=0.0, apply=False):
    modifier = result_obj.modifiers.new("AGRT_shrinkwrap_to_source", "SHRINKWRAP")
    modifier.target = source_obj
    modifier.offset = float(offset)
    for attr, value in (("wrap_method", "NEAREST_SURFACEPOINT"), ("use_project_x", True), ("use_project_y", True), ("use_project_z", True)):
        try:
            setattr(modifier, attr, value)
        except Exception:
            pass

    if apply:
        set_active(result_obj)
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    return modifier.name


def run_strategy(source_obj, plan, execute=True):
    result = {
        "source": source_obj.name,
        "plan": plan,
        "executed": bool(execute),
    }
    if not execute:
        return result

    working = duplicate_source(source_obj)
    remesher = plan["remesher"]
    if remesher["method"] == "quadremesher":
        run_info = run_quadremesher(working, remesher)
    elif remesher["method"] == "quadriflow":
        run_info = run_quadriflow(working, remesher)
    else:
        raise ValueError(f"Unsupported remesher method: {remesher['method']}")

    if not run_info.get("success"):
        bpy.data.objects.remove(working, do_unlink=True)
        result.update(
            {
                "success": False,
                "result_object": None,
                "remesh": run_info,
                "error": "remesh_operator_did_not_finish",
            }
        )
        return result

    post_info = []
    for post in plan.get("post", []):
        if post.get("step") == "shrinkwrap_to_source" and post.get("enabled", False):
            modifier_name = add_shrinkwrap(
                working,
                source_obj,
                offset=post.get("offset", 0.0),
                apply=post.get("apply", False),
            )
            post_info.append({"step": post["step"], "modifier": modifier_name})

    result.update(
        {
            "result_object": working.name,
            "success": True,
            "remesh": run_info,
            "post": post_info,
            "result_stats": mesh_stats(working, detailed=False),
        }
    )
    return result
