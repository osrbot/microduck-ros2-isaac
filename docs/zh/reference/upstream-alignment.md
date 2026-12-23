# 模型与源码版本

## 1. 先选要做的动作 {#versions}

| 想做什么 | 从哪里开始 | 用哪套模型 |
| --- | --- | --- |
| 拖滑块看鸭嘴开合 | [打开 RViz](../ros2/) | 仓库里的 15 关节 Xacro |
| 走路、踢球、轮滑、叼方块 | [运行 MuJoCo](../guide/production) | 带活动下巴的模型，脚本按动作选择策略 |
| 训练起身和转向 | [准备模型](../guide/velstand-v8)，再[继续训练](../guide/training-checkpoints) | 两章共用原来的 14 关节训练目录 |
| 带鸭嘴的鸭子练翻滚 | [训练和录制](../guide/production#roll) | 15 关节 USD 和单独训练的翻滚权重 |
| 复现 14 关节连续翻滚 | [回放和训练](../isaac/continuous-roll) | 自带的 14 关节 USD 和原来的权重 |
| 在 Isaac Lab 练走路和张嘴 | [生成 USD 并试训](../isaac/training#production) | 独立的 15 关节 USD |

在仓库根目录执行下面的命令，下载本教程使用的文件。已有项目先保存 `reference/` 里的源码改动，下载脚本遇到本地修改会停下来。

```bash
./scripts/fetch_upstream.sh
./scripts/setup_mujoco_env.sh
```

想知道上游最近有没有变化，单独运行下面这条命令。它只对比版本，不下载模型，也不改动当前环境。输出中 `changed` 表示该项有变化，`current` 表示与教程一致。

```bash
./scripts/fetch_upstream.sh --check
```

::: details 核对下载文件

`upstream.lock` 保存完整的提交号和策略文件校验值。下载时会逐个检查文件。

| 文件 | 来源 | 本地目录 |
| --- | --- | --- |
| MJCF | [`5cb94acc14`](https://github.com/pollen-robotics/microduck_rl/commit/5cb94acc14fdaeca0e0e2b20e076b18761db0aaf) | `reference/microduck_rl/` |
| 运行时 | [`40f02ee9a4`](https://github.com/pollen-robotics/microduck/commit/40f02ee9a4d21d5dd97a4194ff83a688341cf137) | `reference/microduck_runtime/` |
| 舵机模型 | [`7aa9bb8c2d`](https://github.com/Rhoban/bam/commit/7aa9bb8c2d6d926fb60972e3de121893a3d7d6ec) | `reference/bam/` |
| 行走和轮滑 | [`9a27b7ae49`](https://huggingface.co/pollen-robotics/microduck-policies/commit/9a27b7ae49d1d1fadfaeb8e0a4a783514319d8dc) | `reference/policies/walking/` |
| 抓取 | [`2e8fe18565`](https://huggingface.co/pollen-robotics/microduck-object-grasp-v2/commit/2e8fe185656ea5f8a30472f8f9ccceaa47952194) | `reference/policies/grasp/` |
| 游乐场和翻滚 | [`6677ec0071`](https://huggingface.co/pollen-robotics/microduck-policies/commit/6677ec007142bbaf05123a468f6ae58d13808786) | `reference/policies/v7/` |
| 坐起 | [`590b986bd8`](https://github.com/pollen-robotics/microduck/commit/590b986bd8c0d50ae02cb3ea2f59c463b6828168) | `reference/policies/isaac-legacy/` |
:::

## 2. 核对 ROS 模型 {#ros-description}

用 Xacro 展开仓库里的机器人描述，然后对照 MJCF 检查各个部件的安装位置和角度。

```bash
mkdir -p work/production
work/mujoco_env/bin/xacro ros2_ws/src/microduck_description/urdf/microduck.urdf.xacro \
  > work/production/microduck.urdf
work/mujoco_env/bin/python scripts/validate_ros_description.py \
  --urdf work/production/microduck.urdf --output work/production/urdf.json
work/mujoco_env/bin/python scripts/validate_ros_mjcf_pose_parity.py \
  --output work/production/poses.json
```

两份报告末尾都应显示 `all_checks_pass` 为 `true`。`base_link` 是额外的坐标系，所以会看到 17 个 link，其中 16 个有质量。

## 3. 检查站立和行走 {#policy-probe}

运行一次 5 秒站立和一次 10 秒行走。

```bash
./scripts/run_official_baseline.sh
```

打开 `work/production/` 下的两份动作报告。先看 `upright_at_end`，再比较 `final_root_xyz_m` 的第一项。站立时应接近零，行走时应明显增大。

## 4. 复用原来的动作 {#isaac-path}

14 关节翻滚用 `assets/isaac/robot_allcollisions/robot_allcollisions.usda`。新模型单独生成在 `work/production/microduck.usdc`。
行走策略只输出 14 个动作时，程序按名称控制头颈和腿，单独控制鸭嘴。需要 15 个关节的策略无法加载到旧模型上。

## 5. 本地检查结果 {#evidence}

| 项目 | 结果 |
| --- | --- |
| ROS 描述 | 15 个活动关节，39 个网格文件，108 处位姿与源模型匹配 |
| OpenUSD | 16 个刚体，10 个有效碰撞面，总质量 0.820658 千克 |
| MuJoCo 行走 | 10 秒后向前约 1.23 米，向右偏约 0.40 米，仍站立 |
| 左脚、右脚踢球 | 分别在 0.5 秒内把球向前踢了约 40、39 厘米 |
| 鸭嘴抓取 | 21 个摆放位置都在 3 秒结束时夹住方块并站稳 |

抓取测试用了同一个 12 克方块。前方距离从 7 到 13 厘米，每次增加 1 厘米，横向分别偏右 2 厘米、居中、偏左 2 厘米。按这个顺序逐行运行，延迟种子用 101 到 121，策略直接读取坐标。

## 6. 同一套动作在两个仿真器里走多远？ {#sim-comparison}

在 Linux 上用同一份 `velstand.onnx`，把前进指令设为 0.3 米/秒，动作缩放设为 0.9，运行 10 秒。三次结束时鸭子都站着，实际路线有偏移。

| 模型 | 前进 | 横向偏移 | 最大倾角 |
| --- | ---: | ---: | ---: |
| MuJoCo | 1.26 米 | 右偏 0.37 米 | 0.0814 弧度 |
| Isaac 原生导入 | 1.22 米 | 左偏 0.80 米 | 0.0634 弧度 |
| 直接导出的 `microduck.usdc` | 1.02 米 | 左偏 0.49 米 | 0.0428 弧度 |

想对照这组数据，先运行第 3 步。装好 [Isaac 环境](../isaac/policy-playback)后，首次使用原生导入时运行 `./scripts/convert_mjcf_to_usd.sh`。已有 `robot_groundcontact.usda` 时跳过转换。

```bash
./scripts/run_isaac_policy.sh \
  --usd assets/isaac/robot_groundcontact/robot_groundcontact.usda \
  --policy reference/policies/walking/velstand.onnx \
  --duration 10 --vx 0.3 --action-scale 0.9 \
  --output work/production/native-walk.json
work/mujoco_env/bin/python scripts/compare_rollouts.py \
  --mujoco work/production/mujoco_walk_vx_0_3_scale_0_9.json \
  --isaac work/production/native-walk.json \
  --output work/production/native-comparison.json
```

如果你想测[直接导出的模型](../isaac/training#production)，把 `--usd` 换成 `work/production/microduck.usdc`，把两条命令里的 `native-` 都改成 `direct-` 再跑一遍。

打开两份 `comparison.json` 结尾的报告，查看 `checks`。原生导入通过了 9 项检查。直接导出的模型通过 8 项，最大倾角比 MuJoCo 小 0.0386 弧度，差值超过 0.02 弧度的限值。方向偏移要单独看表中的横向距离。

复现 39 圈的记录，请用[14 关节模型](../isaac/roll-validation)。带鸭嘴的模型有[单独的训练和测试](../guide/production#roll)。
