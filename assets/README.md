# Generated model assets

`isaac/robot_allcollisions/` is generated from the pinned Pollen Robotics
`microduck_rl` MJCF with Isaac Sim 6.0.1 and
Isaac Lab 3.0.0 beta 2.

For the 15-joint model, `scripts/convert_mjcf_to_usd.sh` writes to the separate
`isaac/robot_groundcontact/` directory. The conversion script uses a temporary directory, publishes only a validated
asset, disables the one source `self_collision_only` geometry that cannot be
represented faithfully by the importer's dropped MJCF masks, and removes
host-specific temporary paths from generated USD comments.

The asset is not hand-authored source of truth. Recreate it from the pinned
upstream model and verify it with `scripts/inspect_usd.py` after changing the
toolchain or source revision.

These files are derivatives of Pollen Robotics' 3D model. The upstream README
describes model files as "Creative Commons BY-SA-NC" without specifying a
version. See `NOTICE-MICRODUCK.md`; do not assume that the repository's
Apache-2.0 license overrides the model terms.

## Flat-ground walking

`straight_walk.json` stores the fitted forward gain, leg output gains and
biases for the 15-joint model. The base actor is [Pollen Robotics VelStand](https://huggingface.co/pollen-robotics/microduck-policies/tree/9a27b7ae49d1d1fadfaeb8e0a4a783514319d8dc).
Both input and output SHA-256 values are recorded. See the
[walking exercise](../docs/guide/production.md#straight) for export, training
and evaluation. Use `--straight` to provide heading and lateral feedback.

`walk_commands.json` stores the ten feedback gains trained with that exported
walker. Use `--maneuver course` for starts, speed changes, turns and stops.
The [command exercise](../docs/guide/production.md#commands) shows how to replay
the course, fit new gains and evaluate them with fresh seeds.

`recovery.json` holds the eleven recovery and balance gains for that walker
and `walk_commands.json`. Use `--recover front` to walk, fall, get up and
resume in the original direction. The [recovery exercise](../docs/guide/production.md#recovery)
covers the other directions, light pushes and both fitting steps.
