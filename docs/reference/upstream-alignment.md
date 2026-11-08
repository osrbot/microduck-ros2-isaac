# Model and source versions

Use this page to check which source and model files the tutorial uses. For your first installation, follow [environment setup](../guide/installation).
For training, complete the download, training, and playback steps in [chapter 16](../guide/velstand-v8), then try tuning in [chapter 17](../guide/training-checkpoints).

## 1. Which versions are selected? {#versions}

Use the default download command below. Expand the table when you need to check where a file came from.

::: details Source revisions, model versions, and locations

| Input | Immutable version | Location |
| --- | --- | --- |
| MicroDuck RL | [`ceca01706143`](https://github.com/pollen-robotics/microduck_rl/commit/ceca01706143d729305baa94cbd8ab990979e325) | `reference/microduck_rl/` |
| MicroDuck runtime | [`dec725c67ffb`](https://github.com/pollen-robotics/microduck/commit/dec725c67ffbbdde7f1de30f8c936b1bf9c1d70e) | `reference/microduck_runtime/` |
| Default tutorial policy set | [`6677ec007142`](https://huggingface.co/pollen-robotics/microduck-policies/commit/6677ec007142bbaf05123a468f6ae58d13808786) | `reference/policies/v7/` |
| Playground's historical sit/stand policy | [`590b986bd8c0`](https://github.com/pollen-robotics/microduck/commit/590b986bd8c0d50ae02cb3ea2f59c463b6828168) | `reference/policies/isaac-legacy/` |
| Bundled historical Isaac USD | [`d424a0c899f6`](https://github.com/pollen-robotics/microduck_rl/commit/d424a0c899f6b33cbd3daeb279913134349c0b63) | `assets/isaac/robot_allcollisions/` |

The table abbreviates commit IDs; `upstream.lock` records the full revisions and each downloaded file's SHA-256.
The downloader refuses dirty reference checkouts and mismatched existing policy
files. Keep any local modifications before retrying; do not delete them to make
a check pass. An existing `reference/microduck/` snapshot is left untouched.

:::

```bash
./scripts/fetch_upstream.sh
```

The fetch script uses Python 3.11+ and downloads the ten default ONNX files, their manifest
and model card, plus the historical sit/stand weight used by the playground.
All 13 files are hash-checked. The runtime source is kept in the reference directory for inspection.

### Choosing a model after the November update

Keep using the default model listed above. On November 6, 2026, upstream
[restored the earlier walking weights](https://github.com/pollen-robotics/microduck/commit/b3901367f96b0d8d5db8dc3f146c6616627179eb)
after the later experimental model performed worse on the physical robot.
The November 9 checksum comparison confirmed that all ten ONNX files and `manifest.json` in the latest official set
match this tutorial's default downloads. There is no need to download or replace those models.

To train your own model, start with the [environment setup in chapter 16](../guide/velstand-v8#sources) and download its training files in order.
The Isaac playground's sit/stand model is still downloaded separately as listed above.

::: details Official policy set checked for this update
The official policy-set revision is [`283771bcb369`](https://huggingface.co/pollen-robotics/microduck-policies/commit/283771bcb3690a0a94a288c108365d9b630d21e4).
Its `velstand.onnx` SHA-256 is `ce894d30b3343036d499bfac1102bdaa58d59a21c1b58401ecb70fb6a2f63e0a`,
matching the default file in `upstream.lock`.
:::

## 2. Start with the ROS description {#ros-description}

The checked-in Xacro and 38 STL files now come from the selected October model.
Build and launch using the [ROS 2 tutorial](../ros2/); there is no extra upstream
download requirement for that route. The 14-joint interface is unchanged.
On Humble, keep omitting `rviz_fullscreen:=true` and maximize RViz manually.

For maintainers who regenerate the description:

```bash
python3 scripts/generate_ros_description.py
python3 scripts/validate_ros_mjcf_pose_parity.py
```

The conversion source is now **`robot_groundcontact.xml`**. That model succeeds
the old selectively colliding `robot_allcollisions.xml`. The new upstream file
with the old name has full collision geometry and is not an interchangeable
input. Both are still 14-action models; downloading the current runtime does
not add a controlled mouth joint to this ROS/ONNX contract.

## 3. Check models in MuJoCo {#policy-probe}

The isolated environment uses Python 3.12, MuJoCo 3.10.0, ONNX Runtime 1.24.4 and
NumPy 2.4.1. `setup_mujoco_env.sh` uses `uv` when available, otherwise a local
`python3.12 -m venv` and pip. It does not replace system Python.

```bash
./scripts/setup_mujoco_env.sh
MICRODUCK_BASELINE_DIR="$PWD/artifacts/upstream-alignment/20261010" \
  ./scripts/run_official_baseline.sh
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --policy reference/policies/v7/velstand.onnx \
  --duration 10 --vx 0.3 --action-scale 0.9 \
  --output artifacts/upstream-alignment/20261010/velstand_groundcontact_probe.json
```

The last command runs the flat-ground scene for 10 seconds and saves a report. Check that the model loads, its values remain finite, and the duck finishes upright.
Follow chapter 16 for the recovery and turning exercise.

Replay trained models using [chapter 16](../guide/velstand-v8#evaluation).
If the keyboard does not respond or the duck stays still, use the [MuJoCo troubleshooting steps](../troubleshooting#mujoco-not-walking).

## 4. What changes in the Isaac tutorial? {#isaac-path}

- Default walking/standing remain `alpha_walking`/`alpha_stand`. These files
  match the recorded baseline hashes; the download location has changed.
- The playground keeps its historical `alpha_sitstand` under `reference/policies/isaac-legacy/`.
  The downloader fetches this weight separately from its original immutable source.
  All seven default playground weights therefore match the historical hashes.
  The updated sitting policy still needs fresh Isaac motion and transition checks.
- `velstand` is downloaded for separate tests. The playground keeps its paired walking and standing policies, switching logic, and scaling settings.
- `roulade.onnx` is byte-identical to the historical case-study input. Its
  tutorial path is updated, but the saved rolling results and USD are unchanged.

From the repository root on a Linux host with Isaac Lab installed:

```bash
export ISAACLAB_DIR=/path/to/IsaacLab
./scripts/convert_mjcf_to_usd.sh
./scripts/run_isaac_policy.sh \
  --usd assets/isaac/robot_groundcontact/robot_groundcontact.usda \
  --policy reference/policies/v7/alpha_stand.onnx \
  --duration 5 --action-scale 1.0 \
  --output artifacts/isaac/groundcontact/stand.json
```

The sitting test below is for maintainers and has not yet been validated at
runtime. First check standing and walking with the newly converted model, then run:

```bash
./scripts/run_isaac_playground.sh \
  --usd assets/isaac/robot_groundcontact/robot_groundcontact.usda \
  --sitstand-policy reference/policies/v7/alpha_sitstand.onnx \
  --follow-camera --viz kit
```

The converter writes a separate `robot_groundcontact/` candidate and refuses
to overwrite an existing candidate. It never replaces the historical USD.
Test standing and walking with the new USD before using it for training.
Check sitting and skill transitions separately as well.

## 5. Evidence from 2026-10-10 {#evidence}

| Check | Local result |
| --- | --- |
| Immutable source pins and 12 download hashes | Verified |
| Historical sit/stand download and seven default playground hashes | Match the historical baseline |
| Ten ONNX networks | All declare 61 inputs and 14 outputs |
| Generated ROS description | 15 physical links + massless root; 14 movable joints; all meshes resolve |
| MJCF-to-ROS transforms | 109 checked; max matrix error `4.90e-12` |
| `alpha_stand`, 5 s | Finite, upright at the end |
| `alpha_walking`, 10 s, vx 0.3 | Finite, upright at the end; final xy about `[1.156, -0.214]` m |
| `velstand`, 10 s, vx 0.3 | Finite, upright at the end; final xy about `[1.189, -0.101]` m |
| Historical USD | Structural checks still pass; file contents unchanged |
| New USD / PhysX playback / ROS GUI | Not run in this update |

Reports are under `artifacts/upstream-alignment/20261010/`. These tests cover
short replays from fixed starting states. Long walks, velocity error, and
disturbance recovery need further testing. See [saved test results](./results)
for earlier runs.
See [licensing](../project/licensing) for the clarified split between mesh and
XML/code licenses.
