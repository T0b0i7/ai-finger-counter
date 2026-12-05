# Ces tests vérifient le démarrage, l'arrêt et la fermeture de l'application.
from threading import Event

from src.app import FingerCounterApp
from src.game_engine import GameSnapshot, GameStatus


class FakeRoot:
    def __init__(self):
        self.callbacks = {}
        self.cancelled = []
        self.destroyed = False
        self._next_id = 0

    def protocol(self, name, callback):
        self.close_callback = callback

    def after(self, delay, callback):
        self._next_id += 1
        callback_id = f"after-{self._next_id}"
        self.callbacks[callback_id] = callback
        return callback_id

    def after_cancel(self, callback_id):
        self.cancelled.append(callback_id)
        self.callbacks.pop(callback_id, None)

    def destroy(self):
        self.destroyed = True


class FakeCamera:
    def __init__(self, opens=True):
        self.opens = opens
        self.released = Event()
        self.open_calls = 0

    def open(self):
        self.open_calls += 1
        return self.opens

    def read(self):
        return False, None

    def release(self):
        self.released.set()


class BlockingFakeCamera(FakeCamera):
    def __init__(self):
        super().__init__()
        self.read_started = Event()
        self.allow_read_to_finish = Event()

    def read(self):
        self.read_started.set()
        self.allow_read_to_finish.wait(timeout=2.0)
        return False, None


class FakeDetector:
    def __init__(self):
        self.closed = Event()

    def close(self):
        self.closed.set()


def _wait_for_worker(app):
    worker = app._worker
    assert worker is not None
    worker.join(timeout=2.0)
    assert not worker.is_alive()


def test_stop_and_close_release_resources_once_and_cancel_ui_callback():
    root = FakeRoot()
    camera = BlockingFakeCamera()
    detector = FakeDetector()
    app = FingerCounterApp(
        root,
        camera_factory=lambda: camera,
        detector_factory=lambda: detector,
        build_ui=False,
    )

    app.start_camera()
    assert camera.read_started.wait(timeout=2.0)
    worker = app._worker
    app.stop_camera()
    assert worker is not None and worker.is_alive()
    camera.allow_read_to_finish.set()
    _wait_for_worker(app)
    app.stop_camera()
    app.stop_camera()
    app.on_close()
    callback_count = len(root.callbacks)
    app._poll_updates()

    assert camera.released.is_set()
    assert detector.closed.is_set()
    assert root.destroyed
    assert root.cancelled == ["after-1"]
    assert len(root.callbacks) == callback_count == 0


def test_camera_open_failure_is_reported_without_creating_detector():
    root = FakeRoot()
    camera = FakeCamera(opens=False)
    detector_factory_called = Event()

    def make_detector():
        detector_factory_called.set()
        return FakeDetector()

    app = FingerCounterApp(
        root,
        camera_factory=lambda: camera,
        detector_factory=make_detector,
        build_ui=False,
    )

    app.start_camera()
    _wait_for_worker(app)

    assert "webcam" in app.status_text.lower()
    assert not detector_factory_called.is_set()
    assert camera.released.is_set()
    app.on_close()


def test_detector_setup_failure_is_reported_and_camera_is_released():
    root = FakeRoot()
    camera = FakeCamera()

    def fail_to_create_detector():
        raise FileNotFoundError("hand_landmarker.task is missing")

    app = FingerCounterApp(
        root,
        camera_factory=lambda: camera,
        detector_factory=fail_to_create_detector,
        build_ui=False,
    )

    assert camera.open_calls == 0
    app.start_camera()
    _wait_for_worker(app)

    assert "hand_landmarker.task" in app.status_text
    assert camera.released.is_set()
    app.on_close()


def test_camera_read_failure_is_reported_and_detector_is_closed():
    root = FakeRoot()
    camera = FakeCamera()
    detector = FakeDetector()
    app = FingerCounterApp(
        root,
        camera_factory=lambda: camera,
        detector_factory=lambda: detector,
        build_ui=False,
    )

    app.start_camera()
    _wait_for_worker(app)

    assert "lire une image" in app.status_text
    assert camera.released.is_set()
    assert detector.closed.is_set()
    app.on_close()


def test_start_game_creates_challenge_and_camera_worker():
    app = FingerCounterApp(FakeRoot(), build_ui=False)

    snapshot = app.start_game()

    assert snapshot.status == GameStatus.IN_PROGRESS
    assert app.game_status_text == "IN_PROGRESS"
    assert app.game_snapshot is not None
    assert app._worker is not None
    app.on_close()


def test_reset_game_clears_score_and_status():
    app = FingerCounterApp(FakeRoot(), build_ui=False)
    app.start_game()
    app._game_engine.update(3, hand_count=1, elapsed_seconds=1.2)

    snapshot = app.reset_game()

    assert snapshot.status == GameStatus.INACTIVE
    assert snapshot.score == 0
    assert snapshot.successful_attempts == 0
    assert app._worker is not None
    app.on_close()


def test_stop_camera_does_not_reset_game():
    app = FingerCounterApp(FakeRoot(), build_ui=False)
    app.start_game()
    before = app.game_snapshot

    app.stop_camera()

    assert app.game_snapshot.status == before.status
    assert app.game_snapshot.target == before.target
    app.on_close()


def test_game_difficulty_change_updates_snapshot():
    app = FingerCounterApp(FakeRoot(), build_ui=False)

    snapshot = app.set_game_difficulty("expert")

    assert snapshot.status == GameStatus.INACTIVE
    assert app.game_snapshot.deadline_remaining == 10.0
    app.on_close()


def test_app_exposes_game_snapshot_renderer():
    app = FingerCounterApp(FakeRoot(), build_ui=False)

    assert callable(app._render_game_snapshot)
    app.on_close()


def test_failed_game_camera_start_resets_challenge():
    root = FakeRoot()
    camera = FakeCamera(opens=False)
    app = FingerCounterApp(
        root,
        camera_factory=lambda: camera,
        detector_factory=FakeDetector,
        build_ui=False,
    )

    app.start_game()
    _wait_for_worker(app)

    assert app.game_snapshot.status == GameStatus.INACTIVE
    assert camera.released.is_set()
    app.on_close()


def test_close_while_camera_read_is_blocked_releases_camera():
    root = FakeRoot()
    camera = BlockingFakeCamera()
    detector = FakeDetector()
    app = FingerCounterApp(
        root,
        camera_factory=lambda: camera,
        detector_factory=lambda: detector,
        build_ui=False,
    )

    app.start_camera()
    assert camera.read_started.wait(timeout=2.0)
    app.on_close()

    assert camera.released.is_set()


def test_game_renderer_displays_expert_deadline():
    app = FingerCounterApp(FakeRoot(), build_ui=False)
    app._ui_enabled = True
    fake_label = type(
        "FakeLabel",
        (),
        {"configure": lambda self, **kwargs: setattr(self, "kwargs", kwargs)},
    )
    app._game_target_label = fake_label()
    app._game_detected_label = fake_label()
    app._game_score_label = fake_label()
    app._game_feedback_label = fake_label()
    app._game_deadline_label = fake_label()
    app._game_progress = type(
        "FakeProgress",
        (),
        {"set": lambda self, value: setattr(self, "value", value)},
    )()
    snapshot = GameSnapshot(
        target=4,
        detected_count=2,
        score=0,
        successful_attempts=0,
        attempt_count=0,
        status=GameStatus.IN_PROGRESS,
        stable_ratio=0.5,
        deadline_remaining=6.3,
    )

    app._render_game_snapshot(snapshot)

    assert "6.3" in app._game_deadline_label.kwargs["text"]
