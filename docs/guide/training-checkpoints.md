# Continue training a model

The previous chapter covered downloading, a short training run, and playback.
Now use your saved `.pt` model for a tuning exercise: identify one action to improve, change one setting, train briefly, and check whether it helped.
If you have not run training yet, complete [chapter 16](./velstand-v8) first.

Chapters 16 and 17 share the original 14-joint training model in `reference/microduck_rl-training/`. For beak control, see [Pick up a block with the beak](./production).

<div class="md-tutorial-meta" role="list" aria-label="Page overview">
  <div role="listitem"><span>Use</span><strong>The previous chapter's setup</strong></div>
  <div role="listitem"><span>Exercise</span><strong>Adjust the turning reward</strong></div>
  <div role="listitem"><span>Trial length</span><strong>Start with 100 updates</strong></div>
  <div role="listitem"><span>Check</span><strong>Replay both models</strong></div>
</div>

## 1. Choose one specific problem {#sources}

Replay the model you saved in the previous chapter. Write down something you can observe directly,
such as “the duck turns slowly when commanded to turn left.” That is the example used here.
If turning already works well, keep your current settings and choose an exercise based on the problem you actually see.

Starting poses determine what the duck practices, teachers provide example actions, and rewards favor better behavior.
Recovery and turning need different settings, so adjust them separately.

- **Recovery works from only one pose:** check whether training includes side, face-up, and randomized joint poses.
- **Little movement after a fall:** check that the recovery teacher loaded and the recovery settings are enabled.
- **Walking works, but in-place turns are weak:** check the share of in-place exercises and the turning reward. This is the exercise below.
- **Faster turns, but more falls:** check whether the turning reward is too high and whether walking and standing have also worsened.

## 2. Change one training setting {#inputs}

In `reference/microduck_rl-training/`, open `src/mjlab_microduck/tasks/microduck_velstand_env_cfg.py`.
Change just this line from `2.0` to `2.5`:

```python
TRACK_YAW_FINE_WEIGHT = 2.5
```

This gives turning a larger share of the total reward, placing more emphasis on following the requested turn rate.
`2.5` is the setting for this small trial; the comparison below will show whether it helps.
Keep other settings unchanged so you can tell what caused the difference.

### Keep the other turning settings at their defaults

```python
TRACK_YAW_FINE_STD = 0.35
YAW_REMAP_TURN_IN_PLACE_FRACTION = 0.2
YAW_REMAP_TURN_IN_PLACE_MIN_FRAC = 0.2
```

- **Error tolerance of 0.35**: a smaller value requires the actual turn rate to be closer to the target for a high reward.
- **20% in-place turns**: when velocity commands are resampled, some environments specifically practice turning in place.
- **Minimum turn magnitude of 20% of the limit**: these exercises avoid turn commands close to zero.

`ENABLE_ANCHOR_YAW_REMAP=True` adjusts the turning command sent to the walking teacher so it provides more suitable example actions.
This setting is paired with the teacher selected in the previous chapter. Keep it enabled and leave `ENABLE_YAW_FIX=False`.

### For later recovery practice, check the starting poses

```python
ENABLE_WIDE_SPAWNS = True
WIDE_JOINT_RANDOM_PROB = 0.5
WIDE_SO3_PROB = 0.25
WIDE_SIT_PROB = 0.05
```

These settings provide varied fallen poses. Within the fallen initialization branch, 50% randomize joint poses and 25% randomize whole-body orientation.
Separately, 5% of all resets start sitting. Keep these settings initially, observe which poses fail most often, then decide which exercises to increase.

Keep `ENABLE_JOINT_MASKED_TEACHER=True` and `TEACHER_MASK_TILT_DEG=75.0`.
Beyond a 75° body tilt, the recovery teacher temporarily ignores joint positions, joint velocities, and the previous action,
helping it avoid getting stuck in some fallen poses. It returns to the full input as the body rises; the student always receives the full observation.

## 3. Record the change and continue training {#training}

Stay in the training directory, in the same terminal. Replace the first line with the absolute path of the `.pt` file saved in the previous chapter,
then record the input model and configuration changes:

```bash
candidate=/absolute/path/to/your/model_selected.pt
test -f "$candidate" || exit 1
trial="turn-weight-$(date +%Y%m%d-%H%M%S)"
record_dir="$PWD/../../work/training-checkpoints/experiments/$trial"
mkdir -p "$record_dir"
git rev-parse HEAD > "$record_dir/source-commit.txt"
git diff -- src/mjlab_microduck/tasks/distill.py \
  src/mjlab_microduck/tasks/microduck_velstand_env_cfg.py > "$record_dir/changes.patch"
sha256sum "$candidate" > "$record_dir/input.sha256"
```

