# Pick up a block with the beak

Place a block 10 cm in front of the duck. Watch the lower beak open, close around the block and lift it as the duck stands up.

<video src="/media/production/grasp.mp4" controls autoplay muted loop playsinline preload="metadata" style="width:100%;aspect-ratio:16/9;border-radius:12px"></video>

This three-second clip comes from the command below. A CPU is enough. You can run it without ROS 2 or Isaac Sim.

## 1. Set up the model {#setup}

Open a terminal at the project root. With Git, Python 3.12 and an internet connection, run these two commands once.

```bash
./scripts/fetch_upstream.sh
./scripts/setup_mujoco_env.sh
```

The first command downloads the robot, actuator model and policies. The second installs the simulation tools in `work/mujoco_env/`. Stay at the project root for the rest of this page.

## 2. Try the first pickup {#grasp}

Use the default 12 g block directly in front of the duck.

```bash
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --exercise grasp --object-xy 0.10 0 --seed 42 \
  --output work/production/grasp.json
```

The script prints a summary without opening a window. Check the last few lines.

- `held_upright: true` means the duck finished upright with both pads touching the block, more than 2 cm above its starting height and clear of the floor.
- The third number in `object_delta_m` is the vertical displacement in metres. Here it was about `0.192`, or 19.2 cm.
- If `final_contacts` contains only `world`, the block ended on the floor. Watch for a push during the dip or a drop on the way up.

**To watch your own run**, install FFmpeg and run the following on a desktop with OpenGL.

```bash
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --exercise grasp --object-xy 0.10 0 --seed 42 \
  --video work/production/pick.mp4 --output work/production/pick.json
```

Open `work/production/pick.mp4`. Use a new filename for the next recording so the first clip stays intact.

## 3. Move the block 2 cm to the left {#offset}

Keep everything else fixed and change the second coordinate to `0.02`.

```bash
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --exercise grasp --object-xy 0.10 0.02 --seed 42 \
  --output work/production/left.json
```

Both values are in metres. The first sets the forward distance, from `0.07` to `0.13`. The second ranges from `-0.03` to `0.03`, positive to the left. The policy receives the same coordinates used to place the block. This exercise assumes a known object position.

If the beak opens but the block cannot enter, check the collision shapes. A convex hull around the whole jaw fills the gap between the lips. `--exercise grasp` gives each lip a separate contact pad and leaves the gap open. The ordinary walking scene lacks those pads.

## 4. Try other moves {#motion}

Walk forward, then add a left turn. Compare `final_yaw_rad` in the two files to see how the final heading changed.

```bash
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --vx 0.3 --duration 4 --output work/production/forward.json
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --vx 0.3 --yaw-rate 0.6 --duration 4 --output work/production/turn.json
```

**For a kick**, the script places the ball in front of the chosen foot. Try both sides.

```bash
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --exercise kick-left --output work/production/kick-left.json
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --exercise kick-right --output work/production/kick-right.json
```

Look for `kicked_forward`. The chosen foot must touch the ball and the ball must travel more than 3.5 cm forward. Read the first value of `object_delta_m` for the distance.

**For skating**, four passive wheels sit under the feet. Give the duck a forward command and check its displacement over four seconds.

```bash
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --exercise rollers --vx 0.6 --duration 4 \
  --output work/production/rollers.json
```

`--vx` sets the requested velocity. The first two numbers in `final_root_xyz_m` show how far the duck actually moved forward and sideways.

## 5. Who controls the beak? {#mouth}

The walking policy controls the legs, neck and head. Add `--mouth-deg 20` to a walking command and check that `final_mouth_deg` is close to 20°. The pickup policy chooses when to open and close the beak itself.

## 6. Start a walking run {#train}

The replays above run on a CPU. Training needs Linux, an NVIDIA GPU, CUDA and `uv`. This flat-ground task uses the model with the movable beak. Its training directory is separate from the recovery exercises in the preceding chapters.

