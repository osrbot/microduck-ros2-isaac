# 在 RViz 中显示 MicroDuck

这是仓库里最短的一条完整路线：构建 description 包、打开 RViz、确认模型没有缺件，再用滑块活动 15 个
关节。全程只用 ROS 2，不需要 Isaac Sim，也不需要真机。

<div class="md-tutorial-meta" role="list" aria-label="本页概览">
  <div role="listitem"><span>预计时间</span><strong>10–15 分钟</strong></div>
  <div role="listitem"><span>需要环境</span><strong>Ubuntu 24.04 + Jazzy</strong></div>
  <div role="listitem"><span>窗口数量</span><strong>1 个终端 + 2 个 GUI</strong></div>
  <div role="listitem"><span>完成结果</span><strong>用滑块控制 15 个关节</strong></div>
</div>

<div class="md-tutorial-goals">
  <strong>这页会完成四件事</strong>
  <ul>
    <li>只构建入门所需的 <code>microduck_description</code>；</li>
    <li>在 RViz 中看到头、身体、双腿和双脚；</li>
    <li>用 Joint State Publisher GUI 拖动关节；</li>
    <li>从终端确认 <code>/joint_states</code> 正在发布数据。</li>
  </ul>
</div>

::: tip 先确认当前目录
下面第一条命令假设你位于仓库根目录，也就是能看到 `README.md` 和 `ros2_ws/` 的位置。
:::

本页命令使用 ROS 2 Jazzy。使用 Humble 时，将 `/opt/ros/jazzy/setup.bash` 换成 `/opt/ros/humble/setup.bash`，启动时保持默认窗口模式。

<div class="md-command-steps">
  <strong>先开终端 A</strong>
  <p>按 <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>T</kbd>。如果终端默认打开在主目录，先执行 <code>cd /你的路径/microduck-ros2-isaac</code> 进入仓库；代码里的“你的路径”要换成真实路径。</p>
</div>

<div class="md-step-kicker"><strong>终端 A · 按 Ctrl + Alt + T 打开</strong></div>

## 1. 构建 description 包 {#构建-description-包}

```bash
cd ros2_ws
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install --packages-select microduck_description
source install/setup.bash
```

构建成功时，末尾应出现类似：

```text
Summary: 1 package finished
```

再确认 ROS 2 能找到刚构建的包：

```bash
ros2 pkg prefix microduck_description
```

输出路径应落在当前仓库的 `ros2_ws/install/microduck_description`。如果提示找不到包，通常是最后一条
`source install/setup.bash` 漏了；如果连 `colcon` 都找不到，先回到[安装与环境检查](/zh/guide/installation)。

<div class="md-checkpoint">
  <strong>构建完成</strong>
  <p><code>colcon</code> 没有失败包，<code>ros2 pkg prefix</code> 能返回当前 workspace 的安装路径。接下来启动 RViz。</p>
</div>

<div class="md-step-kicker"><strong>终端 A · ros2_ws 目录</strong></div>

## 2. 先用默认姿态打开 RViz {#先用默认姿态打开-rviz}

```bash
ros2 launch microduck_description view_microduck.launch.py
```

保持终端 A 运行。等 RViz 打开，先看左侧的 `Global Status` 是否为 `Ok`。展开 `Global Options`，确认 `Fixed Frame` 为 `world`。如果看不到鸭子，先检查 `MicroDuck` 前面的复选框。

<div class="md-result-label">RViz · 默认站姿</div>

<figure class="md-doc-figure">
  <div class="md-doc-image-stage"><img src="/media/production/rviz-home.webp" alt="RViz 中闭嘴站立的 MicroDuck" width="1400" height="900" loading="lazy"></div>
  <figcaption>默认站姿下，鸭嘴合拢，双脚落在网格上。</figcaption>
</figure>

<div class="md-checkpoint">
  <strong>模型显示正常</strong>
  <p>RViz 中是一只完整的 MicroDuck，RobotModel 没有网格路径错误。若头身分离或零件消失，先去看<a href="/microduck-ros2-isaac/zh/ros2/rviz">缺件检查步骤</a>，修复网格加载后再操作滑块。</p>
