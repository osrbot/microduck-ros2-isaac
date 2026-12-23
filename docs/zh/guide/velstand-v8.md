# 训练鸭子起身和转向

这一章带你完成一次 MuJoCo 训练：下载已有模型，继续训练几轮，再把保存的模型放进仿真里，
试试行走、转向和跌倒后起身。先把整个流程跑通，下一章再调整参数。

如果你正在做前面的 Isaac Lab 训练，继续按[第 10 章](../isaac/training)操作；本章需要另建 MuJoCo 训练环境。

这两章共用 `reference/microduck_rl-training/` 和原来的 14 关节训练模型。要练带鸭嘴的动作，直接看[用鸭嘴叼起方块](./production)。

<div class="md-tutorial-meta" role="list" aria-label="本页概览">
  <div role="listitem"><span>仿真平台</span><strong>MuJoCo</strong></div>
  <div role="listitem"><span>运行环境</span><strong>Linux + CUDA</strong></div>
  <div role="listitem"><span>需要模型</span><strong>1 个训练模型 + 2 个教师</strong></div>
  <div role="listitem"><span>第一次运行</span><strong>先做 5 次更新</strong></div>
</div>

> 本章命令已对照源码检查，完整 GPU 训练和回放仍待实测。

## 1. 准备训练环境 {#sources}

准备一台带 NVIDIA 显卡的 Linux 电脑，安装好驱动、Python **3.12** 和 `uv`。
回放需要桌面会话。在本项目根目录打开终端，执行下面的命令。它会创建单独的训练目录并安装依赖。
如果 `reference/microduck_rl-training/` 已存在，先检查里面的版本和修改，再决定是否复用。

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

后面的命令都在 `reference/microduck_rl-training/` 中、同一个终端里执行。
下载的模型保存在 `reference/training-checkpoints/hub/`，日志保存在本项目的 `work/training-checkpoints/logs/`。
重新打开终端后，进入训练目录，并重新执行上面的 `export HF_HUB_CACHE=...`。

## 2. 下载模型，设置教师 {#inputs}

这次用三个模型：

| 模型 | 作用 |
| --- | --- |
| VelStand | 你要继续训练的模型，已有行走、站立和起身能力 |
| 起身教师 | 训练时提供起身动作的参考 |
| 行走教师 | 帮助保留原有的行走能力 |

“教师”就是提供参考动作的现成模型。训练程序会同时参考两个教师，再根据奖励调整正在训练的模型。

把下面整段复制到终端运行。它会下载三个模型及其说明文件，并自动检查下载是否完整。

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

看到三行 `verified`，说明三个模型都已下载并通过文件校验。

然后打开当前训练目录下的 `src/mjlab_microduck/tasks/distill.py`，找到 `default_bc_cfg()`，
把下面四个已有配置项改成这些值：

```python
"hf_checkpoint": "hf://pollen-robotics/microduck-training@64d28ce092253c509b51031ec7ccb53790a00d0d/bundles/microduck_stand/69u48n8l_9750",
"anchor_hf_checkpoint": "hf://pollen-robotics/microduck-training@64d28ce092253c509b51031ec7ccb53790a00d0d/bundles/velocity2/441tzs6d_3750",
"wandb_run_path": None,
"anchor_wandb_run_path": None,
```

前两项指定刚下载的教师；后两项关闭 W&B 下载入口，这个练习不需要 W&B 账号。
`checkpoint_path` 和 `anchor_checkpoint_path` 也保持 `None`，以便使用上述下载地址。

改完后检查配置和训练命令是否可用：

```bash
git diff --check
git diff -- src/mjlab_microduck/tasks/distill.py
uv run train Mjlab-VelStand-Rough-Backlash-MicroDuck --help
```

`git diff` 应只显示刚修改的四个配置项，最后一条命令应显示训练程序的帮助。

## 3. 启动训练 {#training}

先用 **64 个并行环境、5 次 PPO 更新**试跑。PPO 是这里使用的强化学习算法；
这次短跑用来检查加载、训练和保存是否正常。显卡空闲时执行：

```bash
env -u MICRODUCK_WARM_START uv run train Mjlab-VelStand-Rough-Backlash-MicroDuck \
  --init-checkpoint hf://pollen-robotics/microduck-training@64d28ce092253c509b51031ec7ccb53790a00d0d/bundles/velstand/0045i2si_2749 \
  --env.scene.num-envs 64 --agent.max-iterations 5 \
  --agent.seed 20261030 --agent.logger tensorboard \
  --agent.run-name hub-smoke --agent.save-interval 1
```

第一次运行先用这些设置：

- **64 个并行环境**：同时让 64 只鸭子练习，显存不足时减到 32。
- **5 次更新，每次保存**：尽早检查流程，结束后就有模型可以回放。
- **本机日志**：`tensorboard` 把日志留在当前电脑，后续可以比较训练曲线。
- **固定随机种子**：`20261030` 用于记录本次随机设置，方便之后做对照。

