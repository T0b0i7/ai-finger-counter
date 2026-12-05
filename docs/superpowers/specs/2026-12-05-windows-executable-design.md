# Windows executable packaging design

## Intent

Let someone download and run AI Finger Counter on Windows without installing
Python or the project dependencies. Keep hand detection local to each user's
computer and webcam.

## Approaches considered

- **PyInstaller one-folder package (recommended):** distribute a ZIP containing
  the executable, bundled runtime libraries, and MediaPipe model. This is the
  more diagnosable option for a project with OpenCV and MediaPipe binaries.
- **PyInstaller one-file executable:** simpler to share as one download, but
  extracts its contents at startup and is more sensitive to bundled data paths
  and antivirus false positives.
- **Hosted browser app:** not selected. It requires a UI and webcam-capture
  rewrite rather than packaging the existing CustomTkinter desktop app.

## Proposed design

- Build a Windows x64 one-folder package from the existing Python entry point.
- Bundle the pinned application dependencies and
  `models/hand_landmarker.task`; make model lookup work both from source and
  from the frozen package.
- Keep camera access opt-in after the user clicks **Démarrer** and preserve
  local-only image processing.
- Add reproducible Windows build instructions and document how to ZIP the
  package for a GitHub Release. Do not publish or upload the project from this
  workspace.
- Defer the MP4 demo showing real hand detection until a camera supplies a
  usable image. The current Windows camera feed tested black.

## Success checks

- The packaged app starts on Windows without a separate Python installation.
- The bundled MediaPipe model loads and the normal UI starts.
- On a computer with a working webcam, clicking **Démarrer** captures frames
  and detects a hand; camera errors remain visible to the user.
- Existing unit tests pass, and the package can be built again from the
  documented steps.

## Constraints and risks

- The workspace currently has no Git repository or remote configured, so a
  public GitHub Release cannot be created from here without further setup and
  authorization.
- The model file is currently ignored by Git and must be included in the
  packaged build independently of source-control tracking.
- The current computer's Windows Camera app and OpenCV feeds are black, so
  hardware-level hand-detection acceptance and the real-use MP4 cannot be
  demonstrated on this device until that camera issue is resolved.
