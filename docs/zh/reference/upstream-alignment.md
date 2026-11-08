# 模型与源码版本

这页用来核对教程使用的源码和模型。首次安装按[环境准备](../guide/installation)操作；
准备训练时，先完成[第 16 章](../guide/velstand-v8)的下载、训练和回放，再做[第 17 章](../guide/training-checkpoints)的调参练习。

## 1. 现在选的是哪个版本？ {#versions}

默认下载命令如下。需要核对某个文件的来源时，再展开版本表。

::: details 查看源码、模型版本和存放位置

| 输入 | 不可变版本 | 位置 |
| --- | --- | --- |
| MicroDuck RL | [`ceca01706143`](https://github.com/pollen-robotics/microduck_rl/commit/ceca01706143d729305baa94cbd8ab990979e325) | `reference/microduck_rl/` |
| MicroDuck runtime | [`dec725c67ffb`](https://github.com/pollen-robotics/microduck/commit/dec725c67ffbbdde7f1de30f8c936b1bf9c1d70e) | `reference/microduck_runtime/` |
| 教程默认策略集 | [`6677ec007142`](https://huggingface.co/pollen-robotics/microduck-policies/commit/6677ec007142bbaf05123a468f6ae58d13808786) | `reference/policies/v7/` |
| 游乐场历史坐起策略 | [`590b986bd8c0`](https://github.com/pollen-robotics/microduck/commit/590b986bd8c0d50ae02cb3ea2f59c463b6828168) | `reference/policies/isaac-legacy/` |
| 仓库自带历史 Isaac USD | [`d424a0c899f6`](https://github.com/pollen-robotics/microduck_rl/commit/d424a0c899f6b33cbd3daeb279913134349c0b63) | `assets/isaac/robot_allcollisions/` |

表中为提交号缩写；`upstream.lock` 记录完整版本和每个下载文件的 SHA-256。下载器遇到有改动的源码 checkout 或哈希
不一致的已有策略时会停止；先保留自己的修改，不要为了通过检查而删除它们。
已有的 `reference/microduck/` 历史快照不动。

:::

```bash
./scripts/fetch_upstream.sh
```

下载脚本使用 Python 3.11+，获取默认策略集的 10 个 ONNX、清单和模型卡，以及游乐场使用的历史坐起权重，
共 13 个文件均检查哈希。runtime 源码放在参考目录，供需要时查阅。

### 11 月更新后的模型选择

继续使用表中的默认模型即可。2026 年 11 月 6 日，官方因后续实验模型在真机上表现较差，
[恢复了之前的行走权重](https://github.com/pollen-robotics/microduck/commit/b3901367f96b0d8d5db8dc3f146c6616627179eb)。
11 月 9 日核对文件哈希后，确认最新官方策略集的 10 个 ONNX 和 `manifest.json` 都与本教程默认下载的文件相同，
无需重新下载或替换这些模型。

想自己训练，从[第 16 章的环境准备](../guide/velstand-v8#sources)开始，按顺序下载训练文件。
Isaac 游乐场使用的坐起模型仍按上表单独下载。

::: details 本次核对的官方策略集
官方策略集提交为 [`283771bcb369`](https://huggingface.co/pollen-robotics/microduck-policies/commit/283771bcb3690a0a94a288c108365d9b630d21e4)。
其中 `velstand.onnx` 的 SHA-256 为 `ce894d30b3343036d499bfac1102bdaa58d59a21c1b58401ecb70fb6a2f63e0a`，
与 `upstream.lock` 中的默认文件一致。
:::

## 2. 先从 ROS 描述开始 {#ros-description}

仓库内的 Xacro 和 38 个 STL 已来自所选的 10 月模型。按 [ROS 2 教程](../ros2/)构建和启动即可，
这条路线不需要额外下载上游。14 关节接口不变。Humble 继续不加 `rviz_fullscreen:=true`，手动最大化 RViz。

维护者需要重新生成描述时：

```bash
python3 scripts/generate_ros_description.py
python3 scripts/validate_ros_mjcf_pose_parity.py
```

转换源现在是 **`robot_groundcontact.xml`**。它承接旧版选择性碰撞的 `robot_allcollisions.xml`。
新版上游中同名的 `robot_allcollisions.xml` 已是全碰撞几何模型，不能按文件名直接互换。
两者仍是 14 动作模型；下载新版 runtime 不会自动给本项目 ROS/ONNX 接口增加可控嘴部关节。

## 3. 用 MuJoCo 检查模型 {#policy-probe}

隔离环境使用 Python 3.12、MuJoCo 3.10.0、ONNX Runtime 1.24.4、NumPy 2.4.1。
`setup_mujoco_env.sh` 优先用 `uv`，未安装时改用本地 `python3.12 -m venv` 与 pip，不替换系统 Python。

```bash
./scripts/setup_mujoco_env.sh
MICRODUCK_BASELINE_DIR="$PWD/artifacts/upstream-alignment/20261010" \
  ./scripts/run_official_baseline.sh
work/mujoco_env/bin/python scripts/run_mujoco_baseline.py \
  --policy reference/policies/v7/velstand.onnx \
  --duration 10 --vx 0.3 --action-scale 0.9 \
  --output artifacts/upstream-alignment/20261010/velstand_groundcontact_probe.json
```

最后一条命令会在平地场景运行 10 秒，并保存报告。先检查模型能否加载、数值是否正常、结束时有没有站住。
完整的起身和转向练习按第 16 章操作。

训练后的模型回放按[第 16 章](../guide/velstand-v8#evaluation)操作。
按键没有反应或模型不动时，先看[MuJoCo 排错步骤](../troubleshooting#mujoco-not-walking)。

## 4. Isaac 教程里哪些变了？ {#isaac-path}

- 默认行走/站立仍是 `alpha_walking`/`alpha_stand`。这些文件与历史记录的哈希一致，只换了下载位置。
- 游乐场默认保留历史 `alpha_sitstand`，下载器从原始不可变版本单独获取，放在
  `reference/policies/isaac-legacy/`。这样默认使用的七个动作网络均与历史哈希一致。
  更新后的坐起策略仍需重新检查 Isaac 中的动作和切换。
- `velstand` 已下载，供单独测试。游乐场继续使用配套的行走、站立策略及切换参数。
- `roulade.onnx` 与历史案例输入逐字节一致。教程路径已更新，原翻滚结果和 USD 不变。

在已安装 Isaac Lab 的 Linux 主机中，从仓库根目录执行：

```bash
export ISAACLAB_DIR=/path/to/IsaacLab
./scripts/convert_mjcf_to_usd.sh
./scripts/run_isaac_policy.sh \
  --usd assets/isaac/robot_groundcontact/robot_groundcontact.usda \
  --policy reference/policies/v7/alpha_stand.onnx \
  --duration 5 --action-scale 1.0 \
  --output artifacts/isaac/groundcontact/stand.json
```

下面的坐起测试供维护者使用，尚未完成运行验证。先确认新转换模型的站立和行走正常，再运行：

```bash
./scripts/run_isaac_playground.sh \
  --usd assets/isaac/robot_groundcontact/robot_groundcontact.usda \
  --sitstand-policy reference/policies/v7/alpha_sitstand.onnx \
  --follow-camera --viz kit
```

转换器生成独立的 `robot_groundcontact/` 候选目录；目录已存在时拒绝覆盖，也不会替换历史 USD。
新生成的 USD 需要完成站立和行走测试后才能用于后续训练。坐起和动作切换也要单独检查。

## 5. 2026-10-10 的检查记录 {#evidence}

| 检查项 | 本地结果 |
| --- | --- |
| 不可变源码版本与 12 个下载哈希 | 已核对 |
| 历史坐起下载与默认七个动作网络哈希 | 与历史基线一致 |
| 10 个 ONNX 网络 | 声明的输入均为 61 维，输出均为 14 维 |
| 生成的 ROS 描述 | 15 个物理 link + 无质量根节点，14 个可动关节；网格路径完整 |
| MJCF→ROS 变换 | 比较 109 处，最大矩阵误差 `4.90e-12` |
| `alpha_stand`，5 秒 | 有限值，结束时直立 |
| `alpha_walking`，10 秒，vx 0.3 | 有限值，结束时直立；最终 xy 约 `[1.156, -0.214]` m |
| `velstand`，10 秒，vx 0.3 | 有限值，结束时直立；最终 xy 约 `[1.189, -0.101]` m |
| 历史 USD | 结构检查仍通过，文件内容未改动 |
| 新版 USD / PhysX 回放 / ROS GUI | 本轮未运行 |

报告在 `artifacts/upstream-alignment/20261010/`。以上测试只覆盖固定起点的短回放；
长期行走、速度误差和抗扰表现还需要另外测试。更早的结果见[测试记录](./results)。
网格与 XML/代码的许可划分见[许可说明](../project/licensing)。
