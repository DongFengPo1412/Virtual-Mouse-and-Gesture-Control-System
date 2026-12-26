"""Headless regressions: backend events are recorded, never sent to the OS."""
import ast
import math
from pathlib import Path
import sys
import time
import threading
import types
import unittest
from unittest.mock import Mock, patch

sys.modules.setdefault("pyautogui", types.ModuleType("pyautogui"))
from src.mouse_controller import MouseController


class Backend:
    FAILSAFE = True
    PAUSE = 0

    def __init__(self):
        self.events = []

    def size(self): return (1920, 1080)
    def position(self): return (500, 500)
    def mouseDown(self): self.events.append("down")
    def mouseUp(self): self.events.append(("up", self.FAILSAFE))
    def rightClick(self): self.events.append("right")
    def scroll(self, value): self.events.append(("scroll", value))
    def moveTo(self, x, y): self.events.append(("move", x, y))


def hand(right=False, left=False):
    points = [[i, 300., 200.] for i in range(21)]
    points[4][1:] = (300., 200.)
    points[8][1:] = (300. if left else 350., 200.)
    points[12][1:] = (300. if right else 350., 200.)
    return points


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.backend = Backend()
        self.c = MouseController(640, 480, backend=self.backend, start_thread=False)

    def tearDown(self): self.c.close()

    def drag(self): self.c.move_and_action(hand(left=True), [0, 1, 0, 0, 0], 100.)

    def test_pause_releases_drag_and_target(self):
        self.drag(); self.c.set_active(False)
        self.assertEqual(self.backend.events, ["down", ("up", False)])
        self.assertFalse(self.c.has_target)
        self.assertTrue(self.backend.FAILSAFE)

    def test_camera_failure_and_missing_hand_release(self):
        for failure in (lambda: self.c.release_input("Camera Unavailable"),
                        lambda: self.c.move_and_action([], [], 0)):
            self.c.move_and_action(hand(), [0]*5, 100.)
            self.drag(); failure()
            self.assertFalse(self.c.is_left_clicked)
            self.assertFalse(self.c.has_target)

    def test_interrupted_drag_waits_for_a_valid_release(self):
        interruptions = {
            "lost": lambda: self.c.move_and_action([], [], 0.),
            "camera": lambda: self.c.release_input("Camera Unavailable"),
            "scale": lambda: self.c.move_and_action(hand(), [0]*5, 0.),
            "pause": lambda: self.c.set_active(False),
            "scroll": lambda: self.c.move_and_action(hand(left=True), [0, 1, 1, 1, 0], 100.),
        }
        for kind, interrupt in interruptions.items():
            with self.subTest(kind=kind):
                self.backend.events.clear()
                self.drag()
                interrupt()
                if kind == "pause":
                    self.c.set_active(True)
                self.drag()
                self.assertEqual(self.backend.events, ["down", ("up", False)])
                self.c.move_and_action(hand(), [0]*5, 100.)
                self.drag()
                self.assertEqual(self.backend.events, ["down", ("up", False), "down"])
                self.c.move_and_action(hand(), [0]*5, 100.)

    def test_right_click_is_once_per_pinch(self):
        with patch("src.mouse_controller.time.monotonic", side_effect=[1., 1.1, 1.6, 3.]):
            for _ in range(3): self.c.move_and_action(hand(right=True), [0]*5, 100.)
            self.c.move_and_action(hand(), [0]*5, 100.)
            self.c.move_and_action(hand(right=True), [0]*5, 100.)
        self.assertEqual(self.backend.events.count("right"), 2)

    def test_right_click_label_only_appears_on_dispatch(self):
        with patch("src.mouse_controller.time.monotonic", side_effect=[10., 10.2, 10.6, 10.8]):
            for release, expected in [(True, "Right Click"), (True, "Right Pinch"),
                                      (False, "Right Pinch"), (True, "Right Click")]:
                if release:
                    self.c.move_and_action(hand(), [0]*5, 100.)
                self.c.move_and_action(hand(right=True), [0]*5, 100.)
                self.assertEqual(self.c.action_val, expected)
        self.assertEqual(self.backend.events, ["right", "right"])

    def test_tracking_interruptions_do_not_rearm_a_held_right_pinch(self):
        interruptions = {
            "lost": lambda: self.c.move_and_action([], [], 0.),
            "camera": lambda: self.c.release_input("Camera Unavailable"),
            "scale": lambda: self.c.move_and_action(hand(), [0]*5, 0.),
            "pause": lambda: self.c.set_active(False),
        }
        for i, (kind, interrupt) in enumerate(interruptions.items()):
            start = 3. + 10 * i
            self.backend.events.clear()
            with self.subTest(kind=kind), patch("src.mouse_controller.time.monotonic",
                                                 side_effect=[start, start+.62, start+2.]):
                self.c.move_and_action(hand(), [0]*5, 100.)
                self.c.move_and_action(hand(right=True), [0]*5, 100.)
                interrupt()
                if kind == "pause":
                    self.c.set_active(True)
                self.c.move_and_action(hand(right=True), [0]*5, 100.)
                self.assertEqual(self.backend.events, ["right"])
                self.c.move_and_action(hand(), [0]*5, 100.)
                self.c.move_and_action(hand(right=True), [0]*5, 100.)
                self.assertEqual(self.backend.events, ["right", "right"])

    def test_zero_nan_and_incomplete_hand_release(self):
        for points, fingers, scale in [(hand(), [0]*5, 0.), (hand(), [0]*5, math.nan),
                                       (hand()[:10], [0]*5, 100.), (hand(), [], 100.)]:
            self.c.move_and_action(hand(), [0]*5, 100.)
            self.drag(); self.c.move_and_action(points, fingers, scale)
            self.assertEqual(self.c.action_val, "Invalid Hand")
            self.assertFalse(self.c.is_left_clicked)

    def test_nonfinite_coordinates_release(self):
        self.drag(); points = hand(); points[4][1] = math.inf
        self.c.move_and_action(points, [0]*5, 100.)
        self.assertFalse(self.c.is_left_clicked)

    def test_screen_targets_stay_in_pixel_bounds(self):
        points = hand(); points[5][1:] = (1e5, 1e5)
        self.c.move_and_action(points, [0, 1, 0, 0, 0], 100.)
        self.assertEqual((self.c.target_x, self.c.target_y), (1919., 1079.))

    def _one_smoothing_step(self, target):
        self.c.smoothening = 1
        self.c.clocX, self.c.clocY = self.backend.position()
        self.c.target_x, self.c.target_y = target
        self.c.has_target = True
        stop = Mock()
        stop.is_set.side_effect = [False, True]
        with patch.object(self.c, "_stop", stop):
            self.c._mouse_interpolation_loop()

    def test_corner_targets_keep_physical_failsafe_available(self):
        for x in (0, 1919):
            for y in (0, 1079):
                with self.subTest(x=x, y=y):
                    self._one_smoothing_step((x, y))
                    self.assertEqual(self.backend.events[-1], ("move", 1 if x == 0 else 1918, y))
        # Rounding the interpolated point can also land on an exact corner.
        self._one_smoothing_step((0.8, 0.1))
        self.assertEqual(self.backend.events[-1], ("move", 1, 0))
        self._one_smoothing_step((0, 140))
        self.assertEqual(self.backend.events[-1], ("move", 0, 140))
        self.assertTrue(self.backend.FAILSAFE)

    def test_physical_corner_still_stops_gesture_control_and_releases_drag(self):
        self.drag()
        self.backend.position = lambda: (0, 0)

        def move(x, y):
            if self.backend.FAILSAFE and self.backend.position() == (0, 0):
                raise RuntimeError("physical corner")
            self.fail("The backend corner guard was bypassed")

        self.backend.moveTo = move
        self._one_smoothing_step((700, 300))
        self.assertFalse(self.c.active)
        self.assertFalse(self.c.is_left_clicked)
        self.assertTrue(self.backend.FAILSAFE)
        self.assertIn("physical corner", self.c.last_error)
        self.assertEqual(self.backend.events, ["down", ("up", False)])

    def test_backend_failure_disables_and_releases(self):
        def fail(): raise RuntimeError("backend unavailable")
        self.backend.mouseDown = fail
        self.drag()
        self.assertFalse(self.c.active)
        self.assertFalse(self.c.is_left_clicked)
        self.assertIn("backend unavailable", self.c.last_error)

    def test_close_is_idempotent_and_cannot_reenable(self):
        self.drag(); self.c.close(); self.c.close(); self.c.set_active(True)
        self.assertFalse(self.c.active)
        self.assertEqual(self.backend.events.count(("up", False)), 1)

    def test_blocked_capture_releases_drag_and_ignores_late_frame(self):
        c = MouseController(640, 480, backend=self.backend)
        self.addCleanup(c.close)
        released = threading.Event()
        original = self.backend.mouseUp

        def up():
            original()
            released.set()

        self.backend.mouseUp = up
        fingers = [0, 1, 0, 0, 0]
        c.move_and_action(hand(left=True), fingers, 100.)
        c.move_and_action(hand(left=True), fingers, 100., hand_type="Left", fps=27)
        self.assertEqual((c.hand_type_val, c.fps_val), ("Left", 27))
        started = time.perf_counter()
        # No further camera callbacks until the smoothing worker initiates release.
        self.assertTrue(released.wait(2.0))
        with c._lock:
            self.assertFalse(c.is_left_clicked or c.has_target)
            self.assertEqual(c.action_val, "Frame Timeout")
            self.assertEqual((c.hand_type_val, c.fps_val), ("N/A", 0))
        c.move_and_action(hand(left=True), fingers, 100., frame_started=started, hand_type="Left", fps=27)
        self.assertEqual((c.hand_type_val, c.fps_val), ("N/A", 0))
        self.assertFalse(c.has_target)
        c.move_and_action(hand(left=True), fingers, 100.)
        self.assertEqual(self.backend.events.count("down"), 1)
        c.move_and_action(hand(), fingers, 100.)
        c.move_and_action(hand(left=True), fingers, 100.)
        self.assertEqual(self.backend.events.count("down"), 2)

    def test_delayed_frame_never_arms_a_new_click(self):
        stale = time.perf_counter() - self.c.FRAME_TIMEOUT
        self.c.move_and_action(hand(left=True), [0, 1, 0, 0, 0], 100., frame_started=stale)
        self.assertEqual(self.backend.events, [])
        self.assertFalse(self.c.has_target)

    def test_deadzone_cancels_old_motion_without_breaking_drag(self):
        self.drag()
        c = self.c
        c.clocX, c.clocY = 687., 593.
        points = hand(left=True)
        points[5][1:] = (130 + 687 * 380 / 1919, 115 + 593 * 250 / 1079)
        c.move_and_action(points, [0, 1, 0, 0, 0], 100.)
        self.assertFalse(c.has_target)
        self.assertEqual((c.target_x, c.target_y), (c.clocX, c.clocY))
        self.assertEqual(self.backend.events, ["down"])

    def test_timeout_release_failure_stays_disabled(self):
        self.drag()
        with patch.object(self.backend, "mouseUp", side_effect=RuntimeError("blocked")):
            with self.c._lock:
                self.c._expire_frame(self.c._last_frame + self.c.FRAME_TIMEOUT)
            self.assertFalse(self.c.active)
            self.assertFalse(self.c.has_target)
            self.assertTrue(self.c.is_left_clicked)
            self.assertEqual(self.c.action_val, "Release Failed")

    def test_worker_can_be_joined(self):
        c = MouseController(640, 480, backend=self.backend)
        c.close()
        self.assertFalse(c.mouse_thread.is_alive())

    def test_first_release_failure_retries_before_clearing_drag(self):
        self.drag()
        original = self.backend.mouseUp
        attempts = []

        def flaky_release():
            attempts.append((self.backend.FAILSAFE, self.c.is_left_clicked))
            if len(attempts) == 1:
                raise RuntimeError("before up")
            original()

        self.backend.mouseUp = flaky_release
        self.c.set_active(False)
        self.assertEqual(attempts, [(False, True), (False, True)])
        self.assertEqual(self.backend.events, ["down", ("up", False)])
        self.assertFalse(self.c.is_left_clicked)
        self.assertTrue(self.backend.FAILSAFE)

    def test_failed_release_stops_gestures_until_explicit_retry(self):
        self.drag()
        with patch.object(self.backend, "mouseUp", side_effect=RuntimeError("blocked")) as up:
            self.c.move_and_action(hand(), [0, 1, 1, 1, 0], 100.)
            self.assertFalse(self.c.active)
            self.assertFalse(self.c.has_target)
            self.assertTrue(self.c.is_left_clicked)
            self.assertTrue(self.backend.FAILSAFE)
            self.assertEqual(self.c.action_val, "Release Failed")
            self.assertIn("blocked", self.c.last_error)
            for _ in range(10):
                self.drag()
            self.assertEqual(up.call_count, 2)
            self.assertEqual(self.backend.events, ["down"])
            self.assertFalse(self.c.set_active(True))
            self.assertFalse(self.c.active)
        self.c.set_active(True)
        self.assertTrue(self.c.active)
        self.assertFalse(self.c.is_left_clicked)
        self.assertEqual(self.backend.events[-1], ("up", False))

    def test_close_joins_worker_even_if_release_fails(self):
        c = MouseController(640, 480, backend=self.backend)
        self.addCleanup(c.close)
        c.move_and_action(hand(left=True), [0, 1, 0, 0, 0], 100.)
        with patch.object(self.backend, "mouseUp", side_effect=RuntimeError("offline")) as up:
            self.assertFalse(c.close())
            self.assertEqual(up.call_count, 2)
            self.assertTrue(c.is_left_clicked)
            self.assertFalse(c.mouse_thread.is_alive())
        self.assertTrue(c.close())
        self.assertFalse(c.is_left_clicked)

    def camera_fixture(self):
        path = Path(__file__).parents[1] / "src/gui_app.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        methods = {"_detection_loop", "_toggle_system", "_update_telemetry_loop",
                   "_create_widgets", "_update_sens_x", "_update_sens_y"}
        nodes = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name in methods]
        scope = {"cv2": Mock(), "time": Mock()}
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), scope)
        app = Mock(controller=self.c, running=True, _preview_enabled=False)
        app.detection_thread.is_alive.return_value = False
        app.switch_system.get.return_value = True
        return scope, app

    def test_sensitivity_round_trip_preserves_initial_cursor_mapping(self):
        scope, app = self.camera_fixture()
        scope["ctk"] = Mock()
        scope["ctk"].CTkSlider.side_effect = lambda *args, **kwargs: Mock()
        for name in ("_update_sens_x", "_update_sens_y"):
            setattr(app, name, scope[name].__get__(app))
        # CTkSlider.set() updates the slider without calling its command.
        scope["_create_widgets"](app)
        app.sens_x_slider.set.assert_called_once_with(1.5)
        app.sens_y_slider.set.assert_called_once_with(1.5)
        points = hand()
        points[5][1:] = (133., 115.)

        def mapped():
            self.c.move_and_action(points, [0, 1, 0, 0, 0], 100.)
            return self.c.frameR_x, self.c.frameR_y, self.c.target_x, self.c.target_y

        initial = mapped()
        app._update_sens_x(2.)
        app._update_sens_y(2.)
        self.assertEqual(mapped()[:2], (180, 146))
        for value in (1.5, 1.497, 1.504):  # all displayed as 1.50
            app._update_sens_x(value)
            app._update_sens_y(value)
            self.assertEqual(mapped(), initial)
        self.assertEqual(initial[:2], (133, 114))
        self.assertEqual(self.backend.events, [])

    def test_resume_during_capture_skips_old_frame_before_detection(self):
        self._resume_in_frame(during_read=True)

    def test_resume_during_drawing_skips_old_frame_before_display(self):
        self._resume_in_frame(during_read=False)

    def _resume_in_frame(self, during_read):
        scope, app = self.camera_fixture()
        video = scope["cv2"]
        app._preview_enabled = True
        scope["time"].perf_counter.side_effect = time.perf_counter
        app.detector.findPosition.return_value = [], None
        cap = video.VideoCapture.return_value

        def resume():
            self.c.set_active(False)
            self.c.set_active(True)

        def capture():
            if cap.read.call_count == 1 and during_read:
                resume()
            if cap.read.call_count > 2:
                app.running = False
            return True, Mock()

        def draw(*args):
            if not during_read and video.putText.call_count == 1:
                resume()

        cap.read.side_effect = capture
        video.putText.side_effect = draw
        video.waitKey.return_value = -1
        scope["_detection_loop"](app)
        self.assertEqual(cap.read.call_count, 3)
        self.assertEqual(app.detector.findHands.call_count, 1 if during_read else 2)
        video.imshow.assert_called_once()
        self.assertEqual(self.backend.events, [])

    def test_preview_rejects_slow_capture(self):
        self._check_preview_timeout("capture")

    def test_preview_rejects_slow_detection(self):
        self._check_preview_timeout("detection")

    def test_preview_rejects_slow_drawing_at_age_limit(self):
        self._check_preview_timeout("draw")

    def _check_preview_timeout(self, stage):
        scope, app = self.camera_fixture()
        app._preview_enabled = True
        video = scope["cv2"]
        cap = video.VideoCapture.return_value
        now = 10.
        shown = []

        def slow_step(phase):
            nonlocal now
            if cap.read.call_count == 2 and phase == stage:
                now += self.c.FRAME_TIMEOUT if phase == "draw" else 0.8

        def capture():
            nonlocal now
            if cap.read.call_count > 4:
                app.running = False
            now += 0.125
            slow_step("capture")
            return True, Mock()

        def detect(img, draw):
            slow_step("detection")
            return img

        def draw(img, text, *args):
            if text == "Active Area":
                slow_step("draw")

        scope["time"].perf_counter.side_effect = lambda: now
        cap.read.side_effect = capture
        app.detector.findHands.side_effect = detect
        app.detector.findPosition.return_value = hand(), None
        app.detector.fingersUp.return_value = [0] * 5
        app.detector.getPalmScale.return_value = 100.
        video.putText.side_effect = draw
        def display(*_):
            shown.append((cap.read.call_count, self.c.fps_val))
            if cap.read.call_count == 4:
                app.running = False

        video.imshow.side_effect = display
        video.waitKey.return_value = -1
        with patch("src.mouse_controller.time.perf_counter", side_effect=lambda: now):
            scope["_detection_loop"](app)
        self.assertEqual(shown, [(1, 0), (3, 0), (4, 8)])
        video.destroyWindow.assert_called_once_with("AI Virtual Mouse Monitor")
        self.assertEqual(self.backend.events, [])

    def test_pause_during_capture_discards_late_preview(self):
        scope, app = self.camera_fixture()
        app._preview_enabled = True
        video = scope["cv2"]
        app.detector.findPosition.return_value = [], None
        scope["time"].perf_counter.return_value = 1.
        scope["time"].sleep.side_effect = lambda _: setattr(app, "running", False)

        def pause_read():
            self.c.set_active(False)
            return True, Mock()

        video.VideoCapture.return_value.read.side_effect = pause_read
        scope["_detection_loop"](app)
        video.imshow.assert_not_called()
        app.detector.findHands.assert_not_called()
        self.assertEqual(self.backend.events, [])

    def test_pause_during_drawing_closes_open_preview_without_another_frame(self):
        scope, app = self.camera_fixture()
        app._preview_enabled = True
        video = scope["cv2"]
        video.VideoCapture.return_value.read.return_value = True, Mock()
        video.waitKey.return_value = -1
        app.detector.findPosition.return_value = [], None
        scope["time"].perf_counter.return_value = 1.
        scope["time"].sleep.side_effect = lambda _: setattr(app, "running", False)

        def draw(*args):
            if video.imshow.called:
                self.c.set_active(False)

        video.putText.side_effect = draw
        scope["_detection_loop"](app)
        video.imshow.assert_called_once()
        video.destroyWindow.assert_called_once_with("AI Virtual Mouse Monitor")
        self.assertEqual(self.backend.events, [])

    def test_preview_escape_closes_window_while_paused(self):
        scope, app = self.camera_fixture()
        app._preview_enabled = True
        video = scope["cv2"]
        video.VideoCapture.return_value.read.return_value = True, Mock()
        app.detector.findPosition.return_value = [], None
        scope["time"].perf_counter.return_value = 1.
        video.waitKey.return_value = 27
        scope["time"].sleep.side_effect = lambda _: setattr(app, "running", False)

        scope["_detection_loop"](app)

        video.imshow.assert_called_once()
        video.destroyWindow.assert_called_once_with("AI Virtual Mouse Monitor")
        video.VideoCapture.return_value.read.assert_called_once()
        scope["time"].sleep.assert_called_once_with(0.1)

    def test_frame_loss_clears_preview_and_restarts_fps_on_recovery(self):
        scope, app = self.camera_fixture()
        app._preview_enabled = True
        video = scope["cv2"]
        video.waitKey.return_value = -1
        video.VideoCapture.return_value.read.side_effect = [
            (True, Mock()), (True, Mock()), (False, None), (False, None),
            (True, None), (True, Mock(size=0)), (True, Mock()), (True, Mock()),
        ]
        app.detector.findPosition.return_value = hand(), None
        app.detector.getHandedness.return_value = "Left"
        app.detector.fingersUp.return_value = [0] * 5
        app.detector.getPalmScale.return_value = 100.
        frames, failures = [], []

        def snapshot(*_):
            frames.append((self.c.fps_val, self.c.hand_type_val))
            if len(frames) == 4:
                app.running = False

        video.imshow.side_effect = snapshot
        # Capture, detection and preview timestamps, or just capture on a failed read.
        ticks = iter([0., 0.01, 0.01, 0.02, 0.05, 0.05, 0.06, 0.09, 0.12, 0.15,
                      0.2, 0.25, 0.25, 0.3, 0.375, 0.375])
        now = 0.

        def advance():
            nonlocal now
            now = next(ticks)
            return now

        scope["time"].perf_counter.side_effect = advance
        scope["time"].sleep.side_effect = lambda _: failures.append(
            (self.c.fps_val, self.c.hand_type_val, self.c.action_val, video.destroyWindow.call_count)
        )
        # Drive the controller and camera with the same monotonic clock.
        with patch("src.mouse_controller.time.perf_counter", side_effect=lambda: now):
            scope["_detection_loop"](app)

        self.assertEqual(failures, [(0, "N/A", "Camera Unavailable", 1)] * 4)
        self.assertEqual(frames, [(0, "Left"), (25, "Left"), (0, "Left"), (8, "Left")])
        video.destroyWindow.assert_called_once_with("AI Virtual Mouse Monitor")

    def test_unopened_camera_stops_without_polling_and_releases_drag(self):
        scope, app = self.camera_fixture()
        cap = scope["cv2"].VideoCapture.return_value
        cap.isOpened.return_value = False
        cap.read.side_effect = AssertionError("unopened capture must not be polled")
        self.drag()
        scope["_detection_loop"](app)
        cap.read.assert_not_called()
        cap.set.assert_not_called()
        cap.release.assert_called_once()
        app.detector.hands.close.assert_called_once()
        self.assertEqual(self.backend.events, ["down", ("up", False)])
        scope["_toggle_system"](app)
        scope["_update_telemetry_loop"](app)
        self.assertFalse(self.c.active)
        app.switch_system.configure.assert_called_with(state="disabled")
        app.status_value.configure.assert_any_call(text="相机不可用，请重启")

    def test_handedness_can_be_missing_and_recover(self):
        d = self.make_detector()
        ns = types.SimpleNamespace
        self.assertEqual(d.getHandedness(), "N/A")
        for missing in (None, [], [None], [ns(classification=[])],
                        [ns(classification=[ns(label="unknown")])]):
            d.results = ns(multi_handedness=missing)
            self.assertEqual(d.getHandedness(), "N/A")
        d.results = ns(multi_handedness=[ns(classification=[ns(label=label)])
                                        for label in ("Left", "Right")])
        self.assertEqual([d.getHandedness(i) for i in (-1, 0, 1, 2)],
                         ["N/A", "Left", "Right", "N/A"])

    def test_scroll_takes_priority_over_both_pinches(self):
        self.drag()
        for points in (hand(left=True), hand(right=True)):
            self.c.move_and_action(points, [0, 1, 1, 1, 0], 100.)
            self.assertEqual(self.c.action_val, "Scrolling")
        self.assertEqual(self.backend.events, ["down", ("up", False)])

    def test_camera_creation_failure_disables_switch_and_closes_detector(self):
        scope, app = self.camera_fixture()
        scope["cv2"].VideoCapture.side_effect = RuntimeError("open failed")
        scope["_detection_loop"](app)
        app.detector.hands.close.assert_called_once()
        self.assertFalse(self.c.active)
        self.assertIn("open failed", self.c.last_error)
        scope["_toggle_system"](app)
        scope["_update_telemetry_loop"](app)
        self.assertFalse(self.c.active)
        app.switch_system.configure.assert_called_with(state="disabled")
        app.status_value.configure.assert_any_call(text="检测停止，请重启")

    def test_camera_setup_exception_releases_capture_and_drag(self):
        scope, app = self.camera_fixture()
        cap = scope["cv2"].VideoCapture.return_value
        cap.set.side_effect = RuntimeError("setup failed")
        self.drag()
        scope["_detection_loop"](app)
        self.assertFalse(self.c.active)
        self.assertEqual(self.backend.events, ["down", ("up", False)])
        cap.release.assert_called_once()
        app.detector.hands.close.assert_called_once()

    def test_detector_exception_after_read_retry_cannot_be_reenabled(self):
        scope, app = self.camera_fixture()
        cap = scope["cv2"].VideoCapture.return_value
        cap.read.side_effect = [(False, None), (True, object())]
        app.detector.findHands.side_effect = RuntimeError("detector stopped")
        scope["_detection_loop"](app)
        self.assertEqual(cap.read.call_count, 2)
        self.assertIn("detector stopped", self.c.last_error)
        scope["_toggle_system"](app)
        self.assertFalse(self.c.active)
        cap.release.assert_called_once()
        app.detector.hands.close.assert_called_once()

    def test_camera_read_exception_preserves_pending_release_warning(self):
        scope, app = self.camera_fixture()
        cap = scope["cv2"].VideoCapture.return_value
        cap.read.side_effect = RuntimeError("read failed")
        self.drag()
        with patch.object(self.backend, "mouseUp", side_effect=RuntimeError("release failed")):
            scope["_detection_loop"](app)
            scope["_update_telemetry_loop"](app)
        app.status_value.configure.assert_any_call(text="左键释放失败")
        self.assertFalse(self.c.active)
        self.assertTrue(self.c.is_left_clicked)
        self.assertTrue(self.c.close())

    def test_shutdown_warns_when_release_remains_pending(self):
        path = Path(__file__).parents[1] / "src/gui_app.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        close = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_on_closing")
        scope = {"messagebox": Mock()}
        exec(compile(ast.Module(body=[close], type_ignores=[]), str(path), "exec"), scope)
        app = Mock(controller=self.c, running=True)
        self.drag()
        with patch.object(self.backend, "mouseUp", side_effect=RuntimeError("shutdown blocked")):
            scope["_on_closing"](app)
        scope["messagebox"].showwarning.assert_called_once()
        self.assertIn("shutdown blocked", scope["messagebox"].showwarning.call_args.args[1])
        app.destroy.assert_called_once()

    def make_detector(self):
        p = Path(__file__).parents[1] / "src/hand_detector.py"
        tree = ast.parse(p.read_text(encoding="utf-8"))
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef))
        scope = {"math": math, "cv2": Mock()}
        exec(compile(ast.Module(body=[cls], type_ignores=[]), str(p), "exec"), scope)
        detector = scope[cls.name].__new__(scope[cls.name])
        return detector

    def test_detector_discards_nonfinite_landmarks_before_drawing_and_recovers(self):
        d = self.make_detector()
        d.mpDraw, d.mpHands, d.hands = Mock(), Mock(), Mock()
        img = types.SimpleNamespace(shape=(480, 640, 3))
        points = [types.SimpleNamespace(x=0.5, y=0.5) for _ in range(21)]
        d.hands.process.return_value.multi_hand_landmarks = [types.SimpleNamespace(landmark=points)]
        for i, axis, value in [(0, "x", math.nan), (20, "y", math.inf), (5, "x", -math.inf)]:
            with self.subTest(i=i, value=value):
                setattr(points[i], axis, value)
                d.findHands(img)
                self.assertEqual(d.findPosition(img), ([], []))
                self.assertEqual(d.lmList, [])
                d.mpDraw.draw_landmarks.assert_not_called()
                setattr(points[i], axis, 0.5)
        d.findHands(img)
        self.assertEqual(len(d.findPosition(img)[0]), 21)
        d.mpDraw.draw_landmarks.assert_called_once()

    def test_empty_frame_fps_expires_without_a_hand(self):
        for _ in range(2):
            self.c.move_and_action([], [], 0, fps=27)
        self.assertEqual(self.c.fps_val, 27)
        self.c._expire_frame(self.c._last_frame + self.c.FRAME_TIMEOUT)
        self.assertEqual(self.c.fps_val, 0)
        self.c.move_and_action(hand(), [0]*5, 100., hand_type="Right", fps=1)
        self.assertEqual((self.c.hand_type_val, self.c.fps_val), ("Right", 0))

    def test_detector_rejects_degenerate_palm(self):
        detector = self.make_detector()
        detector.lmList = [[i, 0., 0.] for i in range(21)]
        self.assertEqual(detector.fingersUp(), [])


if __name__ == "__main__": unittest.main()
