# Virtual Mouse and Gesture Control — 技术说明

**简体中文** · [English](technical-notes.en.md) · [日本語](technical-notes.ja.md) · [项目首页](../README_ZH.md)

<a id="source-map"></a>

## 模块与调用链

| 文件 | 实际责任 |
| :--- | :--- |
| [main.py](../main.py) | 实例化VirtualMouseApp并启动事件循环。 |
| [src/gui_app.py](../src/gui_app.py) | 摄像头、镜像、预览、线程、设置及状态轮询。 |
| [src/hand_detector.py](../src/hand_detector.py) | Hands封装、21点x/y浮点坐标、手别、指伸展和掌尺度。 |
| [src/mouse_controller.py](../src/mouse_controller.py) | np.interp映射、平滑、按键与滚动状态、PyAutoGUI调用。 |

Python 将 `src` 作为命名空间包导入。[依赖清单](../requirements.txt)固定 `opencv-contrib-python==4.11.0.86` 和 `mediapipe==0.10.21`，要求 `numpy<2`，未限定 PyAutoGUI 和 CustomTkinter 的版本。

<a id="detection"></a>

## 关键点和尺度

GUI选择单手、`model_complexity=0`、检测阈值0.75、跟踪0.55；包装类默认值0.7/0.5不是主入口实参。RGB图交给MediaPipe，取其21点x/y，忽略z。保留浮点坐标不等于亚像素级物理精度测量。

```math
S=\sqrt{(x_9-x_0)^2+(y_9-y_0)^2},\qquad r_{ij}=\frac{\sqrt{(x_i-x_j)^2+(y_i-y_j)^2}}{S}
```

拇指4到5距离／S阈值0.58；其余指尖到腕0阈值为1.35/1.35/1.35/1.25。二维平面距离对图像内旋转有一定不变性，透视、遮挡和侧手仍会影响规则。`getPalmScale`在不足10个点、无法访问0/9号点时返回0；`fingersUp`和控制器会拒绝非有限或接近零的掌尺度，清理输入状态。

辅助函数`findDistance(draw=True)`先将坐标转为整数再调用OpenCV绘图；主GUI不调用该辅助路径。本次未对其进行摄像头联调验证。

<a id="mapping"></a>

## 映射与自适应平滑

相机坐标始终用Landmark5，并非点击前后切换或冻结。`np.interp`在缩减活动区内线性映射，越界取端点；没有畸变标定或额外gamma灵敏度乘数：

```math
X=(W_s-1)\mathrm{clip}\left(\frac{x_5-R_x}{640-2R_x},0,1\right),\quad Y=(H_s-1)\mathrm{clip}\left(\frac{y_5-R_y}{480-2R_y},0,1\right)
```

界面初始化和滑块调节都按显示的两位小数计算边距，水平和垂直方向分别采用 `int(320-280/vx)` 和 `int(240-188/vy)`。双轴灵敏度为 1.50 时，边距分别为 133 和 114 像素。GUI在检测前将帧统一缩放到640×480，因此映射使用该处理尺寸；多屏与系统缩放的实际体验仍需验证。

以目标到当前平滑位置的剩余距离d，而非按时间测得速度，计算：

```math
\alpha=\frac4{\max(1,s)}\left[0.008+(0.25-0.008)\min\left(1,(d/45)^2\right)\right],\quad \hat p_{t+1}=\hat p_t+\alpha(p_{target}-\hat p_t)
```

s=4时范围0.008–0.25，s=1可到1.0；不是旧版0.05–0.95，也不是双线性或Kalman滤波。线程每次还需计算与系统调用，再sleep1/180，因此没有固定180 Hz保证。

<a id="states"></a>

## 状态优先级和生命周期

停用或输入无效时先释放控制。有效帧按滚动、移动与左键拖动、右键、待机的顺序判定。三指滚动会松开拖动中的左键。右击仅在捏合开始时触发，两次触发需松开并间隔超过 0.5 秒。张掌也可能移动光标。左键使用按下和松开事件，没有单独的双击分类。

滚动仍为食指/中指/无名指伸出、小指收起；Landmark9初始y为中心，死区15像素、比例0.25。输入加入21点、有限坐标、5指状态及正掌尺度检查。

`set_active`、`release_input`、`close`统一清理。共享输入状态由RLock保护，平滑线程用Event退出并join；GUI失败与finally也清理输入/相机。保持PyAutoGUI FAILSAFE开启，仅强制释放左键时在锁内临时绕过角落检查并立即恢复。后台读取的是GUI缓存的预览布尔值。平滑插值取整后，若目标恰好位于屏幕四角之一，程序仅将横坐标向内移 1 像素。其他边缘位置保持原映射。

`mouseUp()` 正常返回后才清除左键按下标记。每次释放最多尝试两次，连续失败会保留待释放状态、清空移动目标并停用控制。再次启用或退出时重新尝试，停用期间不会逐帧重试。

帧龄从开始读帧时算起，包含相机读取和手部检测耗时。迟到帧不能重新触发拖动。预览在绘制后、显示前再次检查 0.5 秒的时限，超时时关闭旧窗口并重置帧率计算。新目标进入当前平滑位置的 1.5 像素死区时，取消对旧目标的追踪。

<a id="evidence"></a>

## 历史画面和测量边界

| 历史移动 | 历史捏合 |
| :---: | :---: |
| ![移动](images/demo_cursor_tracking.png) | ![捏合](images/demo_pinch_click.png) |

180 Hz是线程循环目标，当前界面明确标注目标；没有实测输入刷新率。相机帧统一缩放到640×480后分析，映射终点为屏幕合法像素范围0至宽/高减1。42项回归使用注入的假输入后端，不操作真实桌面；四份源码解析通过。实际相机、GUI、驱动阻塞与OS事件仍需平台测试。
