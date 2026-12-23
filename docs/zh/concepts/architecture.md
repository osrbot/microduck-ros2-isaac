# 项目架构

本项目把 Pollen Robotics 的 MicroDuck 模型转换成 ROS 2 和 Isaac 可用的文件，
并提供策略回放、训练和 ROS 通信工具。各部分的关系如下：

```text
带鸭嘴的 MJCF
  ├── MuJoCo → 行走、踢球、轮滑、抓取
  ├── Xacro 和网格 → ROS 2 → RViz
  └── OpenUSD → 15 关节训练

仓库自带的 14 关节 USD
  ├── Isaac 游乐场 ↔ ROS 2
  └── Isaac Lab → 平地行走、连续翻滚
```

## 文件从哪里来

`scripts/fetch_upstream.sh` 按 `upstream.lock` 下载模型、舵机代码和策略，保存在 `reference/`。文件位置见[模型与源码版本](../reference/upstream-alignment)。

## ROS 2：显示模型和关节

ROS 模型保留了 MJCF 中的 16 个物理刚体、15 个可动关节、网格和惯性参数。
`robot_state_publisher` 根据关节角度更新 TF，RViz 据此显示鸭子的姿态。

<details>
<summary>模型转换时怎样保留位姿和惯性？</summary>

转换器在 `trunk_base` 上方增加无质量的 `base_link`，以兼容 KDL 的根节点要求；躯干本身的惯性保持不变。
四元数先转换为旋转矩阵，再生成 ROS 位姿，以正确处理俯仰角为 ±90° 的情况。

</details>

## 策略如何找到关节

行走策略读取 61 个数，输出 14 个动作。新模型把 `mouth` 放在头和右腿之间。脚本按名称读取关节，跳过鸭嘴，再把右腿的 5 个动作发到对应关节。

抓取策略读取 65 个数，输出 15 个动作。它还需要鸭嘴的位置、速度、上一次动作和目标角度。目标角度排在观测的最后一位。

## 训练和 ROS 通信

Isaac Lab 根据训练任务选择 USD 和策略，带鸭嘴的训练使用独立的模型目录。
多个环境并行运行，PPO 根据奖励更新策略；任务代码负责重置、加入随机扰动，并逐步增加训练难度。

ROS 2 和 Isaac 各用自己的 Python 环境，通过本机 UDP 交换命令和状态。
ROS 节点把收到的关节角度发布为 `JointState`，再由 TF 和 RViz 显示姿态。

## 各部分分别检查

模型转换后检查关节和惯性，策略回放后检查动作，训练后检查保存的模型，ROS 通信则检查命令和状态是否往返。
这些工具目前连接仿真；实体机器人还需要舵机驱动、标定和硬件测试。
