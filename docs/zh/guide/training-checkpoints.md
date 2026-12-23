# 用现成模型继续训练

上一章已经完成下载、短训练和回放。接下来用保存的 `.pt` 模型做一次调参练习：
发现一个动作问题，只改一个参数，训练一小段，再看改动有没有用。
还没跑过训练的读者，先完成[第 16 章](./velstand-v8)。

这两章共用 `reference/microduck_rl-training/` 和原来的 14 关节训练模型。要练带鸭嘴的动作，直接看[用鸭嘴叼起方块](./production)。

<div class="md-tutorial-meta" role="list" aria-label="本页概览">
  <div role="listitem"><span>接着使用</span><strong>上一章的训练环境</strong></div>
  <div role="listitem"><span>本次练习</span><strong>调整转向奖励</strong></div>
  <div role="listitem"><span>试训长度</span><strong>先做 100 次更新</strong></div>
  <div role="listitem"><span>检查方法</span><strong>修改前后分别回放</strong></div>
</div>

## 1. 先选一个具体问题 {#sources}

先回放上一章保存的模型，写下一个能直接观察的问题，例如“给了左转指令，身体转得很慢”。
本章用这个问题示范调参。若你的模型转向已经正常，就先保留当前设置，按实际出现的问题选择练习。

训练时，初始姿态决定鸭子练什么，教师提供参考动作，奖励告诉它哪些动作更好。
起身和转向需要的设置不同，先分开调整。

- **只会从一种姿态起身**：检查是否练过侧躺、仰卧和随机关节姿态。
- **倒下后几乎不动**：先检查起身教师是否加载成功、起身设置是否开启。
- **能走，但原地转向不明显**：检查原地转向练习的比例和转向奖励。本章接着做这一项。
- **转得快了，却更容易摔倒**：检查转向奖励是否过高，同时看看行走和站立有没有退步。

## 2. 只改一个训练参数 {#inputs}

在 `reference/microduck_rl-training/` 中打开
`src/mjlab_microduck/tasks/microduck_velstand_env_cfg.py`。这次只把下面这一行从 `2.0` 改为 `2.5`：

```python
TRACK_YAW_FINE_WEIGHT = 2.5
```

它提高了转向奖励在总奖励中的比重，让模型更重视跟随目标转速。`2.5` 是这次小范围试验的设置，效果要看后面的对照。
保持其他设置不变，方便判断变化来自哪里。

### 转向参数先保持默认

```python
TRACK_YAW_FINE_STD = 0.35
YAW_REMAP_TURN_IN_PLACE_FRACTION = 0.2
YAW_REMAP_TURN_IN_PLACE_MIN_FRAC = 0.2
```

- **误差范围 0.35**：数值越小，实际转速越要接近目标，才能获得高奖励。
- **原地转向练习占 20%**：重新生成速度指令时，安排一部分环境专门练原地转向。
- **最小转向幅度为上限的 20%**：避免这些练习总是收到接近零的转向指令。

`ENABLE_ANCHOR_YAW_REMAP=True` 会调整行走教师接收的转向指令，让它提供更合适的参考动作。
这套设置与上一章选用的教师配套，先保留它，同时保持 `ENABLE_YAW_FIX=False`。

### 以后练起身时，再看初始姿态

```python
ENABLE_WIDE_SPAWNS = True
WIDE_JOINT_RANDOM_PROB = 0.5
WIDE_SO3_PROB = 0.25
WIDE_SIT_PROB = 0.05
```

这些设置让鸭子练习不同的倒地姿态：在倒地初始化的分支中，50% 随机化关节姿态，25% 随机化整个身体的朝向。
另外，所有重置中的 5% 从坐姿开始。先保留这些设置，观察哪一种姿态最容易失败，再决定增加哪类练习。

保留 `ENABLE_JOINT_MASKED_TEACHER=True` 和 `TEACHER_MASK_TILT_DEG=75.0`。
身体倾斜超过 75° 时，起身教师暂时忽略关节位置、关节速度和上一帧动作，减少在某些倒地姿态中卡住的情况。
身体抬起来后，教师恢复使用完整输入；学生始终接收完整观测。

