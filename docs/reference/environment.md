# Tested setup

The setup below was tested on 2026-08-31 (Asia/Shanghai). With other software
or driver versions, start with the short test in the relevant chapter.

The source updated in October passed local checks with Python 3.12.14,
MuJoCo 3.10.0, and ONNX Runtime 1.24.4. Isaac and ROS tests on Linux have not
been rerun for that update. See [model and source versions](./upstream-alignment) for details.

## Host

- Ubuntu 24.04.4 LTS, x86_64
- NVIDIA GeForce RTX 4080 SUPER, 16 GB VRAM
- NVIDIA driver 595.91.07
- 30 GB system memory
- ROS 2 Jazzy and Python 3.12.3
- Isaac Sim 6.0.1 standalone
- Isaac Lab 3.0.0 beta 2 at `2e44ddb2e19536579140496023b5ccb060bc4152`
- ONNX Runtime 1.24.4, CPU execution provider

## Python environments

The ROS check scripts invoke `/usr/bin/python3` and put `/usr/bin` first in
`PATH` to use Ubuntu's Python 3.12. If you have other Python installations,
check that an incompatible virtual environment is not active before running ROS.

ONNX Runtime for Isaac is installed in the project's `work/isaac_python_pkgs/`.
The dependency setup script leaves the Isaac Lab installation unchanged.

## Display and GPU notes

RViz was exercised through an active Xorg desktop and OpenGL 4.6. The host
exposed the same GPU through both `/usr/share/vulkan/icd.d/nvidia_icd.json` and
`/etc/vulkan/icd.d/nvidia_icd.json`. The original Isaac Kit run reproduced
`ERROR_DEVICE_LOST`; selecting one ICD and disabling multi-GPU rendering allowed
the 60-second simulation run to exit normally.

This setting applies only to Isaac processes launched by the project. After changing
a driver, GPU, Wayland/Xorg session, or Isaac release, repeat the window launch
and short playback checks.

## Continuous-roll case study

The [continuous-roll experiment](../isaac/continuous-roll) recorded on 2026-09-04 used the Isaac setup above; the training records report RSL-RL 5.0.1.
Warm-starting the actor requires `onnx` in Isaac's Python. Replaying the original ONNX directly requires the project's local `onnxruntime` package.
Run the case study's dependency preflight before the 64-environment, five-iteration smoke test. Use the same Python environment, model, and action interface for training and replay.
