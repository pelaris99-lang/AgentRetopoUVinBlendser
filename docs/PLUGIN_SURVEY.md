# Plugin Survey

## Local Tool Library

Path:
`C:/Users/Siyuan Ouyang/OneDrive/SoftWare/BlenderPlugin`

Observed candidates:

| Tool | Local evidence | Agent use |
| --- | --- | --- |
| QuadRemesher | Exposes `qremesher.remesh`; settings live on `scene.qremesher` with `target_count`, `adaptive_size`, `adapt_quad_count`, `use_materials`, `use_normals`, `autodetect_hard_edges`, and symmetry flags. | Optional high-quality all-quad pass when add-on and engine are installed. |
| EasyPatch | Add-on zip contains `blender_easy_patch.start` and patch solving utilities. Docs describe filling 3-6 sided boundaries with quad patches. | Candidate for local hole/patch repair after automatic global remesh. |
| N-Gone Pro | Zip exposes utility operators including `object.custom_operation`, `object.custom_operation_no_decimate`, `wm.voxel_remesh_operator`, and cleanup/UV helpers. | Candidate cleanup and voxel-remesh helper, not primary final retopo. |
| MACHIN3tools | Zip exposes operators such as `machin3.clean_up`, `machin3.smart_edge`, `machin3.smart_face`, `machin3.mesh_cut`, and `machin3.surface_slide`. | Candidate manual-assist or local cleanup stage; likely not headless-first. |
| Retopo Planes | Distributed as a `.blend`, not a Python add-on in the visible folder. | Needs interactive inspection before automation. |

## Blender Built-ins

Blender 5.1.1 exposes `bpy.ops.object.quadriflow_remesh` with properties:

- `use_mesh_symmetry`
- `use_preserve_sharp`
- `use_preserve_boundary`
- `preserve_attributes`
- `smooth_normals`
- `mode`
- `target_ratio`
- `target_edge_length`
- `target_faces`
- `mesh_area`
- `seed`

This is the first baseline because it is available headlessly and does not
depend on add-on licensing.

## External Research Notes

- Blender Manual: Retopology describes Quad remesh as Quadriflow-based, slower
  than voxel remesh but intended for higher-quality quad topology that follows
  surface curvature.
  Source: https://docs.blender.org/manual/en/3.0/modeling/meshes/retopology.html
- Blender Python API documents `bpy.ops.object.quadriflow_remesh`.
  Source: https://docs.blender.org/api/current/bpy.ops.object.html
- BlenderNation's Quad Remesher release note highlights a practical workflow:
  use Quad Remesher for major forms, then add Shrinkwrap/Subdivision or
  Multiresolution to recover detail from the high source.
  Source: https://www.blendernation.com/2019/10/08/quad-remesher-auto-retopology-add-on-released-for-blender/
- Polycount discussions around Blender retopology repeatedly point to
  Shrinkwrap and face snapping as central manual workflows. This supports an
  automated post-pass that shrinkwraps the result back to the dense source.
  Source: https://polycount.com/discussion/204829/blender-retopology-coming-from-modo-shrinkwrapping-without-modifier

## Early Strategy Implications

- Use Quadriflow as a reliable baseline for headless testing.
- Prefer QuadRemesher for high-quality candidates when the add-on engine is
  installed and callable.
- For organic body surfaces, favor moderate quad counts, preserve sharp and
  boundary where possible, and add shrinkwrap projection after remesh.
- For hair-like or flattened masses, do not assume body settings. Try lower
  target counts first and compare silhouette preservation from multiple views.
- For hard-surface accessories, prefer boundary/sharp preservation and consider
  cleanup tools before or after remesh.

