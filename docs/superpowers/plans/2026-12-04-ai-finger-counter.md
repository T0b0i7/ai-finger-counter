# AI Finger Counter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local, real-time desktop app that detects up to two hands, counts each raised finger, and explains its operation pedagogically.

**Architecture:** OpenCV captures frames, MediaPipe Tasks returns hand landmarks, a pure NumPy geometry module classifies fingers, and a bounded analyzer stabilizes per-hand results. A worker performs vision processing while CustomTkinter displays only the latest annotated frame and result on the UI thread.

**Tech Stack:** Python 3.11 baseline, OpenCV, MediaPipe Tasks, NumPy, CustomTkinter, Pillow, pytest.

**Spec:** `docs/superpowers/specs/2026-12-04-ai-finger-counter-design.md`

## Global Constraints

- Python 3 (Python 3.11 is the initial baseline), OpenCV, MediaPipe, NumPy, and CustomTkinter; Pillow supports Tk image display and pytest supports tests.
- Windows is the initial validation platform; portability to other desktop platforms is desirable but not the initial validation target.
- Aim for approximately 20 FPS at 640x480 on a modest desktop. This is a target to measure, not a guarantee.
- The pretrained MediaPipe task model is acquired once and read from a local `models/` path; no network access is needed during app use.
- Camera access begins only after the user activates it. Frames are processed locally and are neither saved nor transmitted.
- Keep temporal history bounded to five observations and do not queue unbounded frames.

## Review Focus

- Camera open/read failure: show an explicit error and keep the interface usable; test the camera return status with fakes (Task 1) and the visible error/status with a failing fake camera (Task 6).
- Invalid or missing model file: surface a clear actionable error and release resources; test detector construction failure (Task 2).
- Missing/unknown handedness or a briefly lost hand: avoid mixing tracks and clear stale counts; test unknown labels and timeout (Task 4).
- Shutdown while capture is active: stop the worker and release camera/model without a Tk update after destruction; test lifecycle with fakes (Task 6).
- Degenerate or incomplete landmarks: avoid division by zero and invalid finger results; test zero-length vectors and malformed landmark count (Task 3).

---

### Task 1: Project setup and webcam verification

**Files:**
- Create: `requirements.txt`
- Create: `.gitignore`
- Create: `main.py`
- Create: `src/__init__.py`
- Create: `src/camera.py`
- Create: `tests/test_camera.py`
- Create: `tests/__init__.py`

**Interfaces:**
- Produces: `Camera.open() -> bool`, `Camera.read() -> tuple[bool, numpy.ndarray | None]`, `Camera.release() -> None`, and context-manager cleanup.
- `main.py` provides a short OpenCV-only webcam preview for validating the camera before MediaPipe/UI integration; `q` exits and camera resources are always released.

- [ ] **Step 1: Add focused camera lifecycle tests**: fake `cv2.VideoCapture` and assert successful open/read returns the frame, failed open/read returns a false status without a frame, and `release()` is called exactly once after context exit.
- [ ] **Step 2: Run `pytest tests/test_camera.py -q`**; expected initial failure because `src.camera` does not exist.
- [ ] **Step 3: Implement the camera wrapper** with configurable device index defaulting to `0`; do not open the camera at import time.
- [ ] **Step 4: Add the preview entry point** with guaranteed cleanup in `finally`; keep the preview temporary/simple until the GUI task replaces its role.
- [ ] **Step 5: Add dependency declarations** for runtime libraries and a separate test extra/comment for pytest; ignore Python caches, virtual environments, and local model file.
- [ ] **Step 6: Run `pytest tests/test_camera.py -q`**, then run `python main.py` with a connected camera; verify live preview, `q` exits, and camera indicator light turns off.

### Task 2: MediaPipe hand detection and landmarks

**Files:**
- Create: `src/hand_detector.py`
- Create: `tests/test_hand_detector.py`

**Interfaces:**
- Consumes: `Camera.read()` frames from Task 1.
- Produces: `HandObservation(landmarks: tuple[Landmark, ...], handedness: str | None, confidence: float | None, image_size: tuple[int, int])`, where image size is `(width, height)`; `Landmark(x: float, y: float, z: float)`; and `HandDetector.detect(frame_bgr: numpy.ndarray, timestamp_ms: int) -> list[HandObservation]`; `HandDetector.close() -> None`.
- Model path defaults to `models/hand_landmarker.task`; allow injection of path/options for tests.

