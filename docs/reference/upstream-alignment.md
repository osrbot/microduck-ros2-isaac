# Model and source versions

## 1. Choose an exercise {#versions}

| Goal | Start here | Model |
| --- | --- | --- |
| Move the beak with a slider | [Open RViz](../ros2/) | Bundled 15-joint Xacro |
| Walk, kick, skate or pick up a block | [Run MuJoCo](../guide/production) | Movable jaw, with a policy chosen for each exercise |
| Train recovery and turning | [Set up the model](../guide/velstand-v8), then [continue training](../guide/training-checkpoints) | Original 14-joint training directory shared by both chapters |
| Train rolls with a movable beak | [Train and record](../guide/production#roll) | 15-joint USD and a separately trained roll policy |
| Reproduce the 14-joint roll | [Playback and training](../isaac/continuous-roll) | Bundled 14-joint USD and original weights |
| Train walking and beak control in Isaac Lab | [Build the USD and train](../isaac/training#production) | Separate 15-joint USD |

Run the following from the repository root. Save any local source edits in `reference/` first. The download script stops if it finds a modified checkout.

```bash
./scripts/fetch_upstream.sh
./scripts/setup_mujoco_env.sh
```

To check for newer code or policies without changing the checkout or downloading weights, run the command below. `changed` means the revisions differ and `current` means they match.

```bash
./scripts/fetch_upstream.sh --check
```

::: details Check the downloaded files

`upstream.lock` records full commit IDs and policy checksums. The downloader checks each file before installing it.

| Files | Source | Local directory |
| --- | --- | --- |
| MJCF | [`5cb94acc14`](https://github.com/pollen-robotics/microduck_rl/commit/5cb94acc14fdaeca0e0e2b20e076b18761db0aaf) | `reference/microduck_rl/` |
| Runtime | [`40f02ee9a4`](https://github.com/pollen-robotics/microduck/commit/40f02ee9a4d21d5dd97a4194ff83a688341cf137) | `reference/microduck_runtime/` |
| Servo model | [`7aa9bb8c2d`](https://github.com/Rhoban/bam/commit/7aa9bb8c2d6d926fb60972e3de121893a3d7d6ec) | `reference/bam/` |
| Walking and skating | [`9a27b7ae49`](https://huggingface.co/pollen-robotics/microduck-policies/commit/9a27b7ae49d1d1fadfaeb8e0a4a783514319d8dc) | `reference/policies/walking/` |
| Pickup | [`2e8fe18565`](https://huggingface.co/pollen-robotics/microduck-object-grasp-v2/commit/2e8fe185656ea5f8a30472f8f9ccceaa47952194) | `reference/policies/grasp/` |
| Playground and rolls | [`6677ec0071`](https://huggingface.co/pollen-robotics/microduck-policies/commit/6677ec007142bbaf05123a468f6ae58d13808786) | `reference/policies/v7/` |
| Sit and stand | [`590b986bd8`](https://github.com/pollen-robotics/microduck/commit/590b986bd8c0d50ae02cb3ea2f59c463b6828168) | `reference/policies/isaac-legacy/` |
:::

## 2. Check the ROS model {#ros-description}

Expand the bundled Xacro and compare the mounting position and orientation of each part with the MJCF.

```bash
mkdir -p work/production
work/mujoco_env/bin/xacro ros2_ws/src/microduck_description/urdf/microduck.urdf.xacro \
  > work/production/microduck.urdf
work/mujoco_env/bin/python scripts/validate_ros_description.py \
  --urdf work/production/microduck.urdf --output work/production/urdf.json
work/mujoco_env/bin/python scripts/validate_ros_mjcf_pose_parity.py \
  --output work/production/poses.json
```

Both reports should end with `all_checks_pass` set to `true`. You will see 17 links. Sixteen carry mass and `base_link` is an extra reference frame.

## 3. Check standing and walking {#policy-probe}

Run a five-second stand and a ten-second walk.

```bash
./scripts/run_official_baseline.sh
```

Open the two rollout reports in `work/production/`. Check `upright_at_end`, then compare the first entry in `final_root_xyz_m`. It should be near zero for standing and noticeably positive for walking.

## 4. Reuse the original motions {#isaac-path}

The 14-joint roll uses `assets/isaac/robot_allcollisions/robot_allcollisions.usda`. The new model lives in `work/production/microduck.usdc`.
For a 14-action policy, the runner matches neck, head and leg joints by name and controls the beak separately. A policy that needs 15 joints cannot run on the older model.

## 5. Local checks {#evidence}

| Check | Result |
| --- | --- |
| ROS description | 15 moving joints, 39 mesh files and 108 poses matching the source |
| OpenUSD | 16 rigid bodies, 10 active collision shapes and 0.820658 kg total mass |
| MuJoCo walking | About 1.23 m forward and 0.40 m to the right in 10 seconds, upright at the end |
| Left and right kicks | The ball moved about 40 cm and 39 cm forward respectively in 0.5 seconds |
| Pickup | The duck finished upright holding the block at all 21 tested positions after three seconds |

The pickup test used one 12 g block. Forward distances ran from 7 to 13 cm in 1 cm steps, first 2 cm to the right, then centered, then 2 cm to the left. Delay seeds ran from 101 to 121 in that order. The policy received the exact coordinates.

## 6. How far does the same policy walk in each simulator? {#sim-comparison}

On Linux we ran `velstand.onnx` for 10 seconds with a forward command of 0.3 m/s and an action scale of 0.9. The duck finished upright in all three runs. The paths drifted in different directions.

| Model | Forward | Sideways | Peak tilt |
| --- | ---: | ---: | ---: |
| MuJoCo | 1.26 m | 0.37 m right | 0.0814 rad |
| Isaac native import | 1.22 m | 0.80 m left | 0.0634 rad |
| Direct export, `microduck.usdc` | 1.02 m | 0.49 m left | 0.0428 rad |

To repeat the comparison, run step 3 first. After [setting up Isaac](../isaac/policy-playback), run `./scripts/convert_mjcf_to_usd.sh` once for the native import. Skip conversion if you already have `robot_groundcontact.usda`.

```bash
./scripts/run_isaac_policy.sh \
  --usd assets/isaac/robot_groundcontact/robot_groundcontact.usda \
  --policy reference/policies/walking/velstand.onnx \
  --duration 10 --vx 0.3 --action-scale 0.9 \
  --output work/production/native-walk.json
work/mujoco_env/bin/python scripts/compare_rollouts.py \
  --mujoco work/production/mujoco_walk_vx_0_3_scale_0_9.json \
  --isaac work/production/native-walk.json \
  --output work/production/native-comparison.json
```

To test the [direct export](../isaac/training#production), change `--usd` to `work/production/microduck.usdc` and replace every `native-` prefix in the two commands with `direct-`. Run both commands again.

Check `checks` in the two reports ending in `comparison.json`. The native import passed all nine checks. The direct export passed eight. Its peak tilt was 0.0386 rad lower than in MuJoCo, exceeding the 0.02 rad tolerance. Check lateral drift separately using the sideways distances above.

Use the [14-joint model](../isaac/roll-validation) to reproduce the 39-roll run. The [model with a beak joint](../guide/production#roll) has its own training and evaluation steps.