Run 100 updates, saving a model every 25 updates:

```bash
env -u MICRODUCK_WARM_START uv run train Mjlab-VelStand-Rough-Backlash-MicroDuck \
  --init-checkpoint "$candidate" \
  --env.scene.num-envs 64 --agent.max-iterations 100 \
  --agent.seed 20261030 --agent.logger tensorboard \
  --agent.run-name "$trial" --agent.save-interval 25
```

Use 100 updates for the first tuning trial. Check whether this short run helps before spending more time on it.
The output is still under `logs/rsl_rl/velstand/`; this run's directory name includes `turn-weight-` and a timestamp.
Keep the input model for comparison.

## 4. Export the models before and after training {#export}

Here, `candidate` still points to the input model for this run.
Replace the `after` path with a newly saved `.pt` file from this run, then export both models:

```bash
compare_dir="$PWD/../../artifacts/training-checkpoints/compare-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$compare_dir"
uv run scripts/export.py Mjlab-VelStand-Rough-Backlash-MicroDuck \
  --checkpoint-file "$candidate" --num-envs 1 \
  --onnx-file "$compare_dir/before.onnx"
after=/absolute/path/to/your/new/model_selected.pt
test -f "$after" || exit 1
uv run scripts/export.py Mjlab-VelStand-Rough-Backlash-MicroDuck \
  --checkpoint-file "$after" --num-envs 1 \
  --onnx-file "$compare_dir/after.onnx"
sha256sum "$candidate" "$after" "$compare_dir/"*.onnx > "$compare_dir/models.sha256"
```

The new `compare_dir` contains `before.onnx`, `after.onnx`, and their checksums.
To compare an intermediate checkpoint, run the whole block again with another `after` path.
Each execution creates a new comparison directory.

## 5. Compare actions with the same commands {#evaluation}

Start with an in-place left turn. This block opens the earlier model first.
Watch for about 10 seconds, focus the terminal, and press Q to open the newly trained model:

```bash
for model in before after; do
  uv run scripts/infer_policy.py \
    --scene src/mjlab_microduck/robot/microduck/scene_training_playback.xml \
    --walking "$compare_dir/$model.onnx" \
    --new-cmd-obs --action-scale 1.0 \
    --lin-vel-x 0.0 --ang-vel-z 0.6
done
```

Leave the controls alone during the first comparison so both models receive the fixed command.
Then change `--ang-vel-z 0.6` to `--ang-vel-z -0.6` and run the block again to compare right turns.
Also check:

1. **Standing:** set both velocity options to `0.0` and watch for increased wobbling or falls.
2. **Walking forward:** use `--lin-vel-x 0.15 --ang-vel-z 0.0` and check for steady movement without excessive drift.
3. **Behavior after a fall:** at zero velocity, press P once. After an actual fall, watch whether it gets up or stays stuck.

Use the same scene, actuator settings, and observation time for both models, and save complete recordings.
P generates a random disturbance. Use it to inspect actions, not to calculate a controlled recovery success rate.

Record which turn improved, whether falls increased, and whether walking got worse.
Continue with the new setting if turning improves without a clear regression in the other actions.
If rewards rise but actions get worse, change `TRACK_YAW_FINE_WEIGHT` back to `2.0` and retry from the original input model.
For another run, change the seed, for example to `--agent.seed 20261031`, and check whether the improvement repeats.

## Keep a training record {#provenance}

For each trial, record the observed problem, the setting you changed, the effect on the actions, and whether to keep or undo the change.
For example: “Left turns were weak; raised the turning reward from 2.0 to 2.5; left turns improved but forward walking became less steady; reverted the change.”
That is an example of the record format; use your own playback results.

- `work/training-checkpoints/`: training logs, configuration changes, and notes.
- `artifacts/training-checkpoints/`: exported models, checksums, and recordings.
- `output/`: tutorial companion files prepared for delivery.

## If something goes wrong {#troubleshooting}

For loading, GPU memory, and keyboard problems, see the [previous chapter's troubleshooting notes](./velstand-v8#troubleshooting).
Use `.pt` for continued training and `.onnx` for playback. Reuse the previous chapter's training directory and two teachers;
no historical experiment files are needed.

See the [VelStand configuration](https://github.com/pollen-robotics/microduck_rl/blob/bae39f5900b318f7e87fc485c30a31213cfa14eb/src/mjlab_microduck/tasks/microduck_velstand_env_cfg.py)
for the parameter implementation.
