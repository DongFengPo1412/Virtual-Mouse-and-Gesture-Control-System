# Virtual Mouse and Gesture Control — 部署与操作

**简体中文** · [English](setup.en.md) · [日本語](setup.ja.md) · [项目首页](../README_ZH.md)

<a id="structure"></a>

## 目录与环境

```text
.
├── main.py
├── src/
│   ├── gui_app.py
│   ├── hand_detector.py
│   └── mouse_controller.py
├── requirements.txt
├── LICENSE
└── docs/   # 三语言指南、既有截图
```

使用独立的 Python 3.10 桌面环境，需有 Tkinter、摄像头访问及系统输入权限。MediaPipe 0.10.21 提供 `mp.solutions.hands`。OpenCV 只安装 `opencv-contrib-python`，避免多个包共用 `cv2` 引发冲突。下方检测器检查只处理一帧黑图，不打开摄像头。

<a id="operation"></a>

## 启动与操作

```powershell
python -m pip install -r requirements.txt
python -m pip check
python -c "import numpy as np; from src.hand_detector import HandDetector; d = HandDetector(); d.findHands(np.zeros((480, 640, 3), np.uint8)); d.hands.close()"
python main.py
```

从根目录启动。程序默认控制开启，检测固定摄像头0并请求640×480；没有相机选择菜单。主面板开关控制检测／预览，平滑值越大越慢、X/Y滑块缩小活动区从而提高灵敏度。双轴灵敏度默认为 1.50，水平和垂直边距分别为 133 和 114 像素。

启动时若无法打开摄像头 0，程序会停用控制并提示重启。检查设备连接、占用和权限后重新启动。已打开的相机短暂断帧时会释放输入并重试。缺少手别分类时显示 `N/A`，不影响有效关键点的处理。

移动用食指伸出；拇食捏合按住左键、松开释放，保持可拖动；右击需不满足移动分支，拇中捏合；滚动用三指伸出、小指收起，上下偏离初始位置，回死区停止。主窗口Esc关闭，预览窗口Esc停用控制。关闭相机预览不会关闭检测。

<a id="lifecycle"></a>

## 停用与退出

主窗口Esc关闭；OpenCV 预览窗口按 Esc 暂停控制并关闭预览。通过 GUI 恢复控制时，若预览开关仍开启，窗口会重新显示。暂停、失手、无效掌尺度、读帧失败和退出都会调用统一释放。左键连续两次释放失败时，面板显示“左键释放失败”并停用控制。检测线程运行时可重新启用以重试释放。线程异常退出后，开关会禁用，请关闭程序后重新启动。退出时仍会重试释放。若退出时仍弹出警告，请用实体鼠标按下再松开左键。相机驱动可能阻塞，等待检测线程退出设有1秒上限；这不是任意驱动都能立即终止的保证。

<a id="checks"></a>

## 检查与进一步验证

```powershell
python -B -m unittest discover -s tests -v
```

40项测试覆盖拖动释放、失败重试、退出告警、相机失败、持续右捏合、无效坐标/尺度、屏幕边界、输入错误和线程退出；使用假输入后端，没有发送OS事件。实机使用前验证物理鼠标回退、角落FAILSAFE、Esc和相机错误。历史性能数字不作为本次结果。
