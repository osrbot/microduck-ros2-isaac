# 测试过的环境

下列环境于 2026-08-31（Asia/Shanghai）完成测试。使用其他软件或驱动版本时，请先运行对应章节的短测试。

10 月更新后的源码已在 Python 3.12.14、MuJoCo 3.10.0 和 ONNX Runtime 1.24.4 下完成本地检查，
Linux 上的 Isaac 和 ROS 测试尚未重跑。详细版本见[模型与源码版本](./upstream-alignment)。

## 主机与软件

- Ubuntu 24.04.4 LTS，x86_64
- NVIDIA GeForce RTX 4080 SUPER，16 GB VRAM
- NVIDIA driver 595.91.07
- 30 GB 系统内存
- ROS 2 Jazzy，Python 3.12.3
- Isaac Sim 6.0.1 standalone
- Isaac Lab 3.0.0 beta 2，提交 `2e44ddb2e19536579140496023b5ccb060bc4152`
- ONNX Runtime 1.24.4，CPU execution provider

## Python 环境

ROS 检查脚本使用 `/usr/bin/python3`，并把 `/usr/bin` 放在 `PATH` 最前面，确保加载 Ubuntu 的 Python 3.12。
如果电脑上还装了其他 Python，运行 ROS 命令前请确认没有激活不兼容的虚拟环境。

Isaac 使用的 ONNX Runtime 安装在项目的 `work/isaac_python_pkgs/`；依赖安装脚本保持 Isaac Lab 原目录不变。

## 显示与 GPU

RViz 在 Xorg 桌面和 OpenGL 4.6 下验证。主机通过 `/usr/share/.../nvidia_icd.json` 与 `/etc/.../nvidia_icd.json` 重复暴露同一 GPU，原始 Isaac Kit 运行复现了 `ERROR_DEVICE_LOST`。选择单一 ICD 并关闭多 GPU 渲染后，60 秒仿真正常退出。

这个设置只对项目启动的 Isaac 进程生效。更换 GPU、驱动、Wayland/Xorg 或 Isaac 版本后，需要重新检查窗口启动和短回放。

## 连续翻滚案例补充

2026-09-04 的[连续翻滚实验](../isaac/continuous-roll)沿用上述 Isaac 环境；训练记录中的 RSL-RL 为 5.0.1。
Actor 热启动需要 Isaac Python 中的 `onnx`，原 ONNX 直接回放需要项目内的 `onnxruntime`。
先执行专题的依赖预检，再跑 64 环境、5 次更新的短测试；训练与回放使用同一套 Python、模型和动作接口。
