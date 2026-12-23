# Train recovery and turning

Download a trained model, run a few more updates, then open your saved model in MuJoCo to try walking,
turning, and recovery after a fall. Get the complete process working first; the next chapter covers tuning.

If you are continuing the earlier Isaac Lab exercise, follow [chapter 10](../isaac/training).
This chapter uses a separate MuJoCo training environment.

Chapters 16 and 17 share the original 14-joint training model in `reference/microduck_rl-training/`. For beak control, see [Pick up a block with the beak](./production).

<div class="md-tutorial-meta" role="list" aria-label="Page overview">
  <div role="listitem"><span>Simulator</span><strong>MuJoCo</strong></div>
  <div role="listitem"><span>Platform</span><strong>Linux + CUDA</strong></div>
  <div role="listitem"><span>Models</span><strong>1 learner + 2 teachers</strong></div>
  <div role="listitem"><span>First run</span><strong>5 updates</strong></div>
</div>

> The commands have been checked against the source. The complete GPU training and playback steps still need runtime testing.

## 1. Set up the training environment {#sources}

Use a Linux computer with an NVIDIA GPU, a working driver, Python **3.12** and `uv`.
Playback needs a desktop session. Open a terminal at this project's root and run the commands below. They create a separate training directory and install its dependencies.
If `reference/microduck_rl-training/` already exists, check its revision and local changes before reusing it.

```bash
git clone --filter=blob:none --no-checkout \
  https://github.com/pollen-robotics/microduck_rl.git reference/microduck_rl-training
cd reference/microduck_rl-training
git checkout --detach bae39f5900b318f7e87fc485c30a31213cfa14eb
mkdir -p ../../work/training-checkpoints/logs
ln -s ../../work/training-checkpoints/logs logs
export HF_HUB_CACHE="$PWD/../training-checkpoints/hub"
uv sync --frozen
```

Run the remaining commands from `reference/microduck_rl-training/` in the same terminal.
Downloaded models go in `reference/training-checkpoints/hub/`; logs go in this project's `work/training-checkpoints/logs/`.
After opening a new terminal, enter the training directory and repeat the `export HF_HUB_CACHE=...` line above.

## 2. Download the models and set the teachers {#inputs}

This example uses three models:

| Model | Purpose |
| --- | --- |
| VelStand | The model you will continue training; it can already walk, stand and recover from falls |
| Recovery teacher | Provides reference actions for getting up |
| Walking teacher | Helps preserve the existing walking behavior |

A teacher is a trained model that provides reference actions. The training program uses both teachers and rewards to improve the learner.

Copy the whole block into the terminal. It downloads the three models and checks their files:

```bash
uv run python - <<'PY'
import hashlib
import json
from pathlib import Path
from huggingface_hub import hf_hub_download

repo = "pollen-robotics/microduck-training"
revision = "64d28ce092253c509b51031ec7ccb53790a00d0d"
bundles = (
    "velstand/0045i2si_2749",
    "microduck_stand/69u48n8l_9750",
    "velocity2/441tzs6d_3750",
)
for bundle in bundles:
    prefix = f"bundles/{bundle}"
    meta_path = hf_hub_download(repo, f"{prefix}/bundle.json", revision=revision)
    meta = json.loads(Path(meta_path).read_text())
    if meta["id"] != bundle:
        raise ValueError(f"bundle ID mismatch: {bundle}")
    name = meta["checkpoint_file"]
    if Path(name).name != name or not name.endswith(".pt"):
        raise ValueError(f"invalid checkpoint filename: {bundle}")
    checkpoint = Path(hf_hub_download(repo, f"{prefix}/{name}", revision=revision))
    with checkpoint.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != meta["checkpoint_sha256"]:
        raise ValueError(f"hash mismatch: {bundle}")
    if bundle == bundles[0]:
        if actual != "2c185f1e6982a0a43d41403239bc0c5b0a9d654e4840d25572200c16abe2aa6b":
            raise ValueError("student differs from this guide's pinned checkpoint")
    for filename in ("README.md", "wandb_config.yaml"):
        hf_hub_download(repo, f"{prefix}/{filename}", revision=revision)
    if meta["code"].get("uncommitted_diff"):
        hf_hub_download(repo, f"{prefix}/uncommitted.diff", revision=revision)
    print(f"verified {bundle} {actual}")
PY
```

