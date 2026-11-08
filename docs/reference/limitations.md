# Known limitations

This is the detailed contributor reference. If you are following the tutorial,
the shorter, plain-language version is in the [FAQ](/faq).

## Differences from the upstream training environment

The repository now includes a native flat-velocity Isaac Lab task with rewards,
resets, training noise, curriculum, environment replication, and RSL-RL PPO.
The MuJoCo `microduck_rl` package offers additional tasks and a more detailed BAM actuator model.

The runner approximates actuation with implicit PD: 0.55 N·m/rad stiffness,
0.053 N·m·s/rad damping, and a 0.96 N·m effort limit. Upstream models BAM XL330
electrical, friction, saturation, battery, and delay behavior in more detail.

## Behavior differs between simulation engines

Both engines remain upright in the recorded scenarios, but displacement and
lateral drift differ. Compare training results within the same engine using
the same commands and duration.

## The ROS bridge controls simulation only

The packages supply geometry, kinematics, inertias, TF, RViz, a home pose, and
a localhost ROS-to-Isaac command/telemetry bridge. They do not provide
`ros2_control`, Dynamixel communication, calibration, or hardware acceptance.

The default Xacro velocity limit of 6.0 rad/s is an explicit simulation/planning
fallback. It is not an authoritative hardware safety limit.

## The physical mouth actuator is outside the model

The selected MJCF and policies expose 14 movable joints. Upstream physical
runtime documentation also mentions a mouth actuator, but the simulation model
does not define its geometry, inertia, limits, or policy behavior.

## Collision filtering is simplified

Isaac's importer drops MJCF collision bitmasks. The one source
`self_collision_only` sensor mesh is disabled from general collision. To control self-collision between individual body pairs, configure and test
PhysX collision groups.

## GPU and desktop compatibility

Launch Isaac through the project scripts: they select one NVIDIA ICD so the
same GPU is not detected twice. The ROS visual model has about 797,000
triangles; encoding speed and network bandwidth can also affect frame rates
on a 4K remote desktop.

## Model redistribution has separate terms

The pinned upstream now explicitly licenses STL geometry under CC BY-NC-SA 4.0
and MJCF XML/configuration under Apache-2.0. Converted mesh geometry retains the
mesh terms; a mixed package is not Apache-only. See [licensing](/project/licensing).
