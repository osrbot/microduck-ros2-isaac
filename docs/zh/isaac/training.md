# 在 Isaac Lab 训练一只会走的鸭

本页运行仓库中的 Isaac Lab 任务，用 PPO 训练平地行走和头部控制。
先跑 5 次更新，检查模型能否保存和回放，再增加训练轮数。

<div class="md-tutorial-meta" role="list" aria-label="本页概览">
  <div role="listitem"><span>短训练检查</span><strong>约 10–30 分钟</strong></div>
  <div role="listitem"><span>正式训练</span><strong>数小时起，视 GPU 而定</strong></div>
  <div role="listitem"><span>需要环境</span><strong>Isaac Sim + Isaac Lab</strong></div>
  <div role="listitem"><span>最终产物</span><strong>checkpoint、曲线和回放图</strong></div>
</div>

<div class="md-tutorial-goals">
  <strong>走完这页，你会亲手完成</strong>
  <ul>
    <li>启动 <code>Isaac-MicroDuck-Velocity-Flat-v0</code> 原生任务；</li>
    <li>跑完 5 次更新，并确认 checkpoint 已保存；</li>
    <li>用 TensorBoard 查看奖励和训练曲线；</li>
    <li>重新加载最新 checkpoint，产出 JSON 报告和回放截图；</li>
    <li>结合奖励曲线和回放动作，判断是否继续训练。</li>
  </ul>
</div>

<div class="md-terminal-map" role="list" aria-label="终端分工">
  <div role="listitem"><strong>终端 A</strong><p>训练进程。正式训练时一直保留，用来观察 stage 和错误。</p></div>
  <div role="listitem"><strong>终端 B</strong><p>TensorBoard。训练开始后再开，不会打断终端 A。</p></div>
  <div role="listitem"><strong>回放窗口</strong><p>训练结束后启动；检查模型加载和动作表现。</p></div>
</div>

<div class="md-command-steps">
  <strong>先开终端 A，终端 B 先不用急</strong>
  <p>按 <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>T</kbd> 打开终端 A，<code>cd</code> 到仓库根目录。A 从预检一直负责训练；等正式训练开始后，再按 <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>N</kbd> 打开终端 B 跑 TensorBoard。</p>
</div>

<div class="md-step-kicker"><strong>终端 A · 按 Ctrl + Alt + T 打开</strong></div>

## 1. 先做环境预检 {#先做环境预检}

训练任务不需要 ONNX Runtime，但需要正常的 Isaac Sim、Isaac Lab 和 CUDA。先运行：

```bash
export ISAACLAB_DIR=/path/to/IsaacLab
nvidia-smi
test -x "${ISAACLAB_DIR:-$HOME/rlgpu_ws/IsaacLab}/isaaclab.sh" && echo "Isaac Lab launcher: OK"
```

如果 Isaac Lab 正好位于 `~/rlgpu_ws/IsaacLab`，可以省略 `export`，脚本会使用默认路径。多 GPU 主机
默认使用 `cuda:0`；第一次不要同时开其他 Isaac Sim 窗口。

<div class="md-checkpoint">
  <strong>预检通过再开训练</strong>
  <p>GPU 能被驱动识别，并且终端打印 <code>Isaac Lab launcher: OK</code>。路径检查失败时，修正 <code>ISAACLAB_DIR</code> 后再试。</p>
</div>

<div class="md-step-kicker"><strong>终端 A · 先跑 5 轮</strong></div>

## 2. 跑 5 轮短训练 {#跑-5-轮短训练}

```bash
./scripts/train_isaac_velocity.sh
```

按 <kbd>Enter</kbd> 后提示符不会返回。终端还在持续输出、GPU 仍有占用时，不要再次执行训练命令。
第一次创建 64 个环境可能在某个阶段停留几分钟，先看 stage 有没有继续推进。

脚本默认创建 64 个并行环境、训练 5 次更新。启动阶段会比较慢，终端依次出现这些标记：

```text
MICRODUCK_TRAIN_STAGE=creating_environment
MICRODUCK_TRAIN_STAGE=wrapping_environment
MICRODUCK_TRAIN_STAGE=creating_runner
MICRODUCK_TRAIN_STAGE=learning
MICRODUCK_TRAIN_STAGE=saving
MICRODUCK_TRAIN_STAGE=complete
```

中间会打印左右脚接触传感器信息和每次 PPO 更新的数据。等到 `complete` 出现后，再检查保存的模型。

::: tip 先确认训练流程跑通
这 5 次更新用来检查环境、PPO 更新和模型保存。动作通常还不稳定，后面会增加训练轮数并回放检查步态。
:::

显存紧张时，可以先用本项目已经跑过的最小配置检查一次：

```bash
MICRODUCK_TRAIN_ENVS=16 \
MICRODUCK_TRAIN_ITERATIONS=1 \
./scripts/train_isaac_velocity.sh
```