Three `verified` lines mean all three models were downloaded and passed the file check.

Next, open `src/mjlab_microduck/tasks/distill.py` in the current training directory, find `default_bc_cfg()`,
and change these four existing settings to the following values:

```python
"hf_checkpoint": "hf://pollen-robotics/microduck-training@64d28ce092253c509b51031ec7ccb53790a00d0d/bundles/microduck_stand/69u48n8l_9750",
"anchor_hf_checkpoint": "hf://pollen-robotics/microduck-training@64d28ce092253c509b51031ec7ccb53790a00d0d/bundles/velocity2/441tzs6d_3750",
"wandb_run_path": None,
"anchor_wandb_run_path": None,
```

The first two settings select the downloaded teachers. The other two disable W&B downloads; you do not need a W&B account for this exercise.
Keep `checkpoint_path` and `anchor_checkpoint_path` at `None` as well so the configured downloads are used.

Check your changes and the training command:

```bash
git diff --check
git diff -- src/mjlab_microduck/tasks/distill.py
uv run train Mjlab-VelStand-Rough-Backlash-MicroDuck --help
```

`git diff` should show only those four changed settings. The final command should display the training program's help.

## 3. Start training {#training}

Start with **64 parallel environments and 5 PPO updates**. PPO is the reinforcement learning algorithm used here.
This short run checks model loading, training and saving. Run it when the GPU is available:

```bash
env -u MICRODUCK_WARM_START uv run train Mjlab-VelStand-Rough-Backlash-MicroDuck \
  --init-checkpoint hf://pollen-robotics/microduck-training@64d28ce092253c509b51031ec7ccb53790a00d0d/bundles/velstand/0045i2si_2749 \
  --env.scene.num-envs 64 --agent.max-iterations 5 \
  --agent.seed 20261030 --agent.logger tensorboard \
  --agent.run-name hub-smoke --agent.save-interval 1
```

Use these settings for the first run:

- **64 parallel environments**: train 64 ducks at once; reduce to 32 if GPU memory runs out.
- **5 updates, saving each time**: check the process quickly and produce a model you can replay.
- **Local logs**: `tensorboard` keeps logs on this computer for later comparisons.
- **A fixed random seed**: `20261030` records the random setting used for this run.

The initial `env -u MICRODUCK_WARM_START` preserves the saved iteration and curriculum counters.
Use the command as shown with `--init-checkpoint`; it does not need an additional `--agent.resume` or `--wandb-run-path`.

## 4. Find the saved model {#results}

After training finishes, find the new directory ending in `_hub-smoke` under `logs/rsl_rl/velstand/`.
It should contain `params/env.yaml`, `params/agent.yaml`, new `model_*.pt` files, and training logs.
Check the terminal for NaNs, GPU memory errors, or teacher loading failures.

Five updates check the training process. Playback is where you inspect the actions.
Choose a newly saved `model_*.pt` from that run and note its absolute path.
The `.pt` file keeps the training state; the `.onnx` file you export next runs the learned actions.

## 5. Export an ONNX model {#export}

Choose a `model_*.pt` from your own training run, replace the first line below with its actual absolute path, and run:

```bash
candidate=/absolute/path/to/your/model_selected.pt
test -f "$candidate" || exit 1
export_dir="$PWD/../../artifacts/training-checkpoints/export-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$export_dir"
uv run scripts/export.py Mjlab-VelStand-Rough-Backlash-MicroDuck \
  --checkpoint-file "$candidate" --num-envs 1 --onnx-file "$export_dir/velstand-candidate.onnx"
sha256sum "$candidate" "$export_dir/velstand-candidate.onnx"
```

