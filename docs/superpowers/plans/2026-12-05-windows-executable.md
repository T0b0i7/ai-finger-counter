# Windows Executable Packaging Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce a portable Windows x64 ZIP containing an executable that runs AI Finger Counter without a separate Python installation.

**Architecture:** Use PyInstaller 6.22.3 in one-folder mode, bundling the current runtime dependencies, MediaPipe model, and required notices. Keep the existing CustomTkinter UI and local webcam processing; provide a PowerShell build script and GitHub Release instructions.

**Tech Stack:** Python 3.14.6, PyInstaller 6.22.3, existing pinned OpenCV, MediaPipe, NumPy, CustomTkinter, and Pillow dependencies.

**Spec:** `docs/superpowers/specs/2026-12-05-windows-executable-design.md`

## Global Constraints

- Build a Windows x64 application on Windows; PyInstaller is not a cross-compiler.
- Keep the existing pinned application dependencies and install PyInstaller separately as a build dependency.
- Include `models/hand_landmarker.task` and its applicable license notice in the packaged output.
- Keep webcam access opt-in after **Démarrer** and keep image processing local.
- Do not initialize Git, push code, or publish a release from this workspace; it currently has no Git repository or remote.
- The current Windows camera feed is black, so live hand detection and the real-use MP4 cannot be certified on this machine until the camera source is fixed.

## File Map

- `src/hand_detector.py`: Resolve the model path relative to the application module so it works from source and the frozen one-folder layout.
- `tests/test_hand_detector.py`: Pin source and frozen-layout model path behavior.
- `requirements-build.txt`: Pin the build-only PyInstaller dependency.
- `ai_finger_counter.spec`: Define the one-folder app, collected runtime packages, model asset, and notices.
- `scripts/build_windows.ps1`: Check prerequisites, run the build, verify required outputs, and create the distributable ZIP.
- `.gitignore`: Exclude generated `build/` and `dist/` output.
- `THIRD_PARTY_NOTICES.txt`: Include model provenance and license information with the executable.
- `LICENSES\Apache-2.0.txt`: Include the complete Apache 2.0 license text for the redistributed model.
- `README.md`: Explain build, local launch, ZIP contents, and manual GitHub Release steps.

## Review Focus

- The frozen app resolves the model from its packaged location — test both source and simulated frozen module paths in `tests/test_hand_detector.py`.
- MediaPipe/OpenCV dynamic imports or native libraries are missing — build and launch the packaged app, then start the camera worker.
- Paths containing spaces break the build script — run it from this workspace path, which contains spaces.
- The executable accidentally relies on the developer's Python environment — verify the one-folder output contains its runtime and launches without invoking the source-tree Python command.
- A black camera frame is mistaken for a packaging or hand-detection success — report live detection as unverified until a usable camera feed is available.

---

### Task 1: Resolve the model path in frozen builds

**Files:**
- Modify: `src/hand_detector.py`
- Test: `tests/test_hand_detector.py`

**Interfaces:**
- Produces: `_resolve_model_path(module_file: str | Path) -> Path`, returning the `models/hand_landmarker.task` path two parent levels above the module file.
- `HandDetector` continues to use `MODEL_PATH` by default; explicit `model_path` injection remains unchanged.

- [ ] **Step 1: Write the failing source/frozen path tests**

Add tests that pass a source module path and a simulated PyInstaller layout (`_internal/src/hand_detector.py`) to `_resolve_model_path` and assert the resulting `models/hand_landmarker.task` paths.

- [ ] **Step 2: Run the focused tests**

Run: `.\.venv\Scripts\python.exe -m pytest tests\test_hand_detector.py -q`
Expected: FAIL because `_resolve_model_path` does not exist yet.

- [ ] **Step 3: Implement `_resolve_model_path`**

Use the module file path as the root, retain the current source-tree path behavior, and initialize `MODEL_PATH` through the helper.

- [ ] **Step 4: Run the focused tests**

Run: `.\.venv\Scripts\python.exe -m pytest tests\test_hand_detector.py -q`
Expected: PASS, including existing detector tests.

### Task 2: Build a portable one-folder executable and ZIP

**Files:**
- Create: `requirements-build.txt`
- Create: `ai_finger_counter.spec`
- Create: `scripts\build_windows.ps1`
- Create: `THIRD_PARTY_NOTICES.txt`
- Create: `LICENSES\Apache-2.0.txt`
- Modify: `.gitignore`

**Interfaces:**
- Consumes: `main.py`, `src/`, pinned dependencies, `models/hand_landmarker.task`.
- Produces: `dist\AI Finger Counter\AI Finger Counter.exe` and `dist\AI_Finger_Counter_Windows.zip`.

- [ ] **Step 1: Pin the Windows build tool**

Add `PyInstaller==6.22.3` to `requirements-build.txt`; leave runtime and test dependency manifests unchanged.

- [ ] **Step 2: Define the PyInstaller spec**

Configure a windowed one-folder build named `AI Finger Counter`; collect the MediaPipe, OpenCV, CustomTkinter, and Pillow runtime assets needed by this project; place the model under `models\hand_landmarker.task` and include the third-party notices and Apache 2.0 license.

- [ ] **Step 3: Add a reproducible PowerShell build script**

Create `scripts\build_windows.ps1` to fail clearly if the model or PyInstaller is missing, invoke the spec from the project root (including when the path contains spaces), verify the executable and bundled model exist, and archive the output folder as the named ZIP.

- [ ] **Step 4: Ignore generated build output**

Add `build/` and `dist/` to `.gitignore` without ignoring the spec, build script, or model notice.

- [ ] **Step 5: Build and verify the package**

Run:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -r requirements-build.txt
.\scripts\build_windows.ps1
```

Expected: the executable, bundled model, notice and license files, and ZIP all exist at the specified paths; the script exits nonzero with an actionable message if a prerequisite is missing.

### Task 3: Smoke-test the packaged application

**Files:**
- Verify: `dist\AI Finger Counter\AI Finger Counter.exe`
- Verify: `dist\AI_Finger_Counter_Windows.zip`
- Test: existing `tests\`

- [ ] **Step 1: Run the full test suite and syntax check**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m compileall src main.py
```

Expected: all tests pass and compileall exits zero.

- [ ] **Step 2: Launch the packaged executable**

Run the built `.exe` from `dist\AI Finger Counter\`, confirm the window stays responsive, click **Démarrer**, and confirm the worker loads the bundled model without a missing-file or missing-library error.

- [ ] **Step 3: Verify hand detection on a usable camera**

With a webcam that provides a visible image, show a hand and confirm landmarks and a finger count appear. On this computer, record this check as blocked if the Windows camera feed remains black; do not count a black-frame launch as end-to-end success.

### Task 4: Document build and distribution

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Document build prerequisites and commands**

Add a Windows section for installing `requirements-build.txt`, running `scripts\build_windows.ps1`, and finding the executable and ZIP.

- [ ] **Step 2: Document use and GitHub Release steps**

Explain that users should extract the ZIP, launch `AI Finger Counter.exe`, and grant camera access when prompted. Document how a repository owner can attach the ZIP to a GitHub Release; do not initialize or publish a repository from this workspace.

- [ ] **Step 3: Check the documented paths**

Compare every build, ZIP, and executable path in the README against the build script and spec.
