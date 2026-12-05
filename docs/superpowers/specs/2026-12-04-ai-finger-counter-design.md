# AI Finger Counter — Design

## Intent

Build a pedagogical desktop application that counts raised fingers in a live
webcam feed. It is intended for a Master 1 software engineering student to
understand hand landmarks and geometric gesture estimation. Images remain
local; the app does not upload, record, or save user images.

## Goals

- Detect one or two hands and expose the 21 landmarks and handedness for each.
- Classify the five fingers independently, show per-hand and combined counts,
  active finger names, camera state, and FPS.
- Keep the UI responsive and release the camera on stop, errors, and close.
- Stabilize transient predictions while clearing stale hand results after loss.
- Include focused tests, installation and run instructions, technical explanations,
  limitations, and troubleshooting.

## Non-goals

- Training a model, cloud services, image/video recording, accounts, databases,
  personal data collection, or gesture recognition beyond finger states.
- A packaged installer or a guarantee of correct classification under occlusion,
  extreme poses, poor lighting, or insufficient image resolution.

## Constraints

- Python 3 (Python 3.11 is the initial baseline), OpenCV, MediaPipe, NumPy, and
  CustomTkinter; Pillow supports Tk image display and pytest supports tests.
- Windows is the initial validation platform; portability to other desktop
  platforms is desirable but not the initial validation target.
- Aim for approximately 20 FPS at 640x480 on a modest desktop. This is a target
  to measure, not a guarantee.
- The pretrained MediaPipe task model is acquired once and read from a local
  `models/` path; no network access is needed during app use.
- Camera access begins only after the user activates it. Frames are processed
  locally and are neither saved nor transmitted.

## Approaches

1. **MediaPipe Hand Landmarker Tasks + geometric classification (selected).**
   Reuse the pretrained model's 21 landmarks and handedness; use joint angles
   and a palm-relative coordinate frame to classify fingers, with a separate
   thumb rule. This is interpretable, testable without training data, and fits
   the required offline desktop workflow.
2. **Train a project-specific hand/gesture network.** Rejected because it
   requires a dataset, training infrastructure, and additional runtime/model
   complexity without being necessary for the specified five-finger task.
3. **Classify fingers only by vertical image-coordinate comparisons.** Rejected
   because tilted hands and camera orientation make image-up an unreliable
   proxy for finger extension.

For the UI, CustomTkinter was selected over standard Tkinter: it reduces manual
work for the requested dark appearance at the cost of one additional dependency.

## Architecture

- `main.py`: application entry point.
- `src/camera.py`: OpenCV camera open/read/release lifecycle.
- `src/hand_detector.py`: MediaPipe model setup, image conversion, landmarks,
  handedness, and detector cleanup.
- `src/finger_counter.py`: pure geometric per-finger classification and count.
- `src/gesture_analyzer.py`: per-hand aggregation, totals, and bounded temporal
  stabilization.
- `src/visualizer.py`: draw landmarks, connections, labels, and result overlays.
- `src/app.py`: CustomTkinter controls, display, worker coordination, and shutdown.
- `tests/`: deterministic tests for finger geometry, temporal behavior, and
  detector result conversion without a physical camera.
- `models/hand_landmarker.task`: locally stored pretrained model.

## Processing and math

OpenCV captures BGR frames. The detector converts them to RGB and passes them
to MediaPipe Hand Landmarker in video mode, using monotonically increasing
timestamps. MediaPipe returns up to 21 normalized landmark positions per hand,
plus handedness and the input frame dimensions. The landmarks describe the wrist
and four joints/tips for each finger; their image-relative coordinates encode
position, while `z` provides relative depth rather than calibrated physical
distance. The frame dimensions let geometry compensate for the different
normalization scales of x and y in non-square images.

The finger classifier uses aspect-corrected 3D vectors between landmarks and
joint angles to estimate whether each finger is extended. A local palm basis
and per-finger projection reduce dependence on the hand's screen orientation.
The thumb is evaluated separately, using its joint geometry and lateral
separation relative to the palm; handedness supplies the fallback direction
when the thumb-side vector is degenerate. Named thresholds make assumptions
visible and testable.

The analyzer combines five boolean finger states per hand and across hands.
A short five-observation majority window reduces flicker; a missing hand does
not retain a stale count indefinitely. Processing happens on a worker thread;
the UI thread polls only the latest available frame/result so latency cannot
grow in an unbounded queue.

## UI

The dark window presents an annotated camera preview, a prominent total from
0–10, per-hand counts and raised finger names, five visual finger indicators,
hand count, camera status, and FPS. Start and stop controls make camera use
explicit. The main thread alone updates Tk widgets; camera and model processing
run in the worker.

## Validation and documentation

Unit tests cover 0–5 raised fingers, nonconsecutive fingers, left/right hands,
two-hand totals, stabilization and hand loss. Detector conversion/configuration
is tested with controlled results rather than a physical camera. Lighting,
distance, hand orientation, fast movement, and partial visibility receive
manual-check guidance because reproducible webcam conditions are not available
to unit tests.

The README explains every project file and public function, dependencies,
landmark numbering, vector/angle and palm-reference reasoning, model setup,
installation, execution, tests, privacy, known limitations, and common errors.

## Implementation choices left to the builder

- Pin dependency versions only after confirming Python 3.11 and Windows
  compatibility in the actual environment.
- Select sensible, named geometric thresholds based on deterministic synthetic
  tests; document that webcam-specific tuning may still be needed.
- Select a concise polling interval and camera backend/resolution that meet the
  responsiveness target without blocking the UI.
