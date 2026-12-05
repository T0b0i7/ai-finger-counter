# Ces tests vérifient que la caméra peut s'ouvrir, lire une image et se fermer.
from unittest.mock import Mock, patch

import cv2

from src.camera import Camera


def test_camera_reads_frame_and_releases_on_context_exit():
    frame = object()
    capture = Mock()
    capture.isOpened.return_value = True
    capture.read.return_value = (True, frame)

    with patch("src.camera.cv2.VideoCapture", return_value=capture):
        with Camera(device_index=0) as camera:
            success, result = camera.read()

    assert success is True
    assert result is frame
    capture.release.assert_called_once()


def test_camera_open_failure_returns_no_frame():
    capture = Mock()
    capture.isOpened.return_value = False

    with patch("src.camera.cv2.VideoCapture", return_value=capture):
        camera = Camera(device_index=0)
        assert camera.open() is False
        assert camera.read() == (False, None)

    capture.release.assert_called_once()


def test_camera_uses_directshow_on_windows():
    capture = Mock()
    capture.isOpened.return_value = True

    with patch("sys.platform", "win32"), patch(
        "src.camera.cv2.VideoCapture",
        return_value=capture,
    ) as video_capture:
        camera = Camera(device_index=0)

        assert camera.open() is True

    video_capture.assert_called_once_with(0, cv2.CAP_DSHOW)
    camera.release()


def test_camera_uses_default_backend_outside_windows():
    capture = Mock()
    capture.isOpened.return_value = True

    with patch("sys.platform", "linux"), patch(
        "src.camera.cv2.VideoCapture",
        return_value=capture,
    ) as video_capture:
        camera = Camera(device_index=0)

        assert camera.open() is True

    video_capture.assert_called_once_with(0)
    camera.release()


def test_camera_read_failure_returns_no_frame():
    capture = Mock()
    capture.isOpened.return_value = True
    capture.read.return_value = (False, None)

    with patch("src.camera.cv2.VideoCapture", return_value=capture):
        camera = Camera(device_index=0)
        assert camera.open() is True
        assert camera.read() == (False, None)
        camera.release()

    capture.release.assert_called_once()