<div class="md-checkpoint">
  <strong>训练进程这一关通过</strong>
  <p>终端没有 traceback，并以 <code>MICRODUCK_TRAIN_STAGE=complete</code> 收尾。若提前退出，先查看最后一段错误日志；显存不足时降低环境数后重试。</p>
</div>

<div class="md-step-kicker"><strong>终端 A · 检查文件</strong></div>

## 3. 检查保存的模型和参数 {#检查保存的模型和参数}

每次训练会创建带时间戳的 run 目录：

```text
work/isaac_training/logs/rsl_rl/microduck_velocity_flat/YYYY-MM-DD_HH-MM-SS/
```

列出最新 checkpoint：

```bash
find work/isaac_training/logs/rsl_rl/microduck_velocity_flat \
  -name model_final.pt -type f -print | sort | tail -n 1
```

对应目录中应至少包含：

```text
model_final.pt
training_summary.json
params/env.yaml
params/agent.yaml
```

`training_summary.json` 记录环境数、iteration、设备、耗时和 checkpoint 路径。用它核对本次运行是否按预期完成；动作效果在回放中检查。

<div class="md-checkpoint">
  <strong>文件这一关通过</strong>
  <p><code>model_final.pt</code> 与 <code>training_summary.json</code> 位于同一个新 run 目录，而且文件不是空的。确认保存成功后，再增加环境数和训练轮数。</p>
</div>

<div class="md-step-kicker"><strong>终端 A + 终端 B</strong></div>

## 4. 开始一次正式实验 {#开始一次正式实验}

不要直接照抄最大参数。根据显存从 64、256、512 个环境逐步上调，确认一档稳定后再增加。下面是完整
实验的示例预算，不是所有显卡都适合：

```bash
MICRODUCK_TRAIN_ENVS=1024 \
MICRODUCK_TRAIN_ITERATIONS=4000 \
./scripts/train_isaac_velocity.sh
```

训练启动并进入 `learning` 后，把终端 A 留着。按
<kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>N</kbd> 新开终端 B，`cd` 到仓库根目录后运行：

```bash
tensorboard --logdir work/isaac_training/logs/rsl_rl/microduck_velocity_flat
```

终端 B 会打印一个地址，通常是 `http://localhost:6006/`。按住 <kbd>Ctrl</kbd> 点击地址，或复制到同一台
Ubuntu 电脑的浏览器。TensorBoard 会一直运行；看完后回到终端 B 按 <kbd>Ctrl</kbd>+<kbd>C</kbd> 关闭。

打开 TensorBoard 给出的本地地址，重点看：

- 总奖励是否在较长区间内上升，而不是偶尔尖峰；
- 每次回合的持续时间是否增加，摔倒和重置是否减少；
- 速度跟踪项是否改善；
- 相邻动作变化的惩罚是否明显增大；
- 不同随机种子或多次训练的趋势是否一致。

如果显存不足，先降低 `MICRODUCK_TRAIN_ENVS`；如果 reward 上升但姿态越来越抖，别继续堆 iteration，
先回放策略并检查 reward 是否鼓励了错误动作。

<div class="md-step-kicker"><strong>训练结束后 · 仓库根目录</strong></div>

## 5. 回放保存的模型 {#回放保存的模型}

```bash
./scripts/play_isaac_velocity.sh
```

包装脚本会自动选择最新 `model_final.pt`，默认运行 1 个环境、200 步，并生成：

```text
artifacts/isaac/velocity_playback.json
artifacts/isaac/velocity_playback.png
```

终端最后应看到：

```text
MICRODUCK_PLAYBACK_STAGE=inference-complete
MICRODUCK_PLAYBACK_STAGE=screenshot-complete
MICRODUCK_PLAYBACK_STAGE=complete
```

<div class="md-result-label">真实运行截图 · checkpoint 回放命令完成后</div>

<figure class="md-doc-figure">
  <div class="md-doc-image-stage"><img src="/images/isaac-training-playback.webp" alt="MicroDuck 原生 Isaac Lab 一轮 smoke checkpoint 的干净回放画面" width="960" height="720" loading="lazy"></div>
  <figcaption><strong>短训练后的模型回放。</strong>这个模型只训练了 1 轮，姿态尚未稳定。正式训练后，结合连续回放和训练曲线判断步态。</figcaption>
</figure>

想指定某个 checkpoint：

```bash
./scripts/play_isaac_velocity.sh \
  --checkpoint /path/to/model_final.pt
```

想延长回放：

```bash
MICRODUCK_PLAY_STEPS=1000 ./scripts/play_isaac_velocity.sh
```

这两种回放一次只选一种。GUI 还开着时先等它结束，或在终端按 <kbd>Ctrl</kbd>+<kbd>C</kbd> 后再换命令，
不要同时开两个 Isaac 回放抢显卡。

