# 用鸭嘴叼起方块

把一个小方块放在鸭子正前方 10 厘米。看它低头、张嘴、夹住方块，再抬头站稳。

<video src="/media/production/grasp.mp4" controls autoplay muted loop playsinline preload="metadata" style="width:100%;aspect-ratio:16/9;border-radius:12px"></video>

这段 3 秒回放来自下面的命令。用 CPU 就能跑，不需要安装 ROS 2 或 Isaac Sim。

## 1. 准备模型 {#setup}

在项目根目录打开终端。准备 Git、Python 3.12 和能联网的环境。第一次运行时，按顺序执行下面两条命令。

```bash
./scripts/fetch_upstream.sh
./scripts/setup_mujoco_env.sh
```

第一条下载机器人、舵机模型和动作文件。第二条在 `work/mujoco_env/` 下安装仿真工具。以下命令都在项目根目录执行。

## 2. 先叼一次 {#grasp}

把方块放在正前方，用默认的 12 克方块试一次。

```bash
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --exercise grasp --object-xy 0.10 0 --seed 42 \
  --output work/production/grasp.json
```

脚本默认只在终端打印结果。先看最后几行。

- `held_upright: true` 表示结束时鸭子站稳，方块离地超过 2 厘米，上下嘴都还夹着它。
- `object_delta_m` 的第三个数是方块升高了多少米。这次约为 `0.192`，也就是 19.2 厘米。
- 若 `final_contacts` 只剩 `world`，方块还在地面。回放时留意它是在低头时被推开，还是抬头后掉下来的。

**想看自己这次的动作？** 安装 FFmpeg，在能使用 OpenGL 的桌面环境中运行下面的命令。

```bash
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --exercise grasp --object-xy 0.10 0 --seed 42 \
  --video work/production/pick.mp4 --output work/production/pick.json
```

打开 `work/production/pick.mp4`。再录一次时换个文件名，脚本会保留已有视频。

## 3. 把方块往左挪两厘米 {#offset}

保持其他设置不变，把第二个坐标改成 `0.02`。

```bash
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --exercise grasp --object-xy 0.10 0.02 --seed 42 \
  --output work/production/left.json
```

两个数都以米为单位。第一个数决定前后距离，范围是 `0.07` 到 `0.13`。第二个数向左为正、向右为负，范围是 `-0.03` 到 `0.03`。脚本同时把坐标告诉策略，所以这里练习的是已知位置的抓取。

鸭嘴张开了，方块却进不去？普通碰撞模型把下巴当作一整块凸面，嘴里的空隙也被填住了。`--exercise grasp` 单独给上下嘴设置接触面，保留中间的开口。改用普通行走场景就会失去这组接触面。

## 4. 换个动作 {#motion}

先让鸭子向前走，再试试边走边向左转。比较两个文件里的 `final_yaw_rad`，数值表示结束时的朝向。

```bash
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --vx 0.3 --duration 4 --output work/production/forward.json
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --vx 0.3 --yaw-rate 0.6 --duration 4 --output work/production/turn.json
```

**踢球**时，脚本把球放在出脚一侧。左脚和右脚各试一次。

```bash
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --exercise kick-left --output work/production/kick-left.json
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --exercise kick-right --output work/production/kick-right.json
```

看 `kicked_forward`。对应的脚碰到球，球向前移动超过 3.5 厘米才算踢到。要看球滚了多远，读 `object_delta_m` 的第一个数。

**试轮滑**时，脚下有四个被动轮。先给一个向前的速度指令，观察四秒内的位移。

```bash
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --exercise rollers --vx 0.6 --duration 4 \
  --output work/production/rollers.json
```

`--vx` 是给策略的速度指令。实际滑了多远，看 `final_root_xyz_m` 的前两个数，分别是前进和横向位移。

## 5. 行走和抓取怎样控制鸭嘴？ {#mouth}

行走时，旧策略只管腿和头颈。加上 `--mouth-deg 20`，再看 `final_mouth_deg` 是否接近 20°。抓取时，策略会自己决定什么时候开合鸭嘴。

## 6. 自己练一轮行走 {#train}

