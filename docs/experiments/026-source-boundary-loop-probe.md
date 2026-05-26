# 026 - Source Boundary Loop Probe

Date: 2026-05-25

## Goal

Probe the original `.081` high-density source mesh to see whether its boundary
edges can provide semantic garment-opening guides before global remeshing
destroys or closes them.

## Command

```powershell
& "C:\SiyuanApps\Art\blender.exe" "C:\Users\Siyuan Ouyang\OneDrive\Art\3D\Blender\ProJect\GraceSwat\Retopotest\GraceSwat_MetaHuman_RetopoTest.blend" --background --python "...\scripts\boundary_loop_probe.py" -- --object Merged_G9o.081 --output-dir "...\runs\boundary_loop_probe_source_small" --resolution 768
```

## Results

Source `.081`:

- Boundary edges: 169.
- Boundary components/chains: 28.
- Largest chains: 33, 33, 22, and 21 edges.
- Top chains are not clean closed loops; they are fragmented open chains around
  the same left/right garment transition zones.

Comparison with the accepted retopo candidate:

- Uncleaned retopo candidate: 204 boundary edges, 11 tiny closed artifact loops.
- Tiny-component-cleaned candidate: 0 boundary edges, 0 boundary loops.

## Agent Visual Check

The source boundary overlay appears in the same sleeve/shoulder transition
region as the candidate artifact loops, but it is more fragmented and open. This
is still useful evidence: the source does contain boundary/opening information,
but not in a clean "one loop equals one cuff/collar" form.

## Lesson

Semantic opening guides should be extracted from the source before remeshing,
then clustered or completed into higher-level guide regions. The current
candidate cannot recover those guides from its own boundary loops. The next
route should test source-boundary-chain clustering and transfer those guide
regions into QuadRemesher material or normal/density constraints.
