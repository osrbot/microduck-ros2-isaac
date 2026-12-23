# 让 MicroDuck 在 Isaac Sim 里走起来

这部分假设电脑里已经安装 Isaac Sim 和 Isaac Lab。USD 已经在仓库里；下面只需要下载公开策略，
并在项目目录准备 ONNX Runtime。随后运行行走策略，并保存运行报告。

<div class="md-tutorial-meta" role="list" aria-label="本页概览">
  <div role="listitem"><span>预计时间</span><strong>15–25 分钟</strong></div>
  <div role="listitem"><span>执行位置</span><strong>仓库根目录</strong></div>
  <div role="listitem"><span>需要窗口</span><strong>终端 + Isaac Sim</strong></div>
  <div role="listitem"><span>完成结果</span><strong>公开策略持续运行并有报告</strong></div>
</div>

<div class="md-tutorial-goals">
  <strong>这页会完成</strong>
  <ul>
    <li>准备公开策略和项目本地 ONNX Runtime；</li>
    <li>运行 60 秒行走策略，并识别正常进度输出；</li>
    <li>再跑一次 10 秒 headless 自检，留下 JSON 结果。</li>
  </ul>
</div>

<div class="md-command-steps">
  <strong>这页只需要终端 A</strong>
  <p>按 <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>T</kbd> 打开终端，<code>cd</code> 到仓库根目录。GUI 回放、站立策略和 headless 自检要依次运行；前一个结束或按 <kbd>Ctrl</kbd>+<kbd>C</kbd> 停止后，才能启动下一个。</p>
</div>

<div class="md-step-kicker"><strong>终端 A · 仓库根目录</strong></div>

