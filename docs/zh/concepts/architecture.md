# 项目架构

本项目把 Pollen Robotics 的 MicroDuck 模型转换成 ROS 2 和 Isaac 可用的文件，
并提供策略回放、训练和 ROS 通信工具。各部分的关系如下：

```text
固定版本 microduck_rl MJCF
        |-- MuJoCo 模型检查与策略回放
        |-- Xacro + 网格 --> ROS 2 / TF / RViz
        `-- Isaac MJCF 导入 --> 碰撞修正 --> 已验证 USD

固定版本 Hugging Face microduck-policies 策略
        |-- MuJoCo 61 -> 14 回放
        `-- Isaac 多策略游乐场 <--> 本机 UDP <--> ROS 2 / RViz

已验证 MicroDuck USD
        `-- 原生 Isaac Lab 环境 --> RSL-RL PPO --> 保存训练模型
```

## 模型和策略从哪里来

`upstream.lock` 记录模型、源码和策略的版本。运行 `scripts/fetch_upstream.sh` 后，
文件会下载到项目的 `reference/` 目录：运行源码在 `microduck_runtime/`，默认策略在 `policies/v7/`。
脚本会校验策略文件的 SHA-256，确认下载完整。

第一次使用直接打开仓库自带的 ROS 模型和 USD 即可。需要重新转换时，脚本使用
`robot_groundcontact.xml`，生成的新模型要先完成检查再替换现有模型。
各文件的来源见[模型与源码版本](../reference/upstream-alignment)。

## ROS 2：显示模型和关节

ROS 模型保留了 MJCF 中的 15 个物理刚体、14 个可动关节、网格和惯性参数。
`robot_state_publisher` 根据关节角度更新 TF，RViz 据此显示鸭子的姿态。

<details>
<summary>模型转换时怎样保留位姿和惯性？</summary>

转换器在 `trunk_base` 上方增加无质量的 `base_link`，以兼容 KDL 的根节点要求；躯干本身的惯性保持不变。
四元数先转换为旋转矩阵，再生成 ROS 位姿，以正确处理俯仰角为 ±90° 的情况。

</details>

## Isaac：运行物理仿真

Isaac Lab 的 MJCF 导入器生成 USD。转换脚本修正一处导入后多出的传感器网格碰撞，
再检查单位、关节、质量和碰撞设置。

## 策略回放：把观测送进模型

两套运行器使用相同的 61 维观测顺序、14 维动作顺序、初始关节姿态、速度命令格式、200 Hz 物理频率和 50 Hz 策略频率；接触和执行器物理仍由各引擎决定。

## 训练和 ROS 通信

Isaac Lab 训练使用同一份 USD，以及 61 维输入、14 维输出的策略接口。
多个环境并行运行，PPO 根据奖励更新策略；任务代码负责重置、加入随机扰动，并逐步增加训练难度。

ROS 2 和 Isaac 各用自己的 Python 环境，通过本机 UDP 交换命令和状态。
ROS 节点把收到的关节角度发布为 `JointState`，再由 TF 和 RViz 显示姿态。

## 各部分分别检查

模型转换后检查关节和惯性，策略回放后检查动作，训练后检查保存的模型，ROS 通信则检查命令和状态是否往返。
这些工具目前连接仿真；实体机器人还需要舵机驱动、标定和硬件测试。