## 3. 保存改动，再继续训练 {#training}

仍在训练目录、同一个终端中操作。把第一行改为上一章保存的 `.pt` 文件绝对路径，记录输入模型和参数改动：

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

接着运行 100 次更新，每 25 次保存一次模型：

```bash
env -u MICRODUCK_WARM_START uv run train Mjlab-VelStand-Rough-Backlash-MicroDuck \
  --init-checkpoint "$candidate" \
  --env.scene.num-envs 64 --agent.max-iterations 100 \
  --agent.seed 20261030 --agent.logger tensorboard \
  --agent.run-name "$trial" --agent.save-interval 25
```

100 次更新是第一次调参试验的长度。先看这段训练有没有带来改善，再决定是否继续加时。
输出仍在 `logs/rsl_rl/velstand/`，本次目录名包含 `turn-weight-` 和时间戳。
保留输入模型，比较时还要用到它。

## 4. 导出修改前后的模型 {#export}

下面的 `candidate` 仍指向本次训练的输入模型。把 `after` 那一行换成本次新保存的 `.pt` 文件路径，分别导出两个模型：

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

`compare_dir` 中会生成 `before.onnx`、`after.onnx` 和文件校验值。
要比较中途保存的模型，可以再次执行整段命令，换一个 `after` 路径；每次都会创建新的目录。

## 5. 用相同指令比较动作 {#evaluation}

先比较原地左转。下面会先打开修改前的模型；观察约 10 秒后，把焦点放回终端，按 Q，程序就会打开修改后的模型：

```bash
for model in before after; do
  uv run scripts/infer_policy.py \
    --scene src/mjlab_microduck/robot/microduck/scene_training_playback.xml \
    --walking "$compare_dir/$model.onnx" \
    --new-cmd-obs --action-scale 1.0 \
    --lin-vel-x 0.0 --ang-vel-z 0.6
done
```

第一轮保持键盘不动，只看固定指令下的动作。然后将 `--ang-vel-z 0.6` 改成 `--ang-vel-z -0.6`，重新执行，比较右转。
还要检查三项：

1. **站立**：把两个速度都设为 `0.0`，看是否更容易晃动或摔倒。
2. **直行**：使用 `--lin-vel-x 0.15 --ang-vel-z 0.0`，看能否正常前进、是否明显跑偏。
3. **跌倒后的动作**：零速度下按一次 P，观察实际跌倒后的过程，看是否仍会起身、有没有长时间卡住。

对两个模型使用同样的场景、执行器设置和观察时长，分别保留完整回放。
P 产生随机扰动，这一项用于观察动作，不能据此计算严格的起身成功率。

记录哪个方向更好、有没有多摔、走路是否退步。转向改善且其他动作没有明显退步，再继续围绕这个设置训练。
奖励曲线升高但动作变差时，把 `TRACK_YAW_FINE_WEIGHT` 改回 `2.0`，从原来的输入模型重试。
再做一轮时换一个随机种子，例如 `--agent.seed 20261031`，检查改善能否再次出现。

## 保存自己的训练记录 {#provenance}

每次试训写清楚四件事：看到了什么问题、改了哪一项、动作有什么变化、下一步保留还是撤回。
例如：“左转不明显；转向奖励从 2.0 调到 2.5；左转改善但直行更晃；撤回改动。”这只是记录格式，结果以自己的回放为准。

- `work/training-checkpoints/`：训练日志、参数修改和文字记录。
- `artifacts/training-checkpoints/`：导出的模型、校验值和动作回放。
- `output/`：整理好、准备交付的教程配套文件。

## 遇到问题时 {#troubleshooting}

加载、显存和按键问题见[上一章的排错说明](./velstand-v8#troubleshooting)。
继续训练要用 `.pt`，回放才使用 `.onnx`。所有步骤都沿用上一章的训练目录和两个教师，无需另外寻找历史实验文件。

参数实现见 [VelStand 配置](https://github.com/pollen-robotics/microduck_rl/blob/bae39f5900b318f7e87fc485c30a31213cfa14eb/src/mjlab_microduck/tasks/microduck_velstand_env_cfg.py)。