命令开头的 `env -u MICRODUCK_WARM_START` 用来保留已有的训练轮数和课程进度。
使用 `--init-checkpoint` 时，保持这条命令的写法即可，无需再添加 `--agent.resume` 或 `--wandb-run-path`。

## 4. 找到保存的模型 {#results}

程序结束后，打开 `logs/rsl_rl/velstand/<时间戳>_hub-smoke/`，确认有这三个结果：

1. `params/env.yaml` 和 `params/agent.yaml`：本次环境与训练参数。
2. 新的 `model_*.pt`：本次保存的模型。
3. 训练日志：没有 NaN、显存不足、教师模型加载失败等错误，课程进度也没有意外归零。

五次更新能让你检查训练流程，动作是否变好要在回放里看。
从刚才的新目录里选一个保存的 `model_*.pt`，记下它的绝对路径。
`.pt` 保存训练状态，继续训练时用它；下一步导出的 `.onnx` 用于运行学到的动作。

## 5. 导出 ONNX 模型 {#export}

从自己的训练目录里选一个 `model_*.pt`，把下方第一行换成它的实际绝对路径，再运行：

```bash
candidate=/absolute/path/to/your/model_selected.pt
test -f "$candidate" || exit 1
export_dir="$PWD/../../artifacts/training-checkpoints/export-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$export_dir"
uv run scripts/export.py Mjlab-VelStand-Rough-Backlash-MicroDuck \
  --checkpoint-file "$candidate" --num-envs 1 --onnx-file "$export_dir/velstand-candidate.onnx"
sha256sum "$candidate" "$export_dir/velstand-candidate.onnx"
```

看到 `Written ...velstand-candidate.onnx` 后，导出完成。
文件放在本项目 `artifacts/training-checkpoints/` 下的新目录中，已经包含模型需要的观测归一化参数。
保留这个终端，下一步还会用到 `export_dir`。

## 6. 在仿真里试动作 {#evaluation}

先生成一份回放场景，使用训练任务中的全碰撞机器人和关节齿隙。仍在训练目录执行：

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

看到 `scene_training_playback.xml` 的路径后，打开仿真窗口：

```bash
uv run scripts/infer_policy.py \
  --scene src/mjlab_microduck/robot/microduck/scene_training_playback.xml \
  --walking "$export_dir/velstand-candidate.onnx" \
  --new-cmd-obs --action-scale 1.0
```

`scene_training_playback.xml` 包含关节齿隙，`--new-cmd-obs` 使用这个模型需要的指令格式。
第一次回放保持这些参数和默认执行器设置。

**看着仿真窗口，把键盘焦点放回启动它的终端。** 依次做下面的操作，每次换动作前先按空格：

1. **先看站立。** 不按键，观察约 10 秒。看鸭子能否站住，身体有没有持续抖动。
2. **再试前进。** 按 ↑ 前进，按空格停止。看它是否向前走，停下后能否站稳。
3. **试左右转向。** 按 A 左转，空格停止，再按 E 右转。看两个方向是否都能转，转完能否停稳。
4. **试一次扰动。** 先按空格，再按一次 P。看它能否保持平衡，摔倒后是否尝试起身。
5. **结束回放。** 把焦点留在终端，按 Q 退出。

P 的方向是随机的。要看起身动作，需要观察实际摔倒后的过程；不要连续按 P，让鸭子有时间完成动作。
记下站立、左右转向、起身分别出现了什么问题。

加载、训练、导出和回放都能完成后，进入[第 17 章：用现成模型继续训练](./training-checkpoints)。
下一章以“转向不明显”为例，只改一项奖励，训练一小段，再与修改前的模型比较。

## 常见问题 {#troubleshooting}

- **不认识 `--init-checkpoint`**：检查是否在第 1 步创建的训练目录中，源码提交号是否正确。
- **要求登录 W&B**：检查第 2 步两个教师的 W&B 项是否都为 `None`。
- **显存不足**：将并行环境数从 64 减到 32，再试一次。
- **日志出现 NaN**：停下这次试跑，检查是否修改过默认奖励、动作缩放或模型文件。
- **回放按键没反应**：将焦点放回启动仿真的终端。

::: details 源码、模型来源与使用范围

本章使用 [Pollen Robotics 的训练源码](https://github.com/pollen-robotics/microduck_rl/tree/bae39f5900b318f7e87fc485c30a31213cfa14eb)
和[公开训练检查点](https://huggingface.co/pollen-robotics/microduck-training/tree/64d28ce092253c509b51031ec7ccb53790a00d0d)。命令中固定了下载版本。
这份 VelStand 检查点用于仿真续训练习；它对应的实验权重曾因真机表现不佳被替换。
本练习不会改动前面章节使用的默认策略。分享模型前请查看[许可说明](../project/licensing)；官方训练模型库尚未明确声明权重的再分发许可。

:::