- [ ] **Step 1: Test model-path validation and conversion of mocked MediaPipe results** into two observations of exactly 21 landmarks, preserving normalized x/y/z and handedness; test empty result and malformed/absent handedness.
- [ ] **Step 2: Run `pytest tests/test_hand_detector.py -q`**; expected failure before implementation.
- [ ] **Step 3: Implement Tasks API setup** in VIDEO mode with maximum two hands, named confidence thresholds, RGB conversion from OpenCV BGR, and monotonically supplied timestamps.
- [ ] **Step 4: Make invalid model path or MediaPipe setup failure raise a clear exception** with model installation guidance; ensure `close()` closes the MediaPipe task and is safe when setup failed.
- [ ] **Step 5: Run detector tests** and a manual live-camera check drawing all 21 landmarks and the handedness label for both hands.

### Task 3: Finger geometry and classification

**Files:**
- Create: `src/finger_counter.py`
- Create: `tests/test_finger_counter.py`

**Interfaces:**
- Consumes: `HandObservation` from `src.hand_detector`.
- Produces: `FingerStates(thumb: bool, index: bool, middle: bool, ring: bool, pinky: bool)` with `count: int` and ordered `raised_names: tuple[str, ...]`; `classify_fingers(landmarks: Sequence[Landmark], handedness: str | None, image_size: tuple[int, int]) -> FingerStates`.

- [ ] **Step 1: Add synthetic 21-landmark fixtures and tests** asserting exact states/count for closed fist (0), each isolated finger (1), selected pairs/triples including index+pinky, four fingers without thumb, and open palm (5), for both handedness labels.
- [ ] **Step 2: Add edge-case tests** for too few landmarks and zero-length joint vectors; assert malformed input raises `ValueError` and degenerate geometry does not crash or produce NaN-driven arbitrary counts.
- [ ] **Step 3: Run `pytest tests/test_finger_counter.py -q`**; expected failures before implementation.
- [ ] **Step 4: Implement aspect-corrected 3D vector/angle helpers** using `(x * width / height, y, z * width / height)` and a palm-relative basis from wrist and index/little-finger MCP landmarks; classify the four fingers using joint-angle evidence plus tip-vs-PIP projection along each finger's axis.
- [ ] **Step 5: Implement thumb classification separately** using thumb joint angle and lateral tip separation from its palm-side axis; use handedness only to resolve a degenerate thumb-side vector. Keep thresholds named module constants.
- [ ] **Step 6: Run the focused tests**; verify exactly five ordered booleans and no double-counting per hand.

### Task 4: Per-hand aggregation and temporal stabilization

**Files:**
- Create: `src/gesture_analyzer.py`
- Create: `tests/test_gesture_analyzer.py`

**Interfaces:**
- Consumes: `list[HandObservation]` and `classify_fingers`.
- Produces: `HandResult(handedness: str | None, fingers: FingerStates)` and `FrameResult(hands: tuple[HandResult, ...], total_fingers: int, hand_count: int)`; `GestureAnalyzer.update(observations: Sequence[HandObservation], now: float) -> FrameResult`, `reset() -> None`.

- [ ] **Step 1: Test no hands, one hand, two hands with counts 2+3=5, and five-sample majority behavior**; assert outputs are per-hand and total is the sum of stabilized hand counts.
- [ ] **Step 2: Test brief dropout retains only bounded history, persistent dropout removes stale hands, and unknown-handedness observations are shown unsmoothed rather than merged into a potentially incorrect track.**
- [ ] **Step 3: Run `pytest tests/test_gesture_analyzer.py -q`**; expected failures before implementation.
- [ ] **Step 4: Implement at most five observations of history per known-handedness track**, majority vote per finger, deterministic tie handling favoring latest observation, and expiration after 0.5 seconds without a matching observation. Unknown-handedness observations are returned without temporal filtering to prevent cross-hand mixing.
- [ ] **Step 5: Run analyzer and finger-counter tests together**; verify a frame with no observations immediately reports zero detected hands while retaining only bounded internal history for a returning known hand.

