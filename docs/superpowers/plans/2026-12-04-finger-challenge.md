# Finger Challenge Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an educational finger-counting challenge while preserving the existing counter and camera lifecycle.

**Architecture:** Create a pure-Python `GameEngine` that owns targets, difficulty, stability, score and state transitions. The existing UI thread feeds detected totals into that engine every frame and renders a new challenge card; camera and MediaPipe processing remain unchanged.

**Tech Stack:** Python, CustomTkinter, MediaPipe, OpenCV, NumPy, pytest.

**Spec:** `docs/superpowers/specs/2026-12-04-educational-finger-game-design.md`

## Global Constraints

- Python 3.11 or the project's current Python environment; do not add dependencies.
- Camera frames remain local and are never saved or transmitted.
- Camera access starts only from `start_camera()` and resources are released on stop, errors and close.
- Keep worker/OpenCV/MediaPipe processing off the Tkinter thread.
- Use the existing `FrameResult.total_fingers` and `FrameResult.hand_count` values.
- The existing 46 tests must remain passing.
- A challenge target is accepted only after a stable match for its difficulty duration.
- Preserve the existing counter mode as the default behavior.

## Review Focus

- A correct count that flickers must not count: owned by `test_game_engine.py::test_flicker_does_not_validate`.
- Losing the hand during confirmation must reset stability: owned by `test_game_engine.py::test_missing_hand_resets_confirmation`.
- A target of 0 must be allowed: owned by `test_game_engine.py::test_zero_target_can_be_completed`.
- Reaching 10 with two hands must be supported: owned by `test_game_engine.py::test_ten_target_is_supported`.
- Resetting mid-challenge must clear score and stability consistently: owned by `test_game_engine.py::test_reset_clears_challenge`.

---

### Task 1: Define the Pure Game Engine

**Files:**
- Create: `src/game_engine.py`
- Test: `tests/test_game_engine.py`

**Interfaces:**
- Consumes: no Tkinter, OpenCV or MediaPipe APIs.
- Produces:
  - `GameStatus` enum values `INACTIVE`, `READY`, `IN_PROGRESS`, `VALIDATED`.
  - `Difficulty` dataclass with `minimum`, `maximum`, `confirmation_seconds`, `deadline_seconds: float | None`.
  - `DIFFICULTIES: dict[str, Difficulty]` for `decouverte`, `normal`, `expert`.
  - `GameSnapshot` dataclass fields `target`, `detected_count`, `score`, `successful_attempts`, `attempt_count`, `status`, `stable_ratio`, `deadline_remaining`.
  - `GameEngine(difficulty_name: str = "normal", random_source: Callable[[], float] | None = None)`.
  - `GameEngine.start() -> GameSnapshot`
  - `GameEngine.reset() -> GameSnapshot`
  - `GameEngine.set_difficulty(name: str) -> GameSnapshot`
  - `GameEngine.next_target() -> GameSnapshot`
  - `GameEngine.update(detected_count: int, hand_count: int, elapsed_seconds: float) -> GameSnapshot`
  - `GameEngine.snapshot() -> GameSnapshot`

- [ ] **Step 1: Write failing tests for difficulty limits and target bounds.**

Add tests proving:
- `decouverte` targets range 0-5.
- `normal` targets range 0-10.
- `expert` targets range 0-10.
- `next_target()` rejects a repeated target when at least one alternative target exists.

- [ ] **Step 2: Write failing tests for stability and reset.**

Add tests proving:
- a matching count for 1.2 seconds in normal mode transitions to `VALIDATED`, increments score by 10 and increments `successful_attempts`.
- a count matching for 1.1 seconds remains `IN_PROGRESS`.
- a flickering count resets confirmation.
- `hand_count == 0` resets confirmation.
- target 0 is accepted by showing 0 fingers.
- target 10 is represented in the normal range and has no artificial upper cap below 10.
- `reset()` sets status `INACTIVE`, target 0, score 0, successes 0, attempts 0 and stable ratio 0.

- [ ] **Step 3: Run `pytest tests/test_game_engine.py -q` and verify failures.**

- [ ] **Step 4: Implement the enum, dataclasses, difficulty constants and `GameEngine` methods in `src/game_engine.py`.**

Use elapsed seconds supplied by the app; do not use wall clocks or timers inside the engine. Select targets deterministically through `random_source`; use the first target only when no random source is supplied? The implementation may use `random.random`, but tests must supply a deterministic callable.

- [ ] **Step 5: Run `pytest tests/test_game_engine.py -q` and verify all engine tests pass.**

- [ ] **Step 6: Run `pytest -q` and verify the complete suite still passes.**

### Task 2: Integrate the Challenge into App State

**Files:**
- Modify: `src/app.py`
- Test: `tests/test_app_lifecycle.py`

**Interfaces:**
- Consumes: `GameEngine`, `GameSnapshot`, `FrameResult`.
- Produces:
  - `FingerCounterApp._game_engine: GameEngine`
  - `FingerCounterApp.start_game() -> None`
  - `FingerCounterApp.reset_game() -> None`
  - `FingerCounterApp.set_game_difficulty(name: str) -> None`
  - `FingerCounterApp._update_game(snapshot: GameSnapshot) -> None`

- [ ] **Step 1: Add failing lifecycle tests for game methods.**

Add tests proving:
- `start_game()` creates a challenge and does not open the camera.
- `reset_game()` returns game status inactive and zero score.
- `_update_game()` updates the app snapshot with no Tkinter calls when `build_ui=False`.
- stopping the camera does not reset or advance the game.

- [ ] **Step 2: Run `pytest tests/test_app_lifecycle.py -q` and verify failures.**

