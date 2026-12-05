# Ces tests vérifient la conversion des images et la lecture du modèle MediaPipe.
from pathlib import Path
from types import SimpleNamespace

import cv2
import mediapipe as mp
import numpy as np
import pytest
from mediapipe.tasks.python import vision

from src import hand_detector
from src.hand_detector import HandDetector


class FakeLandmarker:
    def __init__(self, result):
        self.result = result
        self.image = None
        self.timestamp_ms = None
        self.close_calls = 0

    def detect_for_video(self, image, timestamp_ms):
        self.image = image
        self.timestamp_ms = timestamp_ms
        return self.result

    def close(self):
        self.close_calls += 1


def _landmarks(offset=0.0):
    return [
        SimpleNamespace(x=offset + index / 100, y=index / 200, z=-index / 300)
        for index in range(21)
    ]


def _category(name, score):
    return SimpleNamespace(category_name=name, score=score)


def test_model_path_resolves_from_source_module():
    module_file = Path(hand_detector.__file__)
    expected = module_file.resolve().parents[1] / "models" / "hand_landmarker.task"

    assert hand_detector._resolve_model_path(module_file) == expected


def test_model_path_resolves_from_frozen_one_folder_layout(tmp_path):
    module_file = tmp_path / "_internal" / "src" / "hand_detector.py"
    expected = tmp_path / "_internal" / "models" / "hand_landmarker.task"

    assert hand_detector._resolve_model_path(module_file) == expected


def _install_fake_landmarker(monkeypatch, tmp_path: Path, result):
    model_path = tmp_path / "hand_landmarker.task"
    model_path.write_bytes(b"test model")
    task = FakeLandmarker(result)
    captured_options = []

    def create_from_options(options):
        captured_options.append(options)
        return task

    monkeypatch.setattr(vision.HandLandmarker, "create_from_options", create_from_options)
    detector = HandDetector(model_path=model_path)
    return detector, task, captured_options


def test_missing_model_file_has_actionable_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="hand_landmarker.task"):
        HandDetector(model_path=tmp_path / "missing.task")


def test_detect_converts_two_hands_and_preserves_rgb_image(monkeypatch, tmp_path):
    result = SimpleNamespace(
        hand_landmarks=[_landmarks(), _landmarks(0.1)],
        handedness=[[_category("Left", 0.91)], [_category("Right", 0.87)]],
    )
    detector, task, options = _install_fake_landmarker(monkeypatch, tmp_path, result)
    frame_bgr = np.zeros((3, 4, 3), dtype=np.uint8)
    frame_bgr[:, :, 0] = 255

    observations = detector.detect(frame_bgr, timestamp_ms=123)

    assert len(observations) == 2
    assert len(observations[0].landmarks) == len(observations[1].landmarks) == 21
    assert observations[0].landmarks[4].x == pytest.approx(0.04)
    assert observations[1].landmarks[4].x == pytest.approx(0.14)
    assert (observations[0].handedness, observations[0].confidence) == ("left", 0.91)
    assert (observations[1].handedness, observations[1].confidence) == ("right", 0.87)
    assert observations[0].image_size == (4, 3)
    assert task.timestamp_ms == 123
    assert np.array_equal(task.image.numpy_view(), cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
    assert options[0].num_hands == 2
    assert options[0].running_mode == vision.RunningMode.VIDEO
    detector.close()
    assert task.close_calls == 1


def test_empty_result_and_missing_handedness_are_safe(monkeypatch, tmp_path):
    result = SimpleNamespace(hand_landmarks=[_landmarks()], handedness=[])
    detector, _, _ = _install_fake_landmarker(monkeypatch, tmp_path, result)

    observations = detector.detect(np.zeros((2, 2, 3), dtype=np.uint8), timestamp_ms=1)

    assert len(observations) == 1
    assert observations[0].handedness is None
    assert observations[0].confidence is None
    detector.close()

    empty_detector, _, _ = _install_fake_landmarker(
        monkeypatch, tmp_path, SimpleNamespace(hand_landmarks=[], handedness=[])
    )
    assert empty_detector.detect(np.zeros((2, 2, 3), dtype=np.uint8), timestamp_ms=1) == []
    empty_detector.close()


def test_invalid_landmark_count_is_rejected(monkeypatch, tmp_path):
    result = SimpleNamespace(hand_landmarks=[_landmarks()[:-1]], handedness=[])
    detector, _, _ = _install_fake_landmarker(monkeypatch, tmp_path, result)

    with pytest.raises(ValueError, match="21"):
        detector.detect(np.zeros((2, 2, 3), dtype=np.uint8), timestamp_ms=1)

    detector.close()


def test_video_timestamps_must_increase(monkeypatch, tmp_path):
    result = SimpleNamespace(hand_landmarks=[], handedness=[])
    detector, _, _ = _install_fake_landmarker(monkeypatch, tmp_path, result)
    frame = np.zeros((2, 2, 3), dtype=np.uint8)

    detector.detect(frame, timestamp_ms=10)
    with pytest.raises(ValueError, match="strictly increasing"):
        detector.detect(frame, timestamp_ms=10)

    detector.close()