先用仓库自带的模型试走一遍。想看鸭嘴跟着指令张开，可以直接跳到[带鸭嘴的回放](#beak)。

## 1. 准备策略运行环境 {#_1-准备策略运行环境}

在仓库根目录运行：

```bash
./scripts/fetch_upstream.sh
export ISAACLAB_DIR=/path/to/IsaacLab
./scripts/setup_isaac_python_env.sh
```

如果 Isaac Lab 正好在默认的 `~/rlgpu_ws/IsaacLab`，可以省略 `ISAACLAB_DIR`。

<div class="md-checkpoint">
  <strong>依赖准备完成</strong>
  <p><code>reference/policies/v7/</code> 中已有公开策略，<code>work/isaac_python_pkgs/onnxruntime</code> 目录存在。后面再玩不用重复下载。</p>
</div>

<div class="md-step-kicker"><strong>终端保持运行 · GUI 回放</strong></div>

## 2. 运行行走策略 {#_2-运行行走策略}

在带图形桌面的 Linux 中运行：

```bash
./scripts/run_isaac_policy.sh \
  --duration 60 \
  --vx 0.3 \
  --action-scale 0.9 \
  --follow-camera \
  --viz kit
```

按 <kbd>Enter</kbd> 后终端会持续打印日志，提示符不会马上回来。第一次加载 Kit 扩展可能需要几分钟，
不要因为窗口还没出现就重复执行同一条命令。

Isaac Sim 会打开，把 MicroDuck 放到地面上，然后运行行走策略，镜头会跟随机器人。仿真速度可能
比真实时间慢，终端每五个仿真秒会输出一次进度。

进度行如 `Rollout progress: sim=5.0/60.0s`，表示已运行 5 秒仿真。窗口打开后，检查机器人是否落在地面、关节是否持续运动、镜头是否跟随，以及终端是否报错。

<div class="md-result-label">真实运行截图 · 行走策略开始后</div>

<figure class="md-doc-figure">
  <div class="md-doc-image-stage"><img src="/images/isaac-action-walk.webp" alt="MicroDuck 在 Isaac Sim 中实际回放公开行走策略" width="1200" height="750" loading="lazy"></div>
  <figcaption><strong>行走策略运行画面。</strong>观察关节运动和行进方向，同时检查终端是否有报错。</figcaption>
</figure>

<div class="md-checkpoint">
  <strong>行走回放通过</strong>
  <p>进度能走到 60 秒，关节持续更新，进程正常退出并写入报告。接着观察行进方向和身体姿态，判断动作是否稳定。</p>
</div>

## 边走边张嘴 {#beak}

等上一次回放退出。按照[模型准备步骤](./training#production)生成 `microduck.usdc`，跑到 `all_checks_ok` 为 `true` 就可以回来。下面用现成的行走策略，单独把鸭嘴设为 20°。

```bash
./scripts/run_isaac_policy.sh \
  --usd work/production/microduck.usdc \
  --policy reference/policies/walking/velstand.onnx \
  --duration 15 --vx 0.3 --action-scale 0.9 --mouth-deg 20 \
  --follow-camera --viz kit --print-state \
  --output work/production/walk-open.json
```

看鸭子走动时下嘴有没有保持张开。15 秒仿真结束后，打开 `walk-open.json`，在 `summary` 中找到 `final_mouth_deg` 和 `upright_at_end`。这次回放结束时鸭嘴张开 20.42°，鸭子仍站着，路线向左偏了。

## 沿直线走一分钟 {#straight}

先[导出行走模型](../guide/production#straight)，再按上面的步骤生成 `microduck.usdc`。回到项目根目录运行下面的命令。

```bash
./scripts/run_isaac_policy.sh \
  --usd work/production/microduck.usdc \
  --policy work/production/straight/walk.onnx \
  --straight --vx 0.3 --duration 60 \
  --output work/production/straight-isaac.json
```

想看动作，末尾加 `--follow-camera --viz kit`。这次走了 15.63 米，身体中心最远偏离中线 4.0 厘米。要转弯时，先去掉 `--straight`，再给 `--yaw-rate`。

如果你用的是[原生导入的 USD](../reference/upstream-alignment#sim-comparison)，把 `--usd` 改成 `assets/isaac/robot_groundcontact/robot_groundcontact.usda`，把 `--vx` 改成 `0.2`，另取一个报告名。这个模型用 0.3 时曾偏出 16.9 厘米。用 0.2 连走一分钟，前进 13.47 米，最大偏移 9.4 厘米。

## 连走两个直角弯，再停下起步 {#commands}

先在 [MuJoCo 里试完起停和转弯](../guide/production#commands)。保留上面用到的行走模型和直接导出的 USD。运行这条命令，让镜头跟着鸭子走完 29 秒的路线。

```bash
./scripts/run_isaac_policy.sh \
  --usd work/production/microduck.usdc \
  --policy work/production/straight/walk.onnx \
  --maneuver course --follow-camera --viz kit --print-state \
  --output work/production/course-isaac.json
```

看终端里的 `time_s`。到 9.5 秒开始左转，16 秒开始右转。到 22.5 秒，观察它收住脚步，等两秒再走。窗口渲染可能比仿真时钟慢。只想检查结果，可以去掉 `--follow-camera --viz kit --print-state`。

打开 `course-isaac.json`，看 `summary.motion.segments`。这次无界面回放左转 92.2°、右转 89.5°。改用 `--maneuver mirror --mouth-deg 20` 并换个报告名，鸭子张嘴先右转了 88.7°，再左转了 86.7°。

如果右转后还在拐，先看 `yaw_request`。我们第一次试时，这个值一直卡在 −1.4，4 秒只转了 63°。把 Isaac 里的转向指令上限调到 2.15，同样条件下转了约 88°。脚本已分别设置两个仿真器的上限，MuJoCo 仍用 1.4。这里检查的是直接导出的 `microduck.usdc`。

## 前倒、起身，接着往前走 {#recovery}

先在 [MuJoCo 里试一次前倒](../guide/production#recovery)。这里沿用上面的 USD 和行走模型。运行后盯住鸭嘴，看看鸭子站起来后朝哪个方向走。

```bash
./scripts/run_isaac_policy.sh \
  --usd work/production/microduck.usdc \
  --policy work/production/straight/walk.onnx \
  --recover front --push-seed 2026 --mouth-deg 0 \
  --follow-camera --viz kit --print-state \
  --output work/production/recovery-isaac.json
```

看终端里的仿真时间 `time_s`。到 1.76 秒，程序向前推鸭子，1.88 秒撤力。这次回放中，鸭子在撤力后 1.78 秒站稳，最后 3 秒向前走了 54.5 厘米。

打开 `recovery-isaac.json`，在 `summary.recovery` 里先看 `fallen`，再看 `stood_up` 和 `resumed`。想换方向，把 `front` 改成 `back`、`left` 或 `right`，同时改掉报告名。也可以用 `nudge` 试一下轻推。

**鸭子继续走了，为什么还显示没通过？** 这段 Isaac 脚本用身体姿态和高度判断倒地。倾角连续 3 次达到 60°，而且身体中心最低处低于 9 厘米，才计一次倒地。用上面的条件改成 `left` 时，鸭子倾斜约 96°，最低仍有 10.5 厘米。它接着往前走了，这次只记录为恢复行走。MuJoCo 还会读取脚和身体的触地情况，两边的结果分开看。

## 可选：运行站立策略

先等 60 秒行走回放正常结束；想提前结束，就在终端 A 按 <kbd>Ctrl</kbd>+<kbd>C</kbd>，等提示符回来再运行：

```bash
./scripts/run_isaac_policy.sh \
  --policy reference/policies/v7/alpha_stand.onnx \
  --duration 30 \
  --action-scale 1.0 \
  --follow-camera \
  --viz kit
```

<div class="md-step-kicker"><strong>终端 · Headless 自检</strong></div>

## 3. 运行无界面检查 {#_3-运行无界面检查}

先确认 GUI 回放已经退出，下面的命令适合快速检查环境：

```bash
./scripts/run_isaac_policy.sh \
  --duration 10 \
  --vx 0.3 \
  --action-scale 0.9 \
  --headless
```

运行结束后会把简单结果写到 `artifacts/isaac/policy_rollout.json`。普通教程不需要阅读这个文件，
只有排查问题时才用得上。

检查文件已经生成：

```bash
test -s artifacts/isaac/policy_rollout.json \
  && echo "Policy rollout report: OK"
```

看到 `Policy rollout report: OK` 后，可以打开报告检查运行时长和姿态。没有输出时，回看上一条回放命令的日志，检查是否提前退出。

## 回放时 Isaac Sim 崩溃

- 通过 `run_isaac_policy.sh` 启动，不要直接运行 Python 文件。包装脚本会在需要时只选择一个
  NVIDIA Vulkan 设备。
- 开始新任务前先关闭其他 Isaac Sim 窗口。
- 先用空场景确认 NVIDIA 驱动、Vulkan 和 Isaac Sim 本身可以稳定运行。
- 尝试无界面命令。如果 headless 正常而 GUI 崩溃，问题更可能在渲染或桌面会话。
- GPU 环境变量和进一步检查见[故障排查](/zh/troubleshooting)。

::: details 高级设置
包装脚本默认使用 `cuda:0`。多 GPU 主机确实需要时可以覆盖：

```bash
export MICRODUCK_ISAAC_DEVICE=cuda:0
export MICRODUCK_VULKAN_ICD=/etc/vulkan/icd.d/nvidia_icd.json
export MICRODUCK_ISAAC_ACTIVE_GPU=0
```

这里的行走策略读取 61 个数值，控制头颈和两条腿的 14 个关节。物理频率为 200 Hz，策略推理频率为
50 Hz。这些信息在修改运行器时有用，第一次回放时不用先理解。
:::


起身与转向的训练方法见[第 16 章](../guide/velstand-v8)。

::: details 模型与策略来源
本页使用 `reference/policies/v7/` 中的 `alpha_walking.onnx` 和 `alpha_stand.onnx`，
配合仓库自带 USD。具体版本见[模型与源码版本](../reference/upstream-alignment)。
:::

<div class="md-page-complete">
  <strong>鸭子已经会走了。</strong>
  <p>窗口运行和无界面运行都试过了。下一页把公开的几种动作都交给键盘。</p>
</div>
