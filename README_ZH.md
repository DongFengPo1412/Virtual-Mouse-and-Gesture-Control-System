# Virtual Mouse and Gesture Control

基于 MediaPipe Hands、OpenCV、PyAutoGUI 与 CustomTkinter 的相机手势鼠标原型。

**简体中文** · [English](README.md) · [日本語](README_JA.md)

**深入阅读：** [技术说明](docs/technical-notes.zh-CN.md) · [部署与操作](docs/setup.zh-CN.md)

项目将现成手部关键点检测接入操作系统鼠标控制，探索关节定位、掌尺度归一化、平滑追踪与手势状态的组合。视觉检测、光标逼近和界面更新分开执行；没有项目自训练的手部模型，也没有可复核的工业级或固定时延成绩。

## 系统结构

```mermaid
flowchart LR
    Camera[相机0 镜像图像] --> Hands[MediaPipe Hands]
    Hands --> Rules[二维关键点与手势规则]
    Rules --> Target[Landmark5屏幕目标]
    Target --> Smooth[独立自适应平滑线程]
    Smooth --> OS[PyAutoGUI 光标与输入]
    Rules --> OS
    GUI[CustomTkinter开关与滑块] --> Rules
    GUI --> Smooth
    Rules --> Status[动作与循环FPS显示]
```

后台检测循环请求640×480；另一个守护线程等待`1/180 s`后继续平滑，GUI每100 ms更新状态。它们是调度配置，不代表已测得180 Hz输入或相机帧率。

## 操作与工程设计

| 操作 | 实际判定 |
| :--- | :--- |
| 移动 | 非滚动时，食指伸出或左键仍按住；始终跟踪食指根部Landmark5。 |
| 左键／拖动 | 上述移动分支中，拇指与食指尖距离／掌尺度小于0.35时mouseDown，松开mouseUp。 |
| 右击 | 移动和滚动状态以外，拇指与中指捏合至比值低于 0.35 时触发一次。暂停或跟踪中断后，持续捏合不会重复右击。再次触发需检测到松开，且距上次右击超过 0.5 秒。发送右击时显示 `Right Click`，仅检测到捏合时显示 `Right Pinch`。 |
| 滚动 | 食指、中指、无名指伸出，小指收起；以中指根部相对起始Y偏移作为摇杆。 |
| 设置／显示 | 暂停后即使立即恢复，也会丢弃跨越暂停的采集帧和绘制帧。预览开启时，从新帧恢复显示。控制／预览开关、平滑度1–15、X/Y 灵敏度 1–3，手别、动作、循环 FPS。将双轴灵敏度调回 1.50 即可恢复初始映射。 |

掌尺度取0到9号点的二维距离；目标相机死区0.6像素、屏幕目标死区1.5像素，另有按剩余距离调节的平滑。[公式与状态优先级](docs/technical-notes.zh-CN.md)。

关键点 x/y 坐标出现非有限值时，在绘制或计算边界框前丢弃该帧的手部检测结果。超过 0.5 秒没有新帧时，平滑线程清空目标和手别、将帧率归零并释放拖动。超时、暂停、跟踪丢失、相机故障或切换到滚动时，若拖动中断，需检测到手指松开后才能再次拖动。读帧失败时关闭预览、清空手别并将帧率归零。重试成功后，收到连续两帧再计算帧率。检测线程因异常退出时，面板会禁用开关并提示重启。

## 展示与验证范围

![历史控制面板](docs/images/gui_dashboard.png)

历史追踪与捏合截图见[技术说明](docs/technical-notes.zh-CN.md#evidence)。截图中180 Hz卡片是固定文字，不能作为实测；没有保留可复现的CPU、内存、延迟或多分辨率基准记录。

34 项[离线回归测试](tests/test_input_lifecycle.py)通过。模拟输入覆盖拖拽释放和重试、单次捏合防重复右击、无效跟踪数据、屏幕边界、退出告警和线程回收。

## 快速开始

```powershell
python -m pip install -r requirements.txt
python main.py
```

推荐使用独立的 Python 3.10 桌面环境，需允许访问摄像头和系统输入。依赖文件固定使用支持 `mp.solutions.hands` 的 MediaPipe 0.10.21。默认启动即启用控制，打开摄像头0；先查看[运行与已知退出问题](docs/setup.zh-CN.md)，再进行实际操作。没有网络控制端或训练权重准备步骤。

## 限制与后续

只使用x/y，不能宣称完整3D姿态、任意视角或深度不变性；张掌仍可能移动。暂停、失手、相机错误和退出共用左键释放逻辑。释放失败时重试一次，仍失败则停用控制并提示。右键按每次捏合边沿触发，退化掌尺度不参与识别。共享输入状态由锁保护，平滑线程可以停止并等待退出。

摄像头与界面联动、系统输入、相机驱动退出及端到端延迟仍需在目标桌面环境验证。

## 归属与许可

仓库由 **刘超然 / Chaoran Liu** 维护。MediaPipe提供检测和关键点模型，项目代码负责规则、控制、平滑和GUI整合；MCP在此指掌指关节，不是Model Context Protocol。

代码见[MIT](LICENSE)，第三方依赖分别遵循其授权。[技术说明](docs/technical-notes.zh-CN.md) · [部署指南](docs/setup.zh-CN.md)