回放脚本检查数值是否正常、左右脚接触传感器是否连接，并保存截图。
请同时观察连续动作：能否前进、是否频繁摔倒、关节是否明显抖动。

## 任务包含哪些训练目标

任务名是 `Isaac-MicroDuck-Velocity-Flat-v0`，当前版本专注于平地速度和头部姿态：

- 14 个关节位置动作；
- 61 维观测，与公开策略家族保持同样顺序；
- 前后、横移、转向与 4 个头部命令；
- 单脚支撑、脚底打滑、速度/头部跟踪、摔倒重置与动作平滑奖励；
- 推扰动、质量与摩擦随机化；
- RSL-RL PPO，actor/critic 为小型 MLP。

61 维里还保留 6 个 body command 槽位，但第一版没有 body-pose tracking reward。它们是接口占位，
并未包含身体位姿跟踪目标。本页的原生任务负责平地行走与头部控制；踢球、坐起、低头碰地等公开策略可以在[多动作游乐场](./playground)回放。
接下来的[连续翻滚实战](./continuous-roll)使用独立的翻滚训练配置，讲解从策略热启动到奖励调试、选模和录制的完整过程。

::: tip 进阶：MuJoCo 模型训练
[第 16 章](../guide/velstand-v8)带你下载模型、训练和回放，
[第 17 章](../guide/training-checkpoints)接着讲调参和动作对比。
这两章使用 MuJoCo/mjlab，环境和模型与本页的 Isaac Lab 任务不同。
:::

## 常见问题

| 现象 | 处理顺序 |
| --- | --- |
| `Isaac Lab launcher not found` | 检查 `ISAACLAB_DIR`，确认目录里有可执行的 `isaaclab.sh` |
| CUDA out of memory | 先把 `MICRODUCK_TRAIN_ENVS` 降到 16 或 64 |
| 训练有 iteration，但没有 checkpoint | 查看保存阶段的错误日志，确认出现 `saving` 和 `complete` |
| TensorBoard 没有曲线 | 检查 logdir 是否指向 `microduck_velocity_flat`，并刷新 run |
| 回放提示没有 `model_final.pt` | 训练尚未完整保存，或 `--checkpoint` 路径写错 |
| 奖励上升但动作很抖 | 回放连续动作，检查 action-rate 与任务 reward，不要只继续加轮数 |

## 换成带鸭嘴的模型 {#production}

先完成[模型准备](../guide/production#setup)，在项目根目录生成 USD。行走和[连续前滚翻](../guide/production#roll)都用这个文件。

```bash
work/mujoco_env/bin/python scripts/export_production_usd.py
work/mujoco_env/bin/python scripts/inspect_usd.py --production \
  --usd work/production/microduck.usdc \
  --output work/production/usd.json
```

确认 `all_checks_ok` 为 `true`。在安装了 Isaac Lab 的 Linux 电脑上，用 16 个环境训练 5 轮，再回放刚保存的模型。

```bash
MICRODUCK_TRAIN_ENVS=16 MICRODUCK_TRAIN_ITERATIONS=5 \
  ./scripts/train_isaac_velocity.sh --profile production

MICRODUCK_PLAY_OUTPUT="$PWD/work/production/play.json" \
MICRODUCK_PLAY_SCREENSHOT="$PWD/work/production/play.png" \
  ./scripts/play_isaac_velocity.sh --profile production --headless
```

回放会从 `work/isaac_training/logs/rsl_rl/microduck_velocity_production/` 读取最新的 `model_final.pt`。要录视频，先装好 FFmpeg，在回放命令末尾加上 `--video work/production/play.mp4`。

打开 `work/production/play.json`，看 `initial_root_height_m` 和 `done_count`。这次鸭子从 0.125 米高的位置开始，200 步里重置了 4 次。5 轮足够检查训练、保存和回放，鸭子还没学会稳定行走。

鸭嘴多了位置、速度和上一次动作三个观测值。最后再加一个目标角度，输入从 61 个数变成 65 个，输出从 14 个变成 15 个。训练时每隔 2 到 5 秒换一次角度，范围是 −5° 到 30°。先把跟踪奖励的权重设为 0.5，让行走仍是主要目标。

## 能直接上真机吗？

当前模型用于仿真实验，执行器采用 implicit-PD 近似。部署到实体机器人前，还需要适配 BAM XL330 的电气、摩擦、饱和、
电池、齿隙与通信延迟，完成模型导出、限位保护和硬件测试。

<div class="md-page-complete">
  <strong>第一轮训练跑完了。</strong>
  <p>你已经跑过短训练、看过 TensorBoard，也回放了 checkpoint。下一页先看连续前滚翻的视频，再亲手走一遍训练、调参和验收。</p>
</div>
