# Virtual Mouse and Gesture Control

A camera-driven gesture mouse using MediaPipe Hands, OpenCV, PyAutoGUI, and CustomTkinter.

[简体中文](README_ZH.md) · **English** · [日本語](README_JA.md)

**Explore:** [Technical notes](docs/technical-notes.en.md) · [Setup and operation](docs/setup.en.md)

Existing hand-landmark inference is connected to desktop input through joint tracking, palm-scale ratios, smoothing, and gesture states. Vision, cursor convergence, and GUI updates run separately. No project-trained hand model or reproducible industrial/fixed-latency performance is claimed.

## Architecture

```mermaid
flowchart LR
    Camera[Mirrored camera 0] --> Hands[MediaPipe Hands]
    Hands --> Rules[2D landmarks and gesture rules]
    Rules --> Target[Landmark5 screen target]
    Target --> Smooth[Independent adaptive smoothing]
    Smooth --> OS[PyAutoGUI cursor and input]
    Rules --> OS
    GUI[CustomTkinter controls] --> Rules
    GUI --> Smooth
    Rules --> Status[Action and loop FPS]
```

The detection worker requests 640×480. Another daemon sleeps `1/180 s` between smoothing iterations; GUI telemetry updates every 100 ms. These are scheduling settings, not measured 180 Hz input or camera performance.

## Controls and implementation

| Action | Actual condition |
| :--- | :--- |
| Move | Outside scroll mode, index extended or left button held; always track index-base Landmark 5. |
| Left/drag | In the movement branch, thumb/index-tip distance divided by palm scale below 0.35 triggers mouseDown; release triggers mouseUp. |
| Right click | Outside movement and scrolling, pinch thumb and middle finger once (ratio < 0.35). After a pause or lost tracking, a held pinch stays latched. A second click requires an observed release and a gap of more than 0.5 s. `Right Click` indicates a dispatched click. `Right Pinch` indicates a pinch without a new click. |
| Scroll | Index/middle/ring extended, little finger folded; middle-base vertical offset from entry acts as a joystick. |
| GUI | A pause discards frames in capture or drawing, even after an immediate resume. The preview drops frames aged 0.5 s or more since capture began and resumes on the next fresh frame. Control/preview toggles, smoothing 1–15, X/Y sensitivity 1–3, handedness/action/loop FPS. Returning both sliders to 1.50 restores the initial mapping. |

Palm scale is the 2D wrist-to-Landmark 9 distance. Camera deadzone 0.6 pixels and target deadzone 1.5 pixels accompany distance-dependent smoothing. [Equations and branch priority](docs/technical-notes.en.md).

Nonfinite x/y coordinates invalidate the hand before drawing or computing bounds. After 0.5 s without fresh frames, the smoothing worker clears the target, hand label and FPS and releases any drag. After a timeout, pause, tracking loss, camera error or switch to scrolling, a new drag requires a visible release of the previous pinch. On a missed frame, the app closes the preview, clears the hand label and resets FPS to zero while it retries. FPS resumes after two fresh frames. If an exception ends detection, the panel disables the switch and prompts a restart.

## Demonstration and evidence

![Historical control panel](docs/images/gui_dashboard.png)

Historical tracking/pinch views are in the [notes](docs/technical-notes.en.md#evidence). The 180 Hz card is fixed text, not telemetry. Reproducible CPU/memory/latency/multi-resolution benchmark records are absent.

All 42 [headless regression tests](tests/test_input_lifecycle.py) passed with a simulated input backend. They cover drag release and retry, right-click latching, invalid tracking data, screen bounds, shutdown warnings and worker cleanup. Even at smoothing level 1, gesture-driven movement avoids the four corner pixels. Moving the physical mouse to a corner still triggers the fail-safe.

## Quick start

```powershell
python -m pip install -r requirements.txt
python main.py
```

Use an isolated desktop Python 3.10 environment with camera and input permissions. The requirements pin MediaPipe 0.10.21 for `mp.solutions.hands`. Control is enabled at startup and camera 0 is opened. Read [operation and exit limitations](docs/setup.en.md) before use. There is no network controller or project-checkpoint preparation step.

## Limits and next steps

The x/y rules do not provide full 3D invariance; an open palm can still move. Pause, hand loss, camera failure and exit share the same release path. If both the initial release and one retry fail, control stops and the GUI displays a warning. Right click uses a pinch edge; degenerate palm scales are rejected. Shared input state is locked and the smoothing worker has a stop/join lifecycle.

Live camera and GUI behavior, OS input, camera-driver shutdown and end-to-end latency still need verification on the target desktop.

## Attribution and license

Maintained by **Chaoran Liu / 刘超然**. MediaPipe supplies detection/landmark models; project code integrates rules, input, smoothing, and GUI. MCP here means the metacarpophalangeal joint, not Model Context Protocol.

Code: [MIT](LICENSE); dependencies retain their licenses. [Technical notes](docs/technical-notes.en.md) · [Setup](docs/setup.en.md)