上面的动作可以用 CPU 回放。自己训练需要 Linux、NVIDIA 显卡、CUDA 和 `uv`。这一步从带鸭嘴的模型开始练平地行走。它和前两章的起身练习各有自己的目录。

先用 64 个环境跑 5 轮，每轮保存一次。显存不足时，把 `64` 改成 `32`。

```bash
cd reference/microduck_rl
uv sync --frozen
uv run train Mjlab-Velocity-Flat-MicroDuck \
  --env.scene.num-envs 64 --agent.max-iterations 5 \
  --agent.seed 42 --agent.logger tensorboard \
  --agent.run-name beak-walk --agent.save-interval 1
```

打开 `logs/rsl_rl/velocity/` 下最新的 `_beak-walk` 目录。里面应有 `params/`、`model_0.pt` 到 `model_4.pt`，以及一个和目录同名的 ONNX 文件。回到项目根目录，用这个文件让鸭子试走 4 秒。

```bash
cd ../..
run=$(ls -dt reference/microduck_rl/logs/rsl_rl/velocity/*_beak-walk | head -1)
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --policy "$run/$(basename "$run").onnx" --vx 0.3 --duration 4 --seed 42 \
  --output work/production/mj-training.json
```

这次跑完 5 轮，鸭子在 4 秒内摔倒了。遇到这种情况，脚本会先保存报告，再返回退出码 `1`。打开 `mj-training.json`，看到 `upright_at_end: false` 就说明回放结束时鸭子没站住。