### Task 5: Annotated video rendering

**Files:**
- Create: `src/visualizer.py`
- Create: `tests/test_visualizer.py`

**Interfaces:**
- Consumes: BGR frame, list of `HandObservation`, and corresponding `FrameResult`.
- Produces: `draw_results(frame_bgr: numpy.ndarray, observations: Sequence[HandObservation], result: FrameResult, fps: float) -> numpy.ndarray`; does not mutate the input frame.

- [ ] **Step 1: Test output shape/type, input remains unchanged, and no-hand overlay can be rendered** without opening a GUI.
- [ ] **Step 2: Run `pytest tests/test_visualizer.py -q`**; expected failures before implementation.
- [ ] **Step 3: Draw MediaPipe hand connections/landmarks plus per-hand label/count, total count, and FPS** using OpenCV primitives and a consistent set of colors.
- [ ] **Step 4: Run visualizer tests** and manually inspect a still/synthetic frame for readable labels and correct coordinate scaling.

### Task 6: CustomTkinter UI and worker lifecycle

**Files:**
- Modify: `main.py`
- Create: `src/app.py`
- Create: `tests/test_app_lifecycle.py`

**Interfaces:**
- Consumes: `Camera`, `HandDetector`, `GestureAnalyzer`, and `draw_results`.
- Produces: `FingerCounterApp(root: customtkinter.CTk)`, `start_camera()`, `stop_camera()`, and `on_close()`.
- Worker publishes only the latest frame/result snapshot; Tk widgets are updated only by `root.after` on the main thread.

- [ ] **Step 1: Test start/stop/close using fake camera, detector, and scheduler**; assert stop releases camera, close closes detector, duplicate stop is safe, and no UI callback is scheduled after close.
- [ ] **Step 2: Run `pytest tests/test_app_lifecycle.py -q`**; expected failures before implementation.
- [ ] **Step 3: Implement a worker thread** that captures, detects, classifies, stabilizes, annotates and replaces the latest snapshot; avoid an unbounded queue and propagate worker failures to a visible status.
- [ ] **Step 4: Build the dark responsive layout** with title, video view, prominent total, five finger indicators, per-hand/hand-count details, FPS, camera status, and start/stop controls.
- [ ] **Step 5: Use `root.after` to display the newest snapshot**; convert BGR to RGB and use Pillow for Tk-compatible image data while retaining an image reference.
- [ ] **Step 6: Implement orderly stop/close** so capture is stopped, worker joined with a bounded wait, camera and MediaPipe resources released, and widgets are not called after destruction.
- [ ] **Step 7: Run all unit tests and manually verify UI at 640x480**; confirm camera starts only on click, stop turns it off, errors appear in UI, and measure FPS against the approximately 20 FPS target.

### Task 7: User documentation and installation

**Files:**
- Create: `README.md`
- Modify: `requirements.txt`
- Create: `models/.gitkeep`

- [ ] **Step 1: Document each source/test file, public function, main variable, dependency, landmark numbering, the vector/angle and palm-basis math, MediaPipe's pretrained inference role, algorithm limits, and privacy guarantees.**
- [ ] **Step 2: Document Windows setup** with Python 3.11 virtual environment, dependency installation, one-time local `.task` model acquisition, webcam preview, app launch, pytest command, and troubleshooting for missing camera/model, permissions, lighting, and slow performance.
- [ ] **Step 3: Verify every documented command and model path against the implemented files**; do not claim offline first-time installation if dependencies/model have not already been obtained.

### Task 8: Final verification and project handoff

**Files:**
- Verify: all files above.

- [ ] **Step 1: Run `pytest -q`** and confirm all deterministic tests pass without camera/model requirements.
- [ ] **Step 2: Run `python -m compileall src main.py`** and confirm there are no syntax errors.
- [ ] **Step 3: Run manual acceptance checks** for 0–5 fingers, a nonconsecutive combination, left/right hand, two hands, no hand, temporary loss, camera error, and clean close; record any platform-dependent limitations in the README.
- [ ] **Step 4: Inspect the final file list and ensure no captured frames, user images, credentials, or unintended generated binaries are present.**
