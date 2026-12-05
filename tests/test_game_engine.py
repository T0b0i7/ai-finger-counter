# Ces tests vérifient le moteur de jeu sans caméra ni interface graphique.
import pytest

from src.game_engine import DIFFICULTIES, GameStatus, GameEngine


@pytest.mark.parametrize(
    ("difficulty", "minimum", "maximum", "confirmation"),
    [
        ("decouverte", 0, 5, 1.8),
        ("normal", 0, 10, 1.2),
        ("expert", 0, 10, 0.8),
    ],
)
def test_difficulty_limits(difficulty, minimum, maximum, confirmation):
    settings = DIFFICULTIES[difficulty]

    assert settings.minimum == minimum
    assert settings.maximum == maximum
    assert settings.confirmation_seconds == confirmation


def test_next_target_never_repeats_when_alternative_exists():
    engine = GameEngine("normal", random_source=lambda: 0.0)
    first = engine.start().target
    second = engine.next_target().target

    assert second != first
    assert 0 <= second <= 10


def test_stable_match_validates_normal_challenge():
    engine = GameEngine("normal", random_source=lambda: 0.0)
    snapshot = engine.start()

    snapshot = engine.update(snapshot.target, hand_count=1, elapsed_seconds=0.6)
    snapshot = engine.update(snapshot.target, hand_count=1, elapsed_seconds=0.6)

    assert snapshot.status == GameStatus.VALIDATED
    assert snapshot.successful_attempts == 1
    assert snapshot.score == 10


def test_match_short_of_confirmation_remains_in_progress():
    engine = GameEngine("normal", random_source=lambda: 0.0)
    snapshot = engine.start()
    snapshot = engine.update(snapshot.target, hand_count=1, elapsed_seconds=1.1)

    assert snapshot.status == GameStatus.IN_PROGRESS
    assert snapshot.successful_attempts == 0


def test_flicker_does_not_validate():
    engine = GameEngine("normal", random_source=lambda: 0.0)
    snapshot = engine.start()
    snapshot = engine.update(snapshot.target, hand_count=1, elapsed_seconds=0.8)
    snapshot = engine.update((snapshot.target + 1) % 11, hand_count=1, elapsed_seconds=0.8)
    snapshot = engine.update(snapshot.target, hand_count=1, elapsed_seconds=0.8)

    assert snapshot.status == GameStatus.IN_PROGRESS
    assert snapshot.stable_ratio == pytest.approx(0.666666, rel=1e-3)


def test_missing_hand_resets_confirmation():
    engine = GameEngine("normal", random_source=lambda: 0.0)
    snapshot = engine.start()
    snapshot = engine.update(snapshot.target, hand_count=1, elapsed_seconds=0.8)
    snapshot = engine.update(99, hand_count=0, elapsed_seconds=0.1)

    assert snapshot.status == GameStatus.IN_PROGRESS
    assert snapshot.stable_ratio == 0.0


def test_zero_target_can_be_completed():
    engine = GameEngine("decouverte", random_source=lambda: 0.0)
    snapshot = engine.start()
    assert snapshot.target == 0
    snapshot = engine.update(0, hand_count=0, elapsed_seconds=1.8)

    assert snapshot.status == GameStatus.VALIDATED


def test_ten_target_is_supported():
    engine = GameEngine("normal", random_source=lambda: 1.0)
    snapshot = engine.start()

    assert snapshot.target == 10
    snapshot = engine.update(10, hand_count=2, elapsed_seconds=1.2)
    assert snapshot.status == GameStatus.VALIDATED


def test_reset_clears_challenge():
    engine = GameEngine("normal", random_source=lambda: 0.0)
    engine.start()
    engine.update(0, hand_count=1, elapsed_seconds=0.6)

    snapshot = engine.reset()

    assert snapshot.status == GameStatus.INACTIVE
    assert snapshot.target == 0
    assert snapshot.score == 0
    assert snapshot.successful_attempts == 0
    assert snapshot.attempt_count == 0
    assert snapshot.stable_ratio == 0.0


def test_validated_target_advances_after_delay():
    engine = GameEngine("normal", random_source=lambda: 0.0)
    snapshot = engine.start()
    snapshot = engine.update(snapshot.target, hand_count=1, elapsed_seconds=1.2)
    previous = snapshot.target
    snapshot = engine.update(snapshot.target, hand_count=1, elapsed_seconds=1.5)

    assert snapshot.status == GameStatus.IN_PROGRESS
    assert snapshot.target != previous


def test_expert_deadline_moves_to_new_challenge_without_score():
    engine = GameEngine("expert", random_source=lambda: 0.0)
    snapshot = engine.start()
    previous = snapshot.target
    snapshot = engine.update((snapshot.target + 1) % 11, hand_count=1, elapsed_seconds=10.1)

    assert snapshot.status == GameStatus.IN_PROGRESS
    assert snapshot.target != previous
    assert snapshot.score == 0
    assert snapshot.attempt_count == 1
