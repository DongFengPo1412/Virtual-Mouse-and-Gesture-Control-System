# Virtual Mouse and Gesture Control — Technical notes

[简体中文](technical-notes.zh-CN.md) · **English** · [日本語](technical-notes.ja.md) · [Overview](../README.md)

<a id="source-map"></a>

## Modules and calls

| File | Responsibility |
| :--- | :--- |
| [main.py](../main.py) | Instantiate VirtualMouseApp/start its loop. |
| [src/gui_app.py](../src/gui_app.py) | Camera, mirroring, preview, workers, controls, telemetry. |
| [src/hand_detector.py](../src/hand_detector.py) | Hands wrapper,21 float x/y landmarks, handedness, finger rules, palm scale. |
| [src/mouse_controller.py](../src/mouse_controller.py) | np.interp mapping, smoothing, button/scroll state, PyAutoGUI. |

Python imports `src` as a namespace package. The [requirements](../requirements.txt) pin `opencv-contrib-python==4.11.0.86` and `mediapipe==0.10.21`, require `numpy<2` and leave PyAutoGUI and CustomTkinter unpinned.

<a id="detection"></a>

## Landmarks and scale

GUI selects one hand,`model_complexity=0`, detection 0.75/tracking 0.55. Wrapper defaults 0.7/0.5 are not the entry's settings. MediaPipe receives RGB; the wrapper retains 21 x/y points and discards z. Floating coordinates are not measured subpixel physical accuracy.

```math
S=\sqrt{(x_9-x_0)^2+(y_9-y_0)^2},\qquad r_{ij}=\frac{\sqrt{(x_i-x_j)^2+(y_i-y_j)^2}}{S}
```

Thumb 4-to-5/S uses 0.58; other fingertip-to-wrist ratios use 1.35/1.35/1.35/1.25. Image-plane distances are rotation-invariant, while perspective, occlusion and side views can still affect the rules. `getPalmScale` returns zero when fewer than ten landmarks are available; `fingersUp` and the controller reject nonfinite or near-zero scales and clear input state.

The auxiliary `findDistance(draw=True)` converts coordinates to integers before OpenCV drawing. The main GUI does not call this helper, and live-camera validation of that path was not performed.

<a id="mapping"></a>

## Mapping and adaptive smoothing

Tracking always uses Landmark 5; it does not switch or freeze at click onset. `np.interp` maps the reduced active area to screen coordinates and clamps outside endpoints. There is no distortion calibration or extra gamma sensitivity multiplier:

```math
X=(W_s-1)\mathrm{clip}\left(\frac{x_5-R_x}{640-2R_x},0,1\right),\quad Y=(H_s-1)\mathrm{clip}\left(\frac{y_5-R_y}{480-2R_y},0,1\right)
```

At startup and after each slider adjustment, the GUI uses the displayed two-decimal sensitivity values to calculate margins of `int(320-280/vx)` and `int(240-188/vy)` pixels. At 1.50 on both axes, these are 133 and 114 pixels. The GUI resizes frames to 640×480 before detection, so mapping uses that processing size. Multi-monitor and OS-scaling behavior still require live validation.

The coefficient uses remaining target distance d, not time-measured hand velocity:

```math
\alpha=\frac4{\max(1,s)}\left[0.008+(0.25-0.008)\min\left(1,(d/45)^2\right)\right],\quad \hat p_{t+1}=\hat p_t+\alpha(p_{target}-\hat p_t)
```

For s=4 the range is 0.008–0.25; s=1 can reach 1.0. It is not the old 0.05–0.95 formula, bilinear interpolation, or a Kalman filter. Calculation/system calls precede sleep 1/180, so 180 Hz is not guaranteed.

<a id="states"></a>

## Priority and lifecycle

Inactive or invalid input releases control. For valid frames, scrolling takes precedence over movement and left drag, followed by right click and idle. Entering scroll releases a held left button. Right click fires on the pinch edge and requires a release and more than 0.5 s between clicks. An open palm can move the pointer. Left drag uses down/up events with no separate double-click classifier.

Scroll still requires index/middle/ring up and little down. Landmark9 entry y is the center, with a 15-pixel deadzone and factor 0.25. Input checks require 21 finite points, five finger states, and a positive finite palm scale.

`set_active`, `release_input`, and `close` share cleanup. An RLock protects input state; an Event stops the smoothing thread and close joins it. GUI failure/finally paths release input and camera resources. PyAutoGUI FAILSAFE stays enabled; only forced left-button release temporarily bypasses the corner check under the lock, restoring it immediately. The worker reads a GUI-cached preview boolean. After interpolation and integer conversion, a destination on an exact corner moves one pixel inward along the x-axis. All other edge pixels retain their original mapping.

The held flag clears only after `mouseUp()` returns successfully. Each release request makes at most two attempts. If both fail, tracking stops and the pending release is retained. Re-enabling or closing retries the release. Inactive frames never initiate retries.

Frame age includes camera reads and hand detection. Late frames cannot restart a drag. After drawing and before display, the preview checks the same 0.5 s limit, closes the window on timeout and resets the FPS baseline. A new target within 1.5 pixels of the smoothed position cancels the previous movement.

<a id="evidence"></a>

## Historical views and measurement limits

| Historical tracking | Historical pinch |
| :---: | :---: |
| ![Tracking](images/demo_cursor_tracking.png) | ![Pinch](images/demo_pinch_click.png) |

The 180 Hz card now labels a loop target, not measured input performance. Camera frames are resized to 640×480 before analysis; screen targets lie between zero and width/height minus one. 42 regressions use an injected fake backend without desktop events; four sources parse. Live camera/GUI behavior and blocking drivers remain platform-dependent tests.