Run five iterations with 64 environments and save after each iteration. If you run out of GPU memory, change `64` to `32`.

```bash
cd reference/microduck_rl
uv sync --frozen
uv run train Mjlab-Velocity-Flat-MicroDuck \
  --env.scene.num-envs 64 --agent.max-iterations 5 \
  --agent.seed 42 --agent.logger tensorboard \
  --agent.run-name beak-walk --agent.save-interval 1
```

Open the newest directory ending in `_beak-walk` under `logs/rsl_rl/velocity/`. Look for `params/`, `model_0.pt` through `model_4.pt` and an ONNX file named after the directory. Return to the project root and replay that file for four seconds.

```bash
cd ../..
run=$(ls -dt reference/microduck_rl/logs/rsl_rl/velocity/*_beak-walk | head -1)
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --policy "$run/$(basename "$run").onnx" --vx 0.3 --duration 4 --seed 42 \
  --output work/production/mj-training.json
```

After five iterations our duck fell within four seconds. If this happens, the script saves the report and exits with code `1`. Look for `upright_at_end: false` in `mj-training.json`. It means the duck was down when playback ended.

You can also [train walking and beak control in Isaac Lab](../isaac/training#production). Use the same USD to [train continuous forward rolls](#roll).

## 7. Walk along a centerline {#straight}

Watch the dashed yellow line under the duck. Its body sways with each step. The blue lines are 12 cm to either side. Measure the largest sideways deviation of the body center over the whole walk.

<video src="/media/production/walk-lane.mp4" controls muted playsinline preload="metadata" style="width:100%;aspect-ratio:16/9;border-radius:12px"></video>

In this clip the duck walked 2.77 m in 10 seconds and stayed within 3.8 cm of the centerline. To try it, complete step 1 and run `uv sync --frozen` in `reference/microduck_rl` as in step 6. You can skip the five training iterations.

Return to the project root. The first command builds the walking model from the saved parameters. The second records your walk.

```bash
py=reference/microduck_rl/.venv/bin/python
"$py" scripts/train_straight_walk.py --export --out work/production/straight
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --policy work/production/straight/walk.onnx --vx 0.3 --straight \
  --duration 10 --seed 42 --lane --video work/production/lane.mp4 \
  --output work/production/lane.json
```

Open `work/production/lane.mp4`. For a report only, omit `--lane --video work/production/lane.mp4`. Find `peak_lateral_m` in `lane.json`. It measures the largest deviation in meters. The final position alone can hide a detour.

**Try turning off steering.** Repeat the second command without `--straight` and rename the outputs to `free.mp4` and `free.json`. The duck keeps stepping but may drift. With `--straight`, the controller reads position and heading from the simulator 50 times a second and steers back toward the centerline. The colored lines appear only in the recording.

::: details Train the gait yourself

Start with `velstand.onnx`. Keep the hidden layers, insert the beak as joint 10 and match each leg joint by name. You can command the beak separately with `--mouth-deg 20`.

The search tunes 16 numbers. One controls the forward velocity response, five scale the matching pairs of leg joints, and ten adjust the joint angles individually. Each generation tests 24 candidates. Each candidate walks twice, once with the beak closed and steering off, then with the beak open and steering on. The next generation samples around the best four candidates.

```bash
py=reference/microduck_rl/.venv/bin/python
"$py" scripts/train_straight_walk.py --out work/phase3/cem1
"$py" scripts/train_straight_walk.py --refine-from work/phase3/cem1/best.json \
  --seed 21301 --generations 30 --out work/phase3/cem2
```

The first 24 generations produced a stable gait at about 0.23 m/s. For the next 30 generations the weight on mean speed error increased from 5 to 9. Both rounds check drift, tilt and alternating foot support. Read `progress.jsonl` for each generation. The `file` entry in `best.json` names the model selected on separate development trials.

Training and export require fresh directories. To repeat a run, choose new directory names and use them in the remaining commands.

:::

::: details Test stability with fresh seeds

```bash
py=reference/microduck_rl/.venv/bin/python
dir=work/phase3/cem2
model=$("$py" -c 'import json,sys; print(json.load(open(sys.argv[1]))["file"])' "$dir/best.json")
for seed in 35101 46301; do
  "$py" scripts/train_straight_walk.py --evaluate "$dir/$model" --straight \
    --count 64 --seed "$seed" --out "work/phase3/check-$seed-final"
done
```

Each trial varies the servo delay. Beak angles cycle through −5°, 20°, 0° and 10°. Each 10-second trial must cover at least 1.8 m and stay within 12 cm of the centerline. The check also measures progress each second, body height, tilt, heading and changes of support foot. Read `pass_count` in each `evaluation.json`.

| Same 128 trials | Mean distance forward | Stayed between the lines |
| --- | ---: | ---: |
| Original policy, scale 0.9 | 1.28 m | 0 |
| Original policy, scale 1.0 | 1.42 m | 115 |
| Original policy, scale 1.0 with steering | 1.44 m | 128 |
| Trained gait without steering | 2.76 m | 34 |
| Trained gait with steering | 2.82 m | 128 |

Steering kept the original policy on course, but it walked slowly. The trained gait with steering passed all 64 trials in each group. Eight additional 60-second walks averaged 17.10 m forward.

:::

Next, [try the same gait in Isaac Sim](../isaac/policy-playback#straight).

## 8. Start, change speed, turn and stop {#commands}

Watch the feet against the floor tiles. The duck speeds up at 4 seconds and slows down at 7. It turns left, walks straight and turns right. At 22.5 seconds it stops, waits two seconds and sets off again. The simulator runs for 29 seconds without a reset.

<video src="/media/production/walk-commands.mp4" controls muted playsinline preload="metadata" style="width:100%;aspect-ratio:16/9;border-radius:12px"></video>

Use the `walk.onnx` you exported in step 7. Run this from the project root, then open `work/production/course.mp4`.

```bash
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --policy work/production/straight/walk.onnx \
  --maneuver course --mouth-deg 20 --seed 42 \
  --video work/production/course.mp4 --output work/production/course.json
```

To practice one maneuver, replace `course` with a name from the table. Choose new video and report filenames for each run. Without a graphics environment, omit `--video` and its filename.

| `--maneuver` | What to watch |
| --- | --- |
| `restart` | Walk, stop for two seconds with both feet planted, then start again |
| `speed` | Walk at 0.13 m/s, speed up to 0.28 m/s, then return to 0.13 m/s |
| `left` or `right` | Turn 90° while walking, then continue straight on the new heading |
| `mirror` | Turn right first, then left, reversing the order in the video |

Find `summary.motion` in `course.json`. A successful run shows `passed: true`. Expand `segments` to see the measured speed (`mps`), turn angle (`turn_deg`) or stopping distance (`runout_m`). In the video the duck turns 91.2° left and 89.7° right. Both stops take less than 4 cm.

**Why do equal steering commands produce different turns?** We asked the duck to turn for four seconds in each direction at the same nominal rate while walking. It turned an average of 85° left but only 24° right. Foot placement and contact forces affect how far the duck turns on each step. Timing alone gives poor control over the final heading.

The controller checks the heading 50 times per second and adjusts the turn request based on the angle left to go. As the duck exits the bend, it follows a straight line from that point along the new heading. To stop, the controller ramps the forward command down to zero and lets the duck settle. This requires position and heading from the simulator.

::: details Train the ten control parameters

Keep the walking model fixed. Two gains and a feedback term control speed. Two more parameters set the acceleration and braking rates. Left and right turns have separate gains. The last three terms correct heading and lateral error and smooth the steering request. Training adjusts all ten together.

```bash
work/mujoco_env/bin/python scripts/train_walk_commands.py \
  --policy work/production/straight/walk.onnx \
  --seed 81301 --generations 16 --population 16 --out work/phase4/fit
```

Each generation tries 16 sets of parameters. Each set runs both courses, one starting with a left turn and one with a right turn. The four best sets on turning, speed, starts and stops guide the next generation. That gives 512 training runs across 16 generations. Every third generation, eight separate trials help select the best settings. Find the selected values in `best.json` and the individual trials in `progress.jsonl`.

To replay your own result, add `--command-fit work/phase4/fit/best.json` to the first command in this section and choose new filenames. Omit the option to use `assets/walk_commands.json`. If the model check fails, export `walk.onnx` from step 7 again. The short training run in step 6 produces a different model.

:::

::: details Check two fresh sets of conditions

```bash
for seed in 95101 96201; do
  work/mujoco_env/bin/python scripts/train_walk_commands.py \
    --policy work/production/straight/walk.onnx \
    --evaluate assets/walk_commands.json --seed "$seed" --count 64 \
    --out "work/phase4/check-$seed"
done
```

Open `evaluation.json` in both directories and check `summary.passed`. Use a new `--out` directory whenever you repeat training or evaluation. To test your own fit, replace the path after `--evaluate` with `work/phase4/fit/best.json`.

Each group of 64 runs varies servo delay, turn order and beak angle. We allow 0.8 seconds at the start of each moving segment for the speed change, then measure average speed. Stopping distance is the furthest the duck moves from its position when the stop command arrives.

| Same walking model | Full courses passed | Mean turn error | Mean stopping distance |
| --- | ---: | ---: | ---: |
| Direct velocity and turn commands | 0/128 | 35.3° | 2.7 cm |
| Feedback with initial settings | 127/128 | 2.6° | 4.5 cm |
| Feedback with trained settings | 128/128 | 1.6° | 3.9 cm |

With the initial settings, one stop ended 12.8° off course, over the 12° limit. After training, every turn came within 5.2° of 90°. Both feet stayed on the ground throughout the last second of each stop. The script also checks progress on startup, changes of support foot, speed error, lateral drift, body height and tilt. Look for `pass: false` to locate a failed segment.

:::

Next, [run the same course in Isaac Sim](../isaac/policy-playback#commands).

## 9. Get up and keep walking in the original direction {#recovery}

Watch where the beak points. About two seconds in, the duck falls forward. It gets up facing a different way, takes small steps to turn back and walks on. Scrub to the third second to see how it pushes up with its legs.

<video src="/media/production/recovery.mp4" controls muted playsinline preload="metadata" style="width:100%;aspect-ratio:16/9;border-radius:12px"></video>

Use the walking model from step 7. Run this from the project root and open `work/production/front.mp4`. For just the measurements, omit `--video` and its filename.

```bash
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --policy work/production/straight/walk.onnx \
  --recover front --seed 42 --push-seed 42 --mouth-deg 20 \
  --video work/production/front.mp4 --output work/production/front.json
```

Replace `front` with `back`, `left` or `right` to change the direction of the fall. Try `nudge` to see if the duck can stay on its feet after a gentle push. Pick new filenames for each video and report. Change `--push-seed` to vary the timing and force while keeping `--seed` fixed for the actuator delay.

Open `front.json` and look under `summary.recovery`.

| Field | What happened in this clip |
| --- | --- |
| `fallen` | `true`. The duck tilted past 60° and touched the floor with a body part other than its feet. |
| `recovery_s` | It took 1.36 seconds to stand up after the push ended. This includes half a second of steady stance. |
| `final_3s_m` | It walked 60.4 cm in the original direction over the last three seconds. |

Look for `passed` equal to `true`. If `stood_up` is true but `resumed` is false, check `yaw_rad` near the end. The duck may still be facing the wrong way. For a gentle push, look for `fallen` equal to `false` and `passed` equal to `true`.

::: details Train the recovery and balance controller

The walking model can already get up. The tricky part is deciding when to turn and how to step when the duck starts to tip sideways. Keep the walking model fixed and use MuJoCo to tune 11 controller parameters.

```bash
py=work/mujoco_env/bin/python
model=work/production/straight/walk.onnx
"$py" scripts/train_recovery.py --policy "$model" \
  --seed 123401 --out work/phase5/fit
"$py" scripts/train_recovery.py --policy "$model" \
  --balance-from work/phase5/fit/best.json \
  --seed 133701 --out work/phase5/balance-fit
```

The first pass tunes nine settings, including leg and neck motion, how long to wait before turning and how fast to walk through a turn. Each generation tests 16 sets of parameters with four strong pushes and one gentle push per set. The best four guide the next search. That gives 1,040 trials over 13 generations. A separate set of conditions selects the final candidate. See `fit/progress.jsonl` for each generation.

The second pass focuses on sideways steps. When the duck moves sideways faster than 0.23 m/s, the controller reduces the forward command to 0.01 m/s and requests a small step in the direction of the slip. The sideways command is a quarter of the measured lateral speed. Compare 15 new combinations with the original settings in `balance-fit/balance.json`.

If the duck gets stuck on its side, pushing harder can leave it in the same pose. After 0.6 seconds of little change, the controller reduces leg motion to 15% for up to 0.4 seconds and tries again. To see this, replace the corresponding options in the first command with `--recover right --seed 240332 --push-seed 240332 --mouth-deg 10`. Check `retries` in the report.

To replay your own settings, add `--recovery-fit work/phase5/balance-fit/best.json`. The default is `assets/recovery.json`. Choose a fresh `--out` directory for each training or evaluation run and adjust the paths in later commands.

:::

::: details Check the walk after recovery with two new sets of pushes

```bash
for seed in 412701 467301; do
  work/mujoco_env/bin/python scripts/train_recovery.py \
    --policy work/production/straight/walk.onnx \
    --evaluate assets/recovery.json --seed "$seed" --count 32 \
    --out "work/phase5/check-$seed"
done
```

Each group uses 32 seeds and tests five cases per seed. In each `evaluation.json`, look under `summary` for the `passed` count in each direction. To run the original walker, replace `--evaluate assets/recovery.json` with `--baseline` and choose another output directory.

| Same walking model | Fell, got up and walked on | Stayed upright and walked on after a nudge |
| --- | ---: | ---: |
| Walking controller from step 8 | 194/256 | 57/64 |
| Recovery and turning with initial settings | 255/256 | 60/64 |
| Side steps and both rounds of tuning | 256/256 | 64/64 |

The simulator applies a horizontal force to the head for 0.12 seconds. The duck must walk at least 20 cm before the push. A strong push of 11.3–11.7 N must produce a fall in the requested direction, followed by a steady stance within five seconds of release. For a gentle push of 1.35–1.65 N, tilt must stay below about 32° and only the feet may touch the floor.

Both tests check the last three seconds. The duck must advance at least 45 cm in its original direction, cover at least 10 cm in each second and switch support feet at least six times. Heading error must stay within about 20° and sideways drift within 12 cm of the start of those three seconds. The duck can walk on from where it got up without returning to its original line.

Across the two groups in the table, the median time from release to steady stance was 1.56 seconds. The longest was 4.46 seconds.

Retesting the four groups used during tuning gave 510/512 passes for strong pushes and 123/128 for gentle ones. Two recoveries took 5.12 and 5.52 seconds. A gentle push can still make the duck dip too low or take too long to turn back. To see a timeout, try `--recover right --seed 326121 --push-seed 326121 --mouth-deg -5` in the video command and choose fresh output names. Even when the program exits with code 2, you can open the report to see which check failed.

All tests used flat ground in simulation. The controller reads position and orientation from the simulator. Use these forces only in simulation.

:::

Next, [try a forward fall in Isaac Sim](../isaac/policy-playback#recovery).

## 10. Keep rolling or stop after five turns {#roll}

Watch the fifth roll. As the duck comes back up, the program switches to the [walking policy from Step 7](#straight) and sets the speed to zero so the duck stands still.

<video src="/media/production/roll.mp4" controls muted playsinline preload="metadata" style="width:100%;aspect-ratio:16/9;border-radius:12px"></video>

How long can it keep going? We tried 16 starting poses on flat ground in Isaac Lab. The duck rolled 37 times in 50 seconds without a reset in every run. In eight separate tests, it stopped and stood steady after the fifth roll every time.

### Start with a short replay

On Linux with Isaac Lab installed, [generate the 15-joint USD](../isaac/training#production). You’ll need a 14-joint checkpoint that can already roll. We used [model_600.pt from the third round](../isaac/roll-validation). If you don’t have one, start with the [continuous roll exercise](../isaac/continuous-roll).

Open a terminal at the project root. Replace the path on the first line with your checkpoint path and run the remaining commands in the same terminal.

```bash
roll_checkpoint="/path/to/model_600.pt"
export ISAACLAB_DIR="${ISAACLAB_DIR:-$HOME/rlgpu_ws/IsaacLab}"
export MICRODUCK_PROJECT_DIR="$PWD"
export PYTHONPATH="$PWD/source/microduck_isaac_lab:$PWD/work/isaac_python_pkgs${PYTHONPATH:+:$PYTHONPATH}"
isaac="$ISAACLAB_DIR/isaaclab.sh"
q="work/roll-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$q"
test -s work/production/microduck.usdc
test -s reference/policies/v7/roulade.onnx
```

Transfer the roll to the new model. Adding the beak shifts every right-leg action by one position, so the script matches joints by name. Look for `65 obs, 15 actions` in the log and a starting height of 0.125 m.

```bash
"$isaac" -p scripts/export_roll_actor.py \
  --checkpoint "$roll_checkpoint" --out "$q/mentor.onnx"

MICRODUCK_TRAIN_ENVS=512 MICRODUCK_TRAIN_ITERATIONS=151 \
  bash scripts/train_isaac_velocity.sh --profile production_roll \
    --init-policy-onnx "$q/mentor.onnx" --straight-roll \
    --log-root "$q/ppo" --viz none

base=$(find "$q/ppo" -name model_150.pt -print -quit)
test -s "$base" && sha256sum "$base"
```

Replay 12 seconds. At 50 steps per second, 600 steps are enough to see whether the duck can go straight into a second and third turn.

```bash
play_roll () {
  "$isaac" -p scripts/play_isaac_velocity.py --profile production_roll \
    --arena-half-width 25 --device cuda:0 --viz none "$@"
}
play_roll --checkpoint "$base" --num-envs 8 --steps 600 \
  --seed 6031 --reset-perturbation 0.03 --output "$q/short.json"
```

In `short.json`, check that `done_count` is 0 for a run with no resets. Compare `completed_forward_turns` with `max_consecutive_forward_turns`. If both entries for the same duck are 8, it rolled eight times in a row.

::: details What to check if the duck cannot complete a roll

We used the same eight starting poses for each 12-second test. A duck had to finish at least three consecutive turns with no resets. No gap could exceed three seconds, including the time before the first turn and after the last.

| Policy | Passed | What happened |
| --- | ---: | --- |
| Original roulade.onnx | 0/8 | No duck completed a turn |
| Checkpoint 100 trained from the original policy | 0/8 | Total reward rose while the full-turn reward stayed near zero |
| Previously trained 14-joint policy | 4/8 | Some ducks completed eight rolls, others never got started |
| Checkpoint 150 after training on the 15-joint model | 8/8 | All eight ducks completed eight turns |

Find `Episode_Reward/full_turn` in the training log. Leaning forward earns some progress reward. Only a complete rotation earns the full-turn bonus. We ran 151 updates in each round, using 1,024 environments in the first and 512 in the second.

In the second round we started from the trained 14-joint policy and removed a duplicate 0.01 from the normalization divisor. To reduce drift, we enabled `--straight-roll`. The lateral speed penalty changed from −0.2 to −3 and the off-axis angular velocity penalty from −0.01 to −0.03. We added a −3 penalty for axis misalignment.

:::

::: details Reduce sideways drift

A 50-second replay makes drift easier to spot. Try small offsets to hip yaw and roll on both legs. Test nine values per axis, giving 81 pairs with four trials per pair.

```bash
play_roll --checkpoint "$base" --num-envs 324 --steps 2500 \
  --seed 6201 --reset-perturbation 0.03 \
  --heading-sweep 0 0 0.015 --output "$q/coarse.json"
"$isaac" -p scripts/tune_roll_heading.py --checkpoint "$base" \
  --sweep "$q/coarse.json" --out "$q/coarse.pt"
```

Every run must complete at least 34 consecutive rolls and travel at least 15 m without a reset. The script records how far the duck strays at its widest point in each run. It adds the group average to the worst value and picks the pair with the lowest sum.

The first pass printed 0.015 and 0.060 radians. Center the second search on those values, reduce the spacing from 0.015 to 0.004 and run eight trials per pair. Substitute your own first-pass values. Use `$base` both times to avoid applying the offsets twice.

```bash
play_roll --checkpoint "$base" --num-envs 648 --steps 2500 \
  --seed 6349 --reset-perturbation 0.03 \
  --heading-sweep 0.015 0.060 0.004 --output "$q/fine.json"
"$isaac" -p scripts/tune_roll_heading.py --checkpoint "$base" \
  --sweep "$q/fine.json" --out "$q/roll.pt"
model="$q/roll.pt"
```

The selected offsets were 0.027 and 0.060 radians. The script writes both constants into the policy output layer. With the eight poses from seed 6031, mean absolute lateral displacement after 50 seconds fell from 7.74 m to 2.11 m. The duck can still drift sideways.

:::

### Test fresh poses and record video

If you skipped hip adjustment, run `model="$base"` first. Each group uses a fresh seed. Vary each of the three initial orientation angles by up to 0.03 radians and scale joint positions by 99.7% to 100.3%.

```bash
for seed in 8711 9307; do
  play_roll --checkpoint "$model" --num-envs 8 --steps 2500 \
    --seed "$seed" --reset-perturbation 0.03 \
    --output "$q/check-$seed.json" --trace "$q/trace-$seed.json"
done
```

Check that `sustained_roll_passed` is `true` in both reports. The longest gap for each duck appears in `maximum_full_turn_gap_s_per_env`. It includes the time before the first roll and after the last.

Across these 16 runs, the longest gap was 1.58 seconds. The duck traveled an average of 19.05 m forward and finished an average of 2.17 m off course. The largest offset was 7.42 m.

Recording requires FFmpeg with `h264_nvenc`. The first command records 50 seconds of continuous rolling. The second records 14 seconds and needs `work/production/straight/walk.onnx` from [Step 7](#straight).

```bash
play_roll --checkpoint "$model" --num-envs 1 --steps 2500 \
  --video "$q/full.mp4" --screenshot "$q/full.png" --output "$q/full.json"
play_roll --checkpoint "$model" --num-envs 1 --steps 700 --stand-after 5 \
  --video "$q/stop.mp4" --screenshot "$q/stop.png" --output "$q/stop.json"
```

Watch the duck come to a stop in `stop.mp4`. The deliberate stop makes `sustained_roll_passed` return `false`. Instead, check that `finish[0].passed` is `true` in `stop.json`.

The program checks the last two seconds. Body tilt must stay within about 17°, body height must remain at least 9 cm and horizontal drift must stay within 4 cm. Both feet must touch the ground at least 80% of the time.
