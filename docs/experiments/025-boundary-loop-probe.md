# 025 - Boundary Loop Probe

Date: 2026-05-25

## Goal

Check whether boundary loops on the accepted `.081` QuadRemesher candidate can
serve as automatic UV seam anchors for cuffs, collar, and garment openings.

## Code Changes

- Added `scripts/boundary_loop_probe.py`.

## Commands

Uncleaned candidate:

```powershell
& "C:\SiyuanApps\Art\blender.exe" "...\quadremesher_small_20000_adaptive70\quadremesher_candidate.blend" --background --python "...\scripts\boundary_loop_probe.py" -- --object Retopo_Merged_G9o.081_QRTEST --output-dir "...\runs\boundary_loop_probe_small_20000_adaptive70" --resolution 768
```

Tiny-component-cleaned candidate:

```powershell
& "C:\SiyuanApps\Art\blender.exe" "...\cleanup_small_tiny_components\cleaned_candidate.blend" --background --python "...\scripts\boundary_loop_probe.py" -- --object Retopo_Merged_G9o.081_QRTEST --output-dir "...\runs\boundary_loop_probe_small_cleaned_tiny_components" --resolution 768
```

## Results

Uncleaned candidate:

- Boundary edges: 204.
- Boundary loops: 11.
- Largest loop: 34 edges, length `0.025205`.
- All detected boundary loops are tiny closed loops near the same artifact zone.

Tiny-component-cleaned candidate:

- Boundary edges: 0.
- Boundary loops: 0.

## Agent Visual Check

The colored boundary-loop overlay appears only around the tiny artifact islands
that were removed by the cleanup experiment. The cleaned candidate has no true
boundary loops. The visible collar/cuff/opening-like forms in the candidate are
not usable mesh boundary loops after global remeshing.

## Lesson

Boundary-loop detection is useful for artifact diagnosis, but it does not
recover semantic garment openings on this candidate. UV seam planning cannot
depend on existing boundary loops after QuadRemesher. The next route needs
semantic seam reconstruction from geometry cues, route labels, guide overlays,
and manual checkpoints.