</div>

<div class="md-step-kicker"><strong>终端 A · 重新启动</strong></div>

## 3. 打开关节滑块 {#打开关节滑块}

回到终端 A，按 <kbd>Ctrl</kbd>+<kbd>C</kbd> 停止上一次 launch。看到进程退出后再运行：

```bash
ros2 launch microduck_description view_microduck.launch.py use_gui:=true
```

把 **Joint State Publisher** 放在 RViz 旁边，边拖滑块边看鸭子的动作。

1. 找到 `head_roll` 下方的 `mouth`，向右拖到约 `0.40`。下嘴会张开约 23°。
2. 保持鸭嘴张开，左右拖动 `head_yaw`，看鸭头跟着转动。
3. 点击 **Center** 让滑块归中。再把 `mouth` 拖到 `0.40`，留给下一步核对。

<div class="md-result-label">关节滑块 · 鸭嘴张开</div>

<figure class="md-doc-figure">
  <div class="md-doc-image-stage"><img src="/media/production/rviz-slider.webp" alt="左侧 mouth 滑块为 0.401，右侧 RViz 中的鸭嘴张开" width="1570" height="1080" loading="lazy"></div>
  <figcaption>滑块显示弧度。图中 <code>mouth</code> 为 0.401，下一步可以在终端里读到同一个值。</figcaption>
</figure>

<div class="md-step-kicker"><strong>终端 B · 新开终端</strong></div>

## 4. 查看关节状态消息 {#查看关节状态消息}

保持终端 A、RViz 和滑块窗口运行。把鼠标放到终端 A 上，按
<kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>N</kbd> 新开窗口 B；屏幕小也可以按
<kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>T</kbd> 新开标签页。

```bash
cd /path/to/microduck-ros2-isaac/ros2_ws
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 topic echo /joint_states --once
```

把第一行换成你电脑上的 `ros2_ws` 路径。命令会打印一条消息，然后退出。

在 `name` 里找到 `mouth`，再看 `position` 里相同位置的数值。本例中它排第 10，读数约为 `0.401`。点一下 **Center**，按 <kbd>↑</kbd> 再按 <kbd>Enter</kbd> 重跑最后一条命令，读数应回到 0 附近。

<div class="md-checkpoint">
  <strong>关节状态正常</strong>
  <p><code>/joint_states</code> 能返回 15 个关节，拖动滑块后，对应的关节位置数值会变化。</p>
</div>

## 可选：调整启动参数

常用启动参数如下。Humble 用户请注意下方的全屏兼容说明。

| 参数 | 什么时候用 |
| --- | --- |
| `use_gui:=true` | 打开关节滑块，手动检查 15 个关节 |
| `rviz_fullscreen:=true` | 在 Jazzy 中全屏启动 RViz；Humble 的 RViz 不支持 |
| `use_rviz:=false` | 只运行 description 和 TF，不打开 RViz |
| `with_collision_meshes:=true` | 调试碰撞几何；普通浏览建议关闭 |

::: warning ROS 2 Humble：不要添加全屏参数
`rviz_fullscreen` 是本项目的 launch 参数，开启后会向 RViz 传入 `--fullscreen`。
Humble 的 RViz 不支持这个命令行选项，传入后会退出，导致窗口无法打开。
在 Humble 中，请使用下面的命令打开 RViz 和关节滑块，需要大窗口时手动最大化：

```bash
ros2 launch microduck_description view_microduck.launch.py use_gui:=true
```

本页环境命令以 Jazzy 为准。在 Humble 中测试时，将
`source /opt/ros/jazzy/setup.bash` 换为 `source /opt/ros/humble/setup.bash`。
:::

在 Jazzy 中，可以按需同时打开滑块和全屏 RViz：

```bash
ros2 launch microduck_description view_microduck.launch.py \
  use_gui:=true rviz_fullscreen:=true
```

<div class="md-page-complete">
  <strong>模型和关节检查完成</strong>
  <p>你已经构建 ROS 2 包、看到了完整模型，也读到了真实关节消息。下一页专门讲怎么转镜头和处理缺件。</p>
</div>
