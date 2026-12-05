# Ces tests vérifient les totaux, le vote majoritaire et le suivi des mains.
import pytest

from src.finger_counter import FingerStates
from src.hand_detector import HandObservation, Landmark
from src.gesture_analyzer import GestureAnalyzer


IMAGE_SIZE = (640, 480)


def _states(*raised):
    return FingerStates(
        thumb="thumb" in raised,
        index="index" in raised,
        middle="middle" in raised,
        ring="ring" in raised,
        pinky="pinky" in raised,
    )


def _observation(marker, handedness):
    landmarks = [Landmark(float(marker), 0.5, 0.0)]
    landmarks.extend(Landmark(0.5, 0.5, 0.0) for _ in range(20))
    return HandObservation(tuple(landmarks), handedness, 0.9, IMAGE_SIZE)


def _install_classifier(monkeypatch, patterns):
    monkeypatch.setattr(
        "src.gesture_analyzer.classify_fingers",
        lambda landmarks, handedness, image_size: patterns[landmarks[0].x],
    )


def test_no_hands_and_single_hand_results(monkeypatch):
    patterns = {1.0: _states("index", "pinky")}
    _install_classifier(monkeypatch, patterns)
    analyzer = GestureAnalyzer()

    empty = analyzer.update([], now=0.0)
    single = analyzer.update([_observation(1, "left")], now=0.1)

    assert (empty.hands, empty.hand_count, empty.total_fingers) == ((), 0, 0)
    assert (single.hand_count, single.total_fingers) == (1, 2)
    assert single.hands[0].handedness == "left"
    assert single.hands[0].fingers.raised_names == ("Index", "Auriculaire")


def test_two_hands_aggregate_individual_counts(monkeypatch):
    patterns = {
        1.0: _states("index", "pinky"),
        2.0: _states("thumb", "middle", "ring"),
    }
    _install_classifier(monkeypatch, patterns)

    result = GestureAnalyzer().update(
        [_observation(1, "left"), _observation(2, "right")], now=1.0
    )

    assert result.hand_count == 2
    assert [hand.fingers.count for hand in result.hands] == [2, 3]
    assert result.total_fingers == 5


def test_five_sample_majority_and_latest_value_breaks_ties(monkeypatch):
    patterns = {
        1.0: _states("index"),
        2.0: _states(),
    }
    _install_classifier(monkeypatch, patterns)
    analyzer = GestureAnalyzer()

    states = [1, 2, 1, 2, 1]
    results = [
        analyzer.update([_observation(marker, "right")], now=index * 0.1)
        for index, marker in enumerate(states)
    ]

    assert results[3].hands[0].fingers.index is False
    assert results[4].hands[0].fingers.index is True
    assert len(analyzer._tracks["right"].history) == 5


def test_brief_dropout_reports_no_hand_but_preserves_bounded_history(monkeypatch):
    patterns = {1.0: _states("index"), 2.0: _states()}
    _install_classifier(monkeypatch, patterns)
    analyzer = GestureAnalyzer()

    for index in range(3):
        analyzer.update([_observation(1, "left")], now=index * 0.1)
    missing = analyzer.update([], now=0.3)
    returned = analyzer.update([_observation(2, "left")], now=0.4)

    assert (missing.hand_count, missing.total_fingers) == (0, 0)
    assert returned.hands[0].fingers.index is True
    assert len(analyzer._tracks["left"].history) <= 5


def test_persistent_dropout_expires_track(monkeypatch):
    patterns = {1.0: _states("index"), 2.0: _states()}
    _install_classifier(monkeypatch, patterns)
    analyzer = GestureAnalyzer()

    for index in range(3):
        analyzer.update([_observation(1, "right")], now=index * 0.1)
    analyzer.update([], now=0.8)
    returned = analyzer.update([_observation(2, "right")], now=0.9)

    assert returned.hands[0].fingers.index is False
    assert len(analyzer._tracks["right"].history) == 1


def test_unknown_handedness_is_not_temporally_merged(monkeypatch):
    patterns = {1.0: _states("index"), 2.0: _states()}
    _install_classifier(monkeypatch, patterns)
    analyzer = GestureAnalyzer()

    analyzer.update([_observation(1, None)], now=0.0)
    analyzer.update([_observation(1, None)], now=0.1)
    current = analyzer.update([_observation(2, None)], now=0.2)

    assert current.hands[0].handedness is None
    assert current.hands[0].fingers.index is False
    assert analyzer._tracks == {}


def test_duplicate_handedness_is_not_assigned_to_stale_track(monkeypatch):
    patterns = {1.0: _states("index"), 2.0: _states()}
    _install_classifier(monkeypatch, patterns)
    analyzer = GestureAnalyzer()

    for index in range(3):
        analyzer.update([_observation(1, "left")], now=index * 0.1)
    duplicated = analyzer.update(
        [_observation(2, "left"), _observation(2, "left")], now=0.4
    )
    returned = analyzer.update([_observation(2, "left")], now=0.5)

    assert [hand.fingers.index for hand in duplicated.hands] == [False, False]
    assert returned.hands[0].fingers.index is False
