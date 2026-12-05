# Ces tests vérifient les calculs géométriques pour chaque doigt.
import math

import pytest

from src.hand_detector import Landmark
from src.finger_counter import classify_fingers


IMAGE_SIZE = (640, 480)
FINGER_LANDMARKS = {
    "index": (5, 6, 7, 8),
    "middle": (9, 10, 11, 12),
    "ring": (13, 14, 15, 16),
    "pinky": (17, 18, 19, 20),
}
FINGER_LABELS = {
    "thumb": "Pouce",
    "index": "Index",
    "middle": "Majeur",
    "ring": "Annulaire",
    "pinky": "Auriculaire",
}


def _make_hand(raised):
    points = [Landmark(0.5, 0.5, 0.0) for _ in range(21)]
    points[0] = Landmark(0.5, 0.8, 0.0)
    points[1] = Landmark(0.42, 0.62, 0.0)
    points[2] = Landmark(0.39, 0.60, 0.0)

    if "thumb" in raised:
        points[3] = Landmark(0.35, 0.58, 0.0)
        points[4] = Landmark(0.31, 0.56, 0.0)
    else:
        points[3] = Landmark(0.42, 0.61, 0.0)
        points[4] = Landmark(0.46, 0.63, 0.0)

    mcp_positions = {
        "index": (0.42, 0.55),
        "middle": (0.48, 0.53),
        "ring": (0.54, 0.55),
        "pinky": (0.60, 0.57),
    }
    for finger, indexes in FINGER_LANDMARKS.items():
        mcp_index, pip_index, dip_index, tip_index = indexes
        x, y = mcp_positions[finger]
        points[mcp_index] = Landmark(x, y, 0.0)
        if finger in raised:
            points[pip_index] = Landmark(x, y - 0.10, 0.0)
            points[dip_index] = Landmark(x, y - 0.20, 0.0)
            points[tip_index] = Landmark(x, y - 0.30, 0.0)
        else:
            points[pip_index] = Landmark(x, y + 0.08, 0.0)
            points[dip_index] = Landmark(x, y + 0.04, 0.0)
            points[tip_index] = Landmark(x, y - 0.01, 0.0)

    return points


def _rotate_in_image(points, degrees):
    width, height = IMAGE_SIZE
    radians = math.radians(degrees)
    cosine, sine = math.cos(radians), math.sin(radians)
    rotated = []
    for point in points:
        pixel_x, pixel_y = point.x * width, point.y * height
        dx, dy = pixel_x - width / 2, pixel_y - height / 2
        x = width / 2 + dx * cosine - dy * sine
        y = height / 2 + dx * sine + dy * cosine
        rotated.append(Landmark(x / width, y / height, point.z))
    return rotated


@pytest.mark.parametrize("handedness", ["left", "right"])
def test_closed_fist_has_zero_raised_fingers(handedness):
    result = classify_fingers(_make_hand(set()), handedness, IMAGE_SIZE)

    assert result.count == 0
    assert result.raised_names == ()


@pytest.mark.parametrize("handedness", ["left", "right"])
@pytest.mark.parametrize("finger", ["thumb", "index", "middle", "ring", "pinky"])
def test_each_finger_is_classified_independently(handedness, finger):
    result = classify_fingers(_make_hand({finger}), handedness, IMAGE_SIZE)

    assert result.count == 1
    assert result.raised_names == (FINGER_LABELS[finger],)


@pytest.mark.parametrize("handedness", ["left", "right"])
@pytest.mark.parametrize(
    ("raised", "expected_names"),
    [
        ({"index", "pinky"}, ("Index", "Auriculaire")),
        ({"thumb", "middle", "pinky"}, ("Pouce", "Majeur", "Auriculaire")),
        ({"index", "middle", "ring", "pinky"}, ("Index", "Majeur", "Annulaire", "Auriculaire")),
        (
            {"thumb", "index", "middle", "ring", "pinky"},
            ("Pouce", "Index", "Majeur", "Annulaire", "Auriculaire"),
        ),
    ],
)
def test_combinations_count_each_raised_finger_once(handedness, raised, expected_names):
    result = classify_fingers(_make_hand(raised), handedness, IMAGE_SIZE)

    assert result.count == len(expected_names)
    assert result.raised_names == expected_names


def test_palm_orientation_does_not_depend_on_vertical_screen_axis():
    points = _rotate_in_image(_make_hand({"index", "pinky"}), 43)

    result = classify_fingers(points, "right", IMAGE_SIZE)

    assert result.raised_names == ("Index", "Auriculaire")


def test_incomplete_landmarks_are_rejected():
    with pytest.raises(ValueError, match="21"):
        classify_fingers(_make_hand({"index"})[:-1], "left", IMAGE_SIZE)


def test_degenerate_joint_vectors_do_not_raise_fingers():
    points = _make_hand({"index"})
    points[5] = points[6] = points[7] = points[8]

    result = classify_fingers(points, "left", IMAGE_SIZE)

    assert result.count == 0
    assert result.raised_names == ()