- [ ] **Step 3: Add `_game_engine` and game-state attributes to `FingerCounterApp.__init__`.**

The app owns one engine initialized with normal difficulty. Import `GameEngine`, `GameSnapshot` and `GameStatus` in `src/app.py`.

- [ ] **Step 4: Implement `start_game()`, `reset_game()`, `set_game_difficulty()` and `_update_game(snapshot)`.**

`start_game()` calls `GameEngine.start()` and starts the camera only if the camera is not already running. `reset_game()` calls `GameEngine.reset()` without closing the camera. `_update_game()` stores the latest game snapshot in a lock-protected app attribute.

- [ ] **Step 5: Feed each successfully published `FrameResult` into the engine.**

In `_process_camera()`, call `_update_game(self._game_engine.update(result.total_fingers, result.hand_count, elapsed))` once per frame when the game status is not inactive. Here `elapsed` is the existing frame elapsed time, never a separate wall-clock call.

- [ ] **Step 6: Run `pytest tests/test_app_lifecycle.py -q` and verify app lifecycle tests pass.**

### Task 3: Add the Challenge UI Card

**Files:**
- Modify: `src/app.py`
- Test: `tests/test_app_lifecycle.py`

**Interfaces:**
- Consumes: `GameSnapshot`.
- Produces:
  - `_game_card` widgets for target, detected count, feedback, progress and score.
  - `_difficulty_menu`
  - `_start_game_button`
  - `_reset_game_button`

- [ ] **Step 1: Write or adapt failing UI-state tests.**

Add tests or assertions for `build_ui=False` that the app can expose game snapshot state and that `start_game()`/`reset_game()` remain safe.

- [ ] **Step 2: Run `pytest tests/test_app_lifecycle.py -q` and verify the UI integration test fails only for missing UI/state support.**

- [ ] **Step 3: Add a challenge card below the finger card in `_create_ui()`.**

The card includes:
- title `DÉFI DES DOIGTS`;
- target label `Montrez 0 doigts` initially;
- detected label `Détecté : 0`;
- progress bar;
- score label `Score : 0`;
- success label `À vous de jouer`;
- difficulty selector with `Découverte`, `Normal`, `Expert`;
- `Commencer` and `Recommencer` buttons.

Use the existing `PANEL`, `PANEL_ALT`, `ACCENT`, `TEXT`, `MUTED`, `SUCCESS` and `ERROR` constants.

- [ ] **Step 4: Implement `_render_game_snapshot(snapshot)` with visual feedback.**

- `VALIDATED` shows `Bravo !` and green text.
- `IN_PROGRESS` shows `Essayez encore` or `Compte stable…` according to snapshot stable ratio.
- `READY` shows `À vous de jouer`.
- `INACTIVE` shows `Commencez un défi`.
- update the progress bar from `snapshot.stable_ratio`.
- update target, detected count and score labels.

- [ ] **Step 5: Call `_render_game_snapshot()` inside `_poll_updates()` when a snapshot changed.**

- [ ] **Step 6: Run `pytest tests/test_app_lifecycle.py tests/test_app_lifecycle.py::test_stop_and_close_release_resources_once_and_cancel_ui_callback -q` and verify lifecycle behavior passes.**

- [ ] **Step 7: Run `pytest -q` and verify all tests pass.**

### Task 4: Add Automatic Next Challenge and Feedback

**Files:**
- Modify: `src/game_engine.py`
- Modify: `src/app.py`
- Test: `tests/test_game_engine.py`

**Interfaces:**
- Consumes: `GameSnapshot.status`.
- Produces: game engine's `VALIDATED` state and app call to `next_target()` after 1.5 seconds.

- [ ] **Step 1: Add failing test for automatic target succession.**

Add a test proving that after a successful normal challenge, calling `update()` for 1.5 seconds in `VALIDATED` advances to a different target and sets status `IN_PROGRESS`.

- [ ] **Step 2: Run `pytest tests/test_game_engine.py::test_validated_target_advances_after_delay -q` and verify it fails.**

- [ ] **Step 3: Implement a validated delay in `GameEngine.update()`.**

Track `validated_elapsed_seconds` inside `GameEngine` and call `next_target()` after 1.5 seconds. `next_target()` must set status `IN_PROGRESS`, increment `attempt_count` and choose a target different from the previous target.

- [ ] **Step 4: Add a failing expert deadline test.**

Add a test proving expert deadline starts at 10.0 seconds and an elapsed update of 10.1 seconds moves the target to a new challenge, increments `attempt_count`, and keeps score unchanged.

- [ ] **Step 5: Implement expert deadline handling in `GameEngine.update()`.**

In expert mode, decrement `deadline_remaining`; at or below zero call `next_target()` and continue from an in-progress challenge.

- [ ] **Step 6: Run `pytest tests/test_game_engine.py -q` and verify engine tests pass.**

### Task 5: Document and Validate the Feature

**Files:**
- Modify: `README.md`
- Modify: existing comments if public names changed
- Test: `tests/test_game_engine.py`
- Test: `tests/test_app_lifecycle.py`

- [ ] **Step 1: Add README installation/run instructions for the game mode.**

Document `Démarrer`, `Commencer`, difficulty choices, target range, stability duration and privacy behavior.

- [ ] **Step 2: Update the README architecture list with `src/game_engine.py` and `tests/test_game_engine.py`.**

- [ ] **Step 3: Run `pytest -q` and verify 46+ tests pass.**

- [ ] **Step 4: Run `python -m py_compile main.py src/*.py tests/*.py` and verify every Python file compiles.**

- [ ] **Step 5: Start the app and verify the window opens.**

Use `.venv\Scripts\python.exe main.py`. Stop and close it; manually verify no webcam opens until the Start button is used.
