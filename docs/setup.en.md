# Virtual Mouse and Gesture Control — Setup and operation

[简体中文](setup.zh-CN.md) · **English** · [日本語](setup.ja.md) · [Overview](../README.md)

<a id="structure"></a>

## Structure and environment

```text
.
├── main.py
├── src/
│   ├── gui_app.py
│   ├── hand_detector.py
│   └── mouse_controller.py
├── requirements.txt
├── LICENSE
└── docs/   # trilingual guides and existing screenshots
```

Use an isolated Python 3.10 desktop environment with Tkinter, camera access and OS input permissions. MediaPipe 0.10.21 provides `mp.solutions.hands`. Install only `opencv-contrib-python` for OpenCV to avoid conflicting `cv2` packages. The detector check below processes a black frame without opening the camera.

<a id="operation"></a>

## Launch and controls

```powershell
python -m pip install -r requirements.txt
python -m pip check
python -c "import numpy as np; from src.hand_detector import HandDetector; d = HandDetector(); d.findHands(np.zeros((480, 640, 3), np.uint8)); d.hands.close()"
python main.py
```

Launch from the root. Control starts enabled; camera 0 requests 640×480, without a camera-selection menu. Switches control detection/preview. Higher smoothing slows response; X/Y sliders shrink the active area to increase sensitivity. Both sliders start at 1.50, with horizontal and vertical margins of 133 and 114 pixels respectively.

If camera 0 fails to open at startup, control is disabled and the panel prompts you to restart. Check the connection, camera permissions and other applications using the camera before restarting. A transient read failure on an open camera releases input and retries. Missing handedness displays as `N/A` while valid landmarks remain usable.

Extend index to move; pinch thumb/index to hold left and release to finish drag. Right pinch uses thumb/middle only when movement is not selected. Scroll with three fingers up/little down, displacing from the entry center; recenter to stop. Esc closes the main window or disables control from the preview. Hiding preview does not stop detection.

<a id="lifecycle"></a>

## Disable and exit

Esc in the main window closes it; Esc in the OpenCV window pauses control and closes the preview. Re-enable control in the GUI to restore the preview if selected. Pause, missing/invalid hands, failed camera reads, and exit use shared release. If two consecutive release attempts fail, the panel shows “左键释放失败” and disables control. Re-enabling while detection is running or exiting retries the release. If detection terminates after an exception, the switch is disabled. Restart the app to resume control. If a warning persists at exit, press and release the left button on a physical mouse. Detection-thread join has a one-second timeout; it cannot guarantee immediate termination of every blocking camera driver.

<a id="checks"></a>

## Checks and further validation

```powershell
python -B -m unittest discover -s tests -v
```

40 tests cover drag release, retries, shutdown warnings, camera failure, held right pinch, invalid coordinates/scale, screen bounds, input failures, and worker exit using a fake input backend. No OS events are emitted. Validate physical-input fallback, corner FAILSAFE, Esc, and camera errors on the target desktop. Historical performance numbers are not new results.
