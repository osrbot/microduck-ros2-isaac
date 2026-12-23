# Architecture

This project converts Pollen Robotics' MicroDuck model for ROS 2 and Isaac,
then provides policy playback, training, and ROS communication tools. The
diagram shows how those parts connect.

```text
MJCF with a movable beak
  ├── MuJoCo → walking, kicks, skating and pickups
  ├── Xacro and meshes → ROS 2 → RViz
  └── OpenUSD → 15-joint training

Bundled 14-joint USD
  ├── Isaac playground ↔ ROS 2
  └── Isaac Lab → flat walking and continuous rolls
```

## Where the files come from

`scripts/fetch_upstream.sh` reads `upstream.lock` and downloads the robot, servo code and policies to `reference/`. See [model and source versions](../reference/upstream-alignment) for the paths.

## ROS 2: model and joint display

The ROS model preserves the MJCF's 16 physical bodies, 15 movable joints,
meshes, and inertias. `robot_state_publisher` updates TF from the joint angles,
and RViz uses those transforms to display the robot's pose.

<details>
<summary>How does conversion preserve poses and inertias?</summary>

The converter adds a massless `base_link` above `trunk_base` to meet KDL's root
requirements. The physical trunk inertia stays in place. Quaternions are
converted through rotation matrices so poses at exactly ±90° pitch are handled correctly.

</details>

## How policies find the right joints

The walking actor reads 61 values and returns 14 actions. The new model places `mouth` between the head and right leg. The runner looks up joints by name, skips the beak and sends all five right-leg actions to the corresponding joints.

The pickup actor reads 65 values and returns 15 actions. It also observes the beak position, velocity, previous action and target angle. The target angle is the last observation.

## Training and ROS communication

Isaac Lab selects the USD and policy layout by training profile. Environments run in parallel while PPO updates the policy from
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
