# Architecture

This project converts Pollen Robotics' MicroDuck model for ROS 2 and Isaac,
then provides policy playback, training, and ROS communication tools. The
diagram shows how those parts connect.

```text
pinned microduck_rl MJCF
        |-- MuJoCo model checks and policy playback
        |-- generated Xacro + copied meshes --> ROS 2 / TF / RViz
        `-- Isaac MJCF importer --> collision correction --> validated USD

pinned Hugging Face microduck-policies
        |-- MuJoCo 61 -> 14 playback
        `-- Isaac skill playground <--> localhost UDP <--> ROS 2 / RViz

validated MicroDuck USD
        `-- native Isaac Lab task --> RSL-RL PPO --> saved training model
```

## Model and policy sources

`upstream.lock` records the model, source, and policy versions. Running
`scripts/fetch_upstream.sh` downloads them into the project's `reference/`
directory: runtime source goes into `microduck_runtime/` and default policies
into `policies/v7/`. The script checks policy SHA-256 hashes to verify the downloads.

For a first run, use the ROS model and USD included in the repository. If you
need to convert the model again, the script uses `robot_groundcontact.xml`.
Check the generated model before replacing the existing one. See
[model and source versions](../reference/upstream-alignment) for file origins.

## ROS 2: model and joint display

The ROS model preserves the MJCF's 15 physical bodies, 14 movable joints,
meshes, and inertias. `robot_state_publisher` updates TF from the joint angles,
and RViz uses those transforms to display the robot's pose.

<details>
<summary>How does conversion preserve poses and inertias?</summary>

The converter adds a massless `base_link` above `trunk_base` to meet KDL's root
requirements. The physical trunk inertia stays in place. Quaternions are
converted through rotation matrices so poses at exactly ±90° pitch are handled correctly.

</details>

## Isaac: physics simulation

Isaac Lab's MJCF importer produces the USD. The conversion script disables an
extra sensor-mesh collision introduced during import, then checks units, joints,
mass, and collision settings.

## Policy playback: observations and actions

Both runners use the same 61-value observation order, 14-value output order,
home pose, command layout, 200 Hz physics step, and 50 Hz policy cadence. Each
engine still retains its own contact and actuator behavior.

## Training and ROS communication

Isaac Lab training uses the same USD and the same 61-input, 14-output policy
interface. Environments run in parallel while PPO updates the policy from
rewards. The task code handles resets, random disturbances, and gradually
increasing training difficulty.

ROS 2 and Isaac use separate Python environments and exchange commands and
state over localhost UDP. The ROS node publishes received joint angles as
`JointState`; TF and RViz then display the pose.

## Check each part

After conversion, check joints and inertias. After playback, check the motion.
After training, test the saved model. For ROS communication, check that commands
and states travel both ways. These tools currently connect simulation; physical
hardware still needs servo drivers, calibration, and hardware tests.