想换个仿真器，可以[用 Isaac Lab 练行走和张嘴](../isaac/training#production)。接着可以用同一份 USD [练连续前滚翻](#roll)。

## 7. 让鸭子沿中线走 {#straight}

先看脚下的黄虚线。鸭子每次换脚，身体都会左右摆动。两条蓝线各离中线 12 厘米，检查时看身体中心离黄线最远有多远。

<video src="/media/production/walk-lane.mp4" controls muted playsinline preload="metadata" style="width:100%;aspect-ratio:16/9;border-radius:12px"></video>

视频里的鸭子 10 秒走了 2.77 米，最远偏离中线 3.8 厘米。想先看效果，完成第 1 步，再用第 6 步的 `uv sync --frozen` 装好训练环境。可以跳过那 5 轮试训。

回到项目根目录。第一条命令用保存的参数生成行走模型，第二条命令录下你这次走的路线。

```bash
py=reference/microduck_rl/.venv/bin/python
"$py" scripts/train_straight_walk.py --export --out work/production/straight
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --policy work/production/straight/walk.onnx --vx 0.3 --straight \
  --duration 10 --seed 42 --lane --video work/production/lane.mp4 \
  --output work/production/lane.json
```

打开 `work/production/lane.mp4`。如果只想查数字，去掉 `--lane --video work/production/lane.mp4`。在 `lane.json` 里找 `peak_lateral_m`，单位是米。只看终点容易漏掉中途绕过的弯。

**把纠偏关掉试试。** 重跑第二条命令，去掉 `--straight`，把视频和报告分别改名为 `free.mp4`、`free.json`。鸭子照样会迈步，但可能越走越偏。加上 `--straight` 后，程序每秒读 50 次仿真中的位置和朝向，偏左就往右修，偏右就往左修。黄线和蓝线只画在录像上。

::: details 自己训练这套步态

从已有的 `velstand.onnx` 开始。保留识别身体姿态的网络层，把鸭嘴插到第 10 个关节，左右腿仍按关节名配对。鸭嘴可以单独用 `--mouth-deg 20` 控制。

先调 16 个数。第一个控制前进指令的响应，接下来 5 个让左右腿对应关节共用动作幅度，最后 10 个分别调整两条腿的关节角度。每代试 24 组参数，每组各走两次，一次闭嘴自由走，一次张嘴沿中线走。选表现最好的 4 组，下一代在它们附近继续试。

```bash
py=reference/microduck_rl/.venv/bin/python
"$py" scripts/train_straight_walk.py --out work/phase3/cem1
"$py" scripts/train_straight_walk.py --refine-from work/phase3/cem1/best.json \
  --seed 21301 --generations 30 --out work/phase3/cem2
```

第一轮先练 24 代。鸭子能走稳，但速度只有约 0.23 米/秒。第二轮把平均速度误差的权重从 5 提到 9，再练 30 代。两轮都检查偏移、身体倾角和左右脚交替支撑。打开每个目录的 `progress.jsonl` 看每代结果，`best.json` 里的 `file` 是单独测试后选中的模型。

训练和导出都要用新目录。想重来一遍，改掉目录名，并把后续命令里的路径一起改掉。

:::

::: details 用新种子检查稳定性

```bash
py=reference/microduck_rl/.venv/bin/python
dir=work/phase3/cem2
model=$("$py" -c 'import json,sys; print(json.load(open(sys.argv[1]))["file"])' "$dir/best.json")
for seed in 35101 46301; do
  "$py" scripts/train_straight_walk.py --evaluate "$dir/$model" --straight \
    --count 64 --seed "$seed" --out "work/phase3/check-$seed-final"
done
```

每组改变舵机延迟，鸭嘴角度依次为 −5°、20°、0°、10°。每次走 10 秒，前进至少 1.8 米，全程偏移不超过 12 厘米。还要逐秒检查前进距离、身体高度、倾角、朝向和换脚次数。打开两份 `evaluation.json` 查看 `pass_count`。

| 同一组 128 次测试 | 平均前进距离 | 全程在两条蓝线内 |
| --- | ---: | ---: |
| 原策略，动作幅度 0.9 | 1.28 米 | 0 次 |
| 原策略，动作幅度 1.0 | 1.42 米 | 115 次 |
| 原策略，幅度 1.0 并纠偏 | 1.44 米 | 128 次 |
| 新步态，关闭纠偏 | 2.76 米 | 34 次 |
| 新步态，开启纠偏 | 2.82 米 | 128 次 |

原策略加纠偏也能走直，但走得慢。新步态加纠偏后，两组各通过 64 次。另测 8 次连续行走，每次 60 秒，平均前进 17.10 米。

:::

接下来可以[在 Isaac Sim 里试同一套步态](../isaac/policy-playback#straight)。

## 8. 起步、换速、转弯和停车 {#commands}

先看鸭子的脚，再看地上的格子。第 4 秒它加快步子，第 7 秒放慢，随后左转、走直、右转。第 22.5 秒它停下来，等两秒再出发。整段 29 秒，途中没有重置仿真。

<video src="/media/production/walk-commands.mp4" controls muted playsinline preload="metadata" style="width:100%;aspect-ratio:16/9;border-radius:12px"></video>

用第 7 步导出的 `walk.onnx` 就能试。回到项目根目录，运行下面的命令，再打开 `work/production/course.mp4`。

```bash
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --policy work/production/straight/walk.onnx \
  --maneuver course --mouth-deg 20 --seed 42 \
  --video work/production/course.mp4 --output work/production/course.json
```

想单练某个动作，把 `course` 换成下表中的名字。视频和报告也要换个文件名，避免覆盖。没有图形环境时，去掉 `--video` 和它后面的文件名。

| `--maneuver` | 看哪里 |
| --- | --- |
| `restart` | 起步后停两秒，观察双脚站稳后能否再次迈步 |
| `speed` | 慢走、快走、再慢走，目标速度依次为 0.13、0.28、0.13 米/秒 |
| `left` 或 `right` | 边走边转 90°，转完沿新方向走直 |
| `mirror` | 先右转再左转，和视频里的顺序相反 |

打开 `course.json`，找到 `summary.motion`。整套动作通过时，`passed` 为 `true`。展开 `segments`，看每段的实测速度 `mps`、转角 `turn_deg` 或停车距离 `runout_m`。视频中左转了 91.2°，右转了 89.7°，两次停车都在 4 厘米以内。

**为什么转向指令一样大，左右转出来的角度却差很多？** 让鸭子走着转弯，左右各给大小相等的转向指令，持续 4 秒。它平均向左转了 85°，向右只转了 24°。鸭子每一步的落脚和受力都会影响转角。只按时间发指令，很难让它刚好转到目标方向。

现在程序每秒检查 50 次朝向。还差多少角度，就据此调整下一步的转向指令。转完后，从出弯的位置沿新方向走直。停车时把前进指令逐渐降到零，等鸭子自己站稳。这套方法需要仿真器提供位置和朝向。

::: details 自己训练这 10 个控制参数

保留原来的行走模型。前三个数控制慢走、快走的速度比例和速度反馈，接下来两个控制起步和刹车。转弯时左右各用一个系数，最后三个数控制朝向纠偏、横向纠偏和转向指令的平滑程度。训练时一起调整这 10 个数。

```bash
work/mujoco_env/bin/python scripts/train_walk_commands.py \
  --policy work/production/straight/walk.onnx \
  --seed 81301 --generations 16 --population 16 --out work/phase4/fit
```

每代试 16 组参数，每组都走一趟先左转的路线和一趟先右转的路线。按转角、速度、起步和停车表现选出前 4 组，下一代在它们附近继续试。16 代共走 512 趟。每隔 3 代用另外 8 个条件复测，选中的参数保存在 `best.json`，每次尝试都能在 `progress.jsonl` 里查到。

想看自己练的效果，在本节第一条命令里加上 `--command-fit work/phase4/fit/best.json`，并换个输出文件名。省略这个选项就用项目里的 `assets/walk_commands.json`。如果提示模型不匹配，回到第 7 步导出指定的 `walk.onnx`，别拿第 6 步试训的文件替换它。

:::

::: details 换两组条件，检查每次能不能走完整程

```bash
for seed in 95101 96201; do
  work/mujoco_env/bin/python scripts/train_walk_commands.py \
    --policy work/production/straight/walk.onnx \
    --evaluate assets/walk_commands.json --seed "$seed" --count 64 \
    --out "work/phase4/check-$seed"
done
```

打开两个目录里的 `evaluation.json`，看 `summary.passed`。重跑训练或测试时，请给 `--out` 换个新目录。要检查自己练的参数，把 `--evaluate` 后的路径换成 `work/phase4/fit/best.json`。

两组各测 64 次，改变舵机指令延迟、转弯顺序和鸭嘴角度。每段移动的前 0.8 秒留给换速，之后算平均速度。停车距离从发出停车指令的位置开始量，取这段时间内离它最远的距离。

| 同一个行走模型 | 全程通过 | 平均转角误差 | 平均停车距离 |
| --- | ---: | ---: | ---: |
| 直接发速度和转向指令 | 0/128 | 35.3° | 2.7 厘米 |
| 加入反馈，用初始参数 | 127/128 | 2.6° | 4.5 厘米 |
| 加入反馈，用训练后的参数 | 128/128 | 1.6° | 3.9 厘米 |

初始参数有一次停下时朝向偏了 12.8°，超过 12° 的要求。训练后，每次转弯离 90° 最多差 5.2°，两次停车后的最后一秒都保持双脚着地。脚本还逐段检查起步距离、换脚、速度误差、横向偏移、身体高度和倾角。报告中的 `pass: false` 能帮你找到失败的那一段。

:::

接着[在 Isaac Sim 里跑同一条路线](../isaac/policy-playback#commands)。

## 9. 摔倒后，转回原来的方向继续走 {#recovery}

先看鸭嘴朝哪边。第 2 秒左右，鸭子向前摔倒。它站起来时朝向变了，先用小步转回来，再朝出发时的方向走。你可以拖到第 3 秒，看看它怎么用双腿把身体撑起来。

<video src="/media/production/recovery.mp4" controls muted playsinline preload="metadata" style="width:100%;aspect-ratio:16/9;border-radius:12px"></video>

用第 7 步导出的行走模型，在项目根目录运行下面的命令。打开 `work/production/front.mp4` 看动作。只想看结果，可以去掉 `--video` 和它后面的文件名。

```bash
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --policy work/production/straight/walk.onnx \
  --recover front --seed 42 --push-seed 42 --mouth-deg 20 \
  --video work/production/front.mp4 --output work/production/front.json
```

把 `front` 换成 `back`、`left` 或 `right`，试试向后、向左或向右倒。换成 `nudge`，看看它能不能挨一下轻推还站得住。每次记得把视频和报告一起改名。想改变推力大小和出手时机，只改 `--push-seed`，保留 `--seed` 控制的舵机延迟。

打开 `front.json` 找到 `summary.recovery`，按顺序看这三项。

| 看什么 | 这次前倒的结果 |
| --- | --- |
| `fallen` | `true`，身体倾斜超过 60°，脚以外的部位碰到了地面 |
| `recovery_s` | 撤去外力后 1.36 秒站稳，已计入连续站稳的半秒 |
| `final_3s_m` | 最后 3 秒向原来的方向走了 60.4 厘米 |

整段通过时 `passed` 为 `true`。如果 `stood_up` 为真，`resumed` 却为假，先看最后几秒的 `yaw_rad`。鸭子可能站稳了，却还朝着别处。轻推时刚好相反，应该看到 `fallen` 为假，`passed` 为真。

::: details 自己练起身和补步

行走模型已经能做出起身动作。难点在于什么时候开始转身，以及身体往旁边歪时怎么迈出下一步。这里固定行走模型，用 MuJoCo 反复试 11 个控制参数。

```bash
py=work/mujoco_env/bin/python
model=work/production/straight/walk.onnx
"$py" scripts/train_recovery.py --policy "$model" \
  --seed 123401 --out work/phase5/fit
"$py" scripts/train_recovery.py --policy "$model" \
  --balance-from work/phase5/fit/best.json \
  --seed 133701 --out work/phase5/balance-fit
```

第一轮调 9 个参数，包括腿和颈部的动作幅度、站稳后等多久、转身时走多快。每代试 16 组，每组各做四次重推和一次轻推。保留表现最好的 4 组，在它们附近继续试。13 代共 1040 次，另用一组固定条件挑出最终参数。每代结果都在 `fit/progress.jsonl` 里。

第二轮专练补步。身体横移速度超过 0.23 米/秒时，先把前进指令降到 0.01 米/秒，再顺着倾倒方向迈一小步。侧移指令取横移速度的四分之一。可以在 `balance-fit/balance.json` 对照 15 组新参数和原来的结果。

如果侧躺后姿势几乎不变，继续用力有时会卡在原地。程序观察 0.6 秒，确认卡住后把腿部动作幅度暂时降到 15%，最多持续 0.4 秒，再试一次。用 `--recover right --seed 240332 --push-seed 240332 --mouth-deg 10` 替换第一条回放命令中的对应选项，就能看到这次重试。报告里的 `retries` 是重试次数。

回放自己练的参数时，加上 `--recovery-fit work/phase5/balance-fit/best.json`。不加就用项目里的 `assets/recovery.json`。重复训练或测试时请给 `--out` 换个新目录，并同步修改后续命令的路径。

:::

::: details 换两组条件，检查起身后能不能一直往前走

```bash
for seed in 412701 467301; do
  work/mujoco_env/bin/python scripts/train_recovery.py \
    --policy work/production/straight/walk.onnx \
    --evaluate assets/recovery.json --seed "$seed" --count 32 \
    --out "work/phase5/check-$seed"
done
```

每组 32 个种子，每个种子测五种情况。打开各目录的 `evaluation.json`，在 `summary` 里看每个方向的 `passed`。想看原来行走控制的表现，把 `--evaluate assets/recovery.json` 换成 `--baseline`，并另选输出目录。

| 同一个行走模型 | 倒地、站稳、继续走 | 轻推后保持平衡并继续走 |
| --- | ---: | ---: |
| 沿用第 8 步的行走控制 | 194/256 | 57/64 |
| 加入起身和转向，使用初始参数 | 255/256 | 60/64 |
| 加上补步，用两轮训练选出的参数 | 256/256 | 64/64 |

仿真器对头部施加 0.12 秒的水平外力。受推前，鸭子至少要走出 20 厘米。重推为 11.3 至 11.7 牛，轻推为 1.35 至 1.65 牛。重推后要朝指定方向倒地，撤力后 5 秒内站稳。轻推后身体倾角要保持在约 32° 以内，脚以外的部位不能触地。

两种测试都检查最后 3 秒。沿出发方向至少走 45 厘米，每秒至少走 10 厘米，左右脚至少交替支撑 6 次。朝向偏差不超过约 20°，从这 3 秒的起点算，向两侧偏移不超过 12 厘米。鸭子可以从站起来的位置继续走，无须回到原来的那条线上。

表中两组测试从撤力到站稳的中位时间是 1.56 秒，最长 4.46 秒。

换回调参时用过的四组条件，重推通过 510/512 次，轻推通过 123/128 次。两次重推后，鸭子分别用了 5.12 秒和 5.52 秒才站稳。轻推时也可能身体压得太低，或转身太慢。想看一次超时，把视频命令改成 `--recover right --seed 326121 --push-seed 326121 --mouth-deg -5`，换个输出名。即使程序返回 2，也能打开报告看哪项没过。

这些测试都在平地仿真里完成，控制器要读取仿真器提供的位置和姿态。上述推力只用于仿真。

:::

接着[在 Isaac Sim 里试一次前倒](../isaac/policy-playback#recovery)。

## 10. 连续前滚翻，翻五圈后站稳 {#roll}

注意看第 5 圈。鸭子翻过来后，程序切换到[第 7 步](#straight)的行走策略，把速度设为零，鸭子就站住了。

<video src="/media/production/roll.mp4" controls muted playsinline preload="metadata" style="width:100%;aspect-ratio:16/9;border-radius:12px"></video>

如果让它一直翻呢？在 Isaac Lab 的平地上换了 16 个起始姿态，每次都在 50 秒内连翻 37 圈，途中没有重置。单独试了 8 次翻完五圈再停，鸭子每次都站稳了。

### 先让鸭子翻起来

在装好 Isaac Lab 的 Linux 电脑上，先[生成 15 关节 USD](../isaac/training#production)。接下来要用一个已经学会翻滚的 14 关节模型。这里用的是[第三轮的 model_600.pt](../isaac/roll-validation)。还没有这个文件的话，先做[连续翻滚练习](../isaac/continuous-roll)。

在项目根目录打开终端。把下面第一行换成你自己的检查点路径，后续命令都在这个终端里执行。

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

先把学会的动作迁到新模型上。多了鸭嘴关节后，右腿的动作编号都往后移了一位，脚本会按关节名对齐。训练开始时，确认日志里有 `65 obs, 15 actions`，起始高度是 0.125 米。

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

先回放 12 秒，看看鸭子翻完第一圈能不能接着翻。每秒 50 步，12 秒就是 600 步。

```bash
play_roll () {
  "$isaac" -p scripts/play_isaac_velocity.py --profile production_roll \
    --arena-half-width 25 --device cuda:0 --viz none "$@"
}
play_roll --checkpoint "$base" --num-envs 8 --steps 600 \
  --seed 6031 --reset-perturbation 0.03 --output "$q/short.json"
```

打开 `short.json`，先看 `done_count` 是否为 0，确认中途没有重置。再比较总圈数 `completed_forward_turns` 和最多连续圈数 `max_consecutive_forward_turns`。同一只鸭子的两个数都是 8，就说明它一口气翻了 8 圈。

::: details 翻不起来时，先看哪一项

我们用相同的 8 个起始姿态，每次测 12 秒。能连续完成至少 3 圈、途中没有重置，而且从起步到结束都没停顿超过 3 秒，才算通过。

| 用哪个策略 | 通过次数 | 看到了什么 |
| --- | ---: | --- |
| 直接用原始 roulade.onnx | 0/8 | 没有翻完第一圈 |
| 从原始策略训练，取第 100 号检查点 | 0/8 | 总奖励上升，整圈奖励仍接近零 |
| 换用已经练好的 14 关节策略 | 4/8 | 有的能翻 8 圈，有的起不来 |
| 用 15 关节模型继续练，取第 150 号检查点 | 8/8 | 每只都翻了 8 圈 |

训练日志里先找 `Episode_Reward/full_turn`。鸭子前倾也能拿到一部分进度奖励，只有翻完一整圈，这一项才会增加。第一轮用了 1024 个环境，第二轮用 512 个，两轮都更新 151 次。

第二轮从能翻滚的 14 关节策略开始练。导出时，归一化的分母里已经加过 0.01，载入时去掉了重复的一次。为了让鸭子少跑偏，打开 `--straight-roll`，把横向速度的惩罚权重从 −0.2 调到 −3，偏轴角速度的权重从 −0.01 调到 −0.03，再给转轴偏斜加上 −3 的权重。

:::

::: details 练会以后，怎么减少跑偏

让鸭子滚 50 秒，跑偏会比短回放明显。先试着微调两边髋关节的水平转角和侧倾角。每个方向选 9 个值，组合成 81 组，每组试 4 次。

```bash
play_roll --checkpoint "$base" --num-envs 324 --steps 2500 \
  --seed 6201 --reset-perturbation 0.03 \
  --heading-sweep 0 0 0.015 --output "$q/coarse.json"
"$isaac" -p scripts/tune_roll_heading.py --checkpoint "$base" \
  --sweep "$q/coarse.json" --out "$q/coarse.pt"
```

每次都要连续翻完至少 34 圈、前进至少 15 米，途中不能重置。脚本记下每次偏得最远的距离，把这一组的平均值和最差值相加，选总和最小的那组。

把上一步打印的两个角度填到 `--heading-sweep` 后面。这里得到的是 0.015 和 0.060 弧度。把搜索间隔缩小到 0.004，每组再试 8 次。两次都用 `$base`，避免把偏移量加两遍。

```bash
play_roll --checkpoint "$base" --num-envs 648 --steps 2500 \
  --seed 6349 --reset-perturbation 0.03 \
  --heading-sweep 0.015 0.060 0.004 --output "$q/fine.json"
"$isaac" -p scripts/tune_roll_heading.py --checkpoint "$base" \
  --sweep "$q/fine.json" --out "$q/roll.pt"
model="$q/roll.pt"
```

这次选出的角度是 0.027 和 0.060 弧度。脚本把这两个常量写进策略输出层。用种子 6031 的 8 个姿态再测，50 秒后平均横向偏移从 7.74 米降到 2.11 米。鸭子仍会偏离直线。

:::

### 换一批起始姿态，再录视频

如果跳过了髋关节微调，先运行 `model="$base"`。每组用一个新种子，起始姿态的三个角分别在 ±0.03 弧度以内变化，关节角按原值的 99.7% 到 100.3% 缩放。

```bash
for seed in 8711 9307; do
  play_roll --checkpoint "$model" --num-envs 8 --steps 2500 \
    --seed "$seed" --reset-perturbation 0.03 \
    --output "$q/check-$seed.json" --trace "$q/trace-$seed.json"
done
```

打开两个报告，确认 `sustained_roll_passed` 为 `true`。`maximum_full_turn_gap_s_per_env` 记录每只鸭子两圈之间最长的间隔，也算上起步到第一圈、最后一圈到结束的时间。

这 16 次里最长间隔为 1.58 秒。鸭子平均前进 19.05 米，到终点时平均偏离原方向 2.17 米，最远偏了 7.42 米。

录制需要 FFmpeg 支持 `h264_nvenc`。第一条命令录 50 秒连续翻滚。想录视频里的五圈停车，先按[第 7 步](#straight)导出 `work/production/straight/walk.onnx`，再运行第二条命令。

```bash
play_roll --checkpoint "$model" --num-envs 1 --steps 2500 \
  --video "$q/full.mp4" --screenshot "$q/full.png" --output "$q/full.json"
play_roll --checkpoint "$model" --num-envs 1 --steps 700 --stand-after 5 \
  --video "$q/stop.mp4" --screenshot "$q/stop.png" --output "$q/stop.json"
```

打开 `stop.mp4` 看鸭子能不能站稳。这次让它主动停下，`sustained_roll_passed` 会显示 `false`。看 `stop.json` 里的 `finish[0].passed`，为 `true` 就通过了。

程序检查最后两秒。身体倾角要在约 17° 以内，身体中心离地至少 9 厘米，水平移动不超过 4 厘米，双脚同时着地的时间至少占八成。
