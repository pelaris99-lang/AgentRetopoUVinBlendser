# 024 - Tiny Component Cleanup

Date: 2026-05-25

## Goal

Test whether the tiny connected components found in experiment 023 can be
removed as a conservative post-processing cleanup step.

## Code Changes

- Added `scripts/remove_tiny_components.py`.

## Commands

Cleanup:

```powershell
& "C:\SiyuanApps\Art\blender.exe" "...\quadremesher_small_20000_adaptive70\quadremesher_candidate.blend" --background --python "...\scripts\remove_tiny_components.py" -- --object Retopo_Merged_G9o.081_QRTEST --output-dir "...\runs\cleanup_small_tiny_components" --min-faces 100 --resolution 1024
```

Visual compare after cleanup:

```powershell
& "C:\SiyuanApps\Art\blender.exe" "...\runs\cleanup_small_tiny_components\cleaned_candidate.blend" --background --python "...\scripts\visual_compare.py" -- --source-object Merged_G9o.081_QRTEST --candidate-object Retopo_Merged_G9o.081_QRTEST --output-dir "...\runs\visual_compare_small_cleaned_tiny_components" --basename small_cleaned_tiny_components --resolution 1024
```

## Results

Cleanup:

- Deleted components: 11.
- Deleted faces: 179.
- Faces before: 25,380.
- Faces after: 25,201.
- Edges before: 50,855.
- Edges after: 50,401.
- Vertices before: 25,488.
- Vertices after: 25,202.

Visual compare after cleanup:

- Mean absolute RGB difference: 0.000438.
- Mean changed-pixel ratio: 0.001937.

Previous uncleaned baseline:

- Mean absolute RGB difference: 0.000409.
- Mean changed-pixel ratio: 0.001862.

## Agent Visual Check

The cleaned candidate removes tiny disconnected artifacts and still preserves
the large silhouette. The pixel metric rises slightly, which is expected because
some source-visible tiny details disappeared. For this route, artifact cleanup
should be judged by component and local visual evidence, not by global pixel
score alone.

## Lesson

Tiny-component removal is a useful post-processing candidate, but it needs
semantic or size/context safeguards. It should remove isolated sliver artifacts,
not valid accessories, buttons, seams, or deliberately separate pattern pieces.
