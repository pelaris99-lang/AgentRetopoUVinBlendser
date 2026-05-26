# Install Grace Agent Retopo

## Recommended Local Install

Use the generated zip from `dist`:

```text
dist/grace_agent_retopo_*.zip
```

In Blender:

```text
Edit > Preferences > Add-ons > Install
```

Select the zip, enable `Grace Agent Retopo`, then open:

```text
View3D > Sidebar > Grace Retopo
```

## Development Install

For development, install or symlink this folder:

```text
addon/grace_agent_retopo
```

into Blender's user add-ons directory.

## What Is Included

The installable add-on package contains only:

```text
grace_agent_retopo/
```

It does not include:

- `runs/`
- `reports/`
- `docs/`
- `scripts/`

Those folders are research/development artifacts.

## Current First Use Flow

1. Select the dense mesh or candidate object.
2. Click `Probe Meshes`.
3. Click `Plan Retopo`.
4. Use `Batch Retopo` only after checking the plan.
5. Click `Plan UV` for UV inventory and seam-plan JSON.
6. Click `Render UV Guides` for guide overlay screenshots.