When `Written ...velstand-candidate.onnx` appears, the export is complete.
The file is in a new directory under `artifacts/training-checkpoints/` and includes the observation normalization the model needs.
Keep this terminal open; the next step uses `export_dir`.

## 6. Try the actions in the simulator {#evaluation}

First prepare a playback scene with the full-collision robot and joint backlash used by the training task. Stay in the training directory:

```bash
python3 - <<'PY'
from pathlib import Path
import xml.etree.ElementTree as ET

robot_dir = Path("src/mjlab_microduck/robot/microduck")
scene = ET.parse(robot_dir / "scene_allcollisions.xml").getroot()
scene.find("include").set("file", "robot_allcollisions_backlash.xml")
for keyframe in scene.findall("keyframe"):
    scene.remove(keyframe)
target = robot_dir / "scene_training_playback.xml"
content = ET.tostring(scene, encoding="unicode") + "\n"
if target.exists() and target.read_text() != content:
    raise SystemExit(f"Keep your existing scene and inspect it first: {target}")
target.write_text(content)
print(target)
PY
```

After the path to `scene_training_playback.xml` appears, open the simulator:

```bash
uv run scripts/infer_policy.py \
  --scene src/mjlab_microduck/robot/microduck/scene_training_playback.xml \
  --walking "$export_dir/velstand-candidate.onnx" \
  --new-cmd-obs --action-scale 1.0
```

`scene_training_playback.xml` includes joint backlash. `--new-cmd-obs` selects the command format this model expects.
Keep these options and the default actuator settings for the first playback.

**Watch the simulator, but put keyboard focus in the terminal that launched it.** Try these steps in order, pressing Space before changing actions:

1. **Check standing.** Leave the controls alone for about 10 seconds. Watch for loss of balance or persistent shaking.
2. **Try walking forward.** Press ↑, then Space to stop. Check that it moves forward and settles into standing.
3. **Try both turns.** Press A to turn left, Space to stop, then E to turn right. Check that both directions work and that it stops steadily.
4. **Apply one disturbance.** Press Space, then P once. Watch whether it keeps its balance or tries to get up after falling.
5. **End playback.** Keep focus in the terminal and press Q.

P chooses a random direction. To inspect recovery, watch what happens after an actual fall.
Avoid pressing P repeatedly; give the duck time to finish its action. Note any problems with standing, turning, or recovery.

Once loading, training, exporting, and playback work, continue to [chapter 17: Continue training a model](./training-checkpoints).
The next exercise addresses weak turning: change one reward, train briefly, and compare the result with the starting model.

## Troubleshooting {#troubleshooting}

- **`--init-checkpoint` is not recognized:** check that you are in the training directory from step 1 and that its source commit matches.
- **W&B login is requested:** check that both teacher W&B entries in step 2 are `None`.
- **GPU memory runs out:** reduce the environment count from 64 to 32 and retry.
- **NaNs appear in the log:** stop the trial and check for changes to the default rewards, action scale, or model files.
- **Playback does not respond to keys:** focus the terminal that launched the simulator.

::: details Source, model downloads, and intended use

This chapter uses [Pollen Robotics' training source](https://github.com/pollen-robotics/microduck_rl/tree/bae39f5900b318f7e87fc485c30a31213cfa14eb)
and [public training checkpoints](https://huggingface.co/pollen-robotics/microduck-training/tree/64d28ce092253c509b51031ec7ccb53790a00d0d).
The commands pin the download revisions. This VelStand checkpoint is for simulation training exercises.
Its corresponding experimental weights were later replaced after poor physical-robot performance.
The exercise keeps the earlier chapters' default policies intact. See the [licensing notes](../project/licensing) before sharing models;
the official training model repository has not yet stated a redistribution license for the weights.

:::
