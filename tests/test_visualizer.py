# Ces tests vérifient que le squelette et les textes sont dessinés sur une copie.
import numpy as np
import pytest

from src.finger_counter import FingerStates
from src.gesture_analyzer import FrameResult, HandResult
from src.hand_detector import HandObservation, Landmark
from src.visualizer import draw_results


def _result(fingers, handedness="left"):
    hand = HandResult(handedness, fingers)
    return FrameResult((hand,), fingers.count, 1)


def test_draw_results_returns_bgr_image_without_mutating_input():
    frame = np.zeros((64, 80, 3), dtype=np.uint8)
    original = frame.copy()
    result = FrameResult((), 0, 0)

    output = draw_results(frame, [], result, fps=24.5)

    assert output.shape == frame.shape
    assert output.dtype == frame.dtype
    assert np.array_equal(frame, original)
    assert np.any(output != frame)


def test_draw_results_renders_landmarks_and_per_hand_label():
    frame = np.zeros((64, 80, 3), dtype=np.uint8)
    points = tuple(
        Landmark(0.1 + (index % 5) * 0.1, 0.1 + (index // 5) * 0.1, 0.0)
        for index in range(21)
    )
    observation = HandObservation(points, "left", 0.9, (80, 64))

    output = draw_results(frame, [observation], _result(FingerStates(False, True, True, False, False)), 30.0)

    assert np.any(output != frame)


def test_observation_and_result_count_must_match():
    with pytest.raises(ValueError, match="match"):
        draw_results(
            np.zeros((64, 80, 3), dtype=np.uint8),
            [],
            _result(FingerStates(False, False, False, False, False)),
            0.0,
        )


def test_unknown_hand_label_and_out_of_frame_coordinates_are_safe():
    frame = np.zeros((16, 16, 3), dtype=np.uint8)
    points = tuple(Landmark(2.0, -1.0, 0.0) for _ in range(21))
    observation = HandObservation(points, None, None, (16, 16))
    hand = HandResult(None, FingerStates(False, False, False, False, False))

    output = draw_results(frame, [observation], FrameResult((hand,), 0, 1), 0.0)

    assert output.shape == frame.shape
    assert np.any(output != frame)
