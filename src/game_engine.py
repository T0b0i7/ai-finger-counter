# Ce module contient uniquement la logique du jeu.
# Il ne dépend ni de Tkinter, ni d'OpenCV, afin d'être facile à tester.
from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum
from typing import Callable


# Chaque état décrit une phase visible du défi.
class GameStatus(str, Enum):
    INACTIVE = "inactive"
    READY = "ready"
    IN_PROGRESS = "in_progress"
    VALIDATED = "validated"


# Difficulty associe une plage de nombres et les durées de validation.
@dataclass(frozen=True, slots=True)
class Difficulty:
    minimum: int
    maximum: int
    confirmation_seconds: float
    deadline_seconds: float | None


# Les trois niveaux proposés dans l'interface.
DIFFICULTIES = {
    "decouverte": Difficulty(0, 5, 1.8, None),
    "normal": Difficulty(0, 10, 1.2, None),
    "expert": Difficulty(0, 10, 0.8, 10.0),
}


# GameSnapshot transporte les informations nécessaires à l'affichage.
@dataclass(frozen=True, slots=True)
class GameSnapshot:
    target: int
    detected_count: int
    score: int
    successful_attempts: int
    attempt_count: int
    status: GameStatus
    stable_ratio: float
    deadline_remaining: float | None


class GameEngine:
    """Gère les défis, les scores et la stabilité sans dépendance graphique."""

    def __init__(
        self,
        difficulty_name: str = "normal",
        random_source: Callable[[], float] | None = None,
    ) -> None:
        if difficulty_name not in DIFFICULTIES:
            raise ValueError(f"Difficulté inconnue : {difficulty_name}")
        self._difficulty_name = difficulty_name
        self._difficulty = DIFFICULTIES[difficulty_name]
        self._random_source = random_source or random.random
        self.reset()

    def start(self) -> GameSnapshot:
        """Commence une partie avec un premier objectif."""
        self._status = GameStatus.IN_PROGRESS
        self._stable_seconds = 0.0
        self._validated_seconds = 0.0
        self._deadline_remaining = self._difficulty.deadline_seconds
        self._target = self._choose_target()
        return self.snapshot()

    def reset(self) -> GameSnapshot:
        """Remet complètement le moteur à son état initial."""
        self._status = GameStatus.INACTIVE
        self._target = 0
        self._detected_count = 0
        self._score = 0
        self._successful_attempts = 0
        self._attempt_count = 0
        self._stable_seconds = 0.0
        self._validated_seconds = 0.0
        self._deadline_remaining = self._difficulty.deadline_seconds
        self._previous_target: int | None = None
        return self.snapshot()

    def set_difficulty(self, name: str) -> GameSnapshot:
        """Change le niveau puis remet la partie dans un état prêt."""
        if name not in DIFFICULTIES:
            raise ValueError(f"Difficulté inconnue : {name}")
        self._difficulty_name = name
        self._difficulty = DIFFICULTIES[name]
        return self.reset()

    def next_target(self) -> GameSnapshot:
        """Passe à un nouvel objectif différent lorsque cela est possible."""
        alternatives = [
            value
            for value in range(
                self._difficulty.minimum,
                self._difficulty.maximum + 1,
            )
            if value != self._target
        ]
        if alternatives:
            random_value = min(1.0, max(0.0, float(self._random_source())))
            new_target = alternatives[
                int(random_value * len(alternatives)) % len(alternatives)
            ]
        else:
            new_target = self._target
        self._previous_target = self._target
        self._target = new_target
        self._status = GameStatus.IN_PROGRESS
        self._stable_seconds = 0.0
        self._validated_seconds = 0.0
        self._deadline_remaining = self._difficulty.deadline_seconds
        self._attempt_count += 1
        return self.snapshot()

    def update(
        self,
        detected_count: int,
        hand_count: int,
        elapsed_seconds: float,
    ) -> GameSnapshot:
        """Met à jour la stabilité à partir du temps écoulé depuis la dernière image."""
        if self._status == GameStatus.INACTIVE:
            self._detected_count = detected_count
            return self.snapshot()

        elapsed = max(0.0, elapsed_seconds)
        self._detected_count = max(0, detected_count)

        if self._status == GameStatus.VALIDATED:
            self._validated_seconds += elapsed
            if self._validated_seconds >= 1.5:
                return self.next_target()
            return self.snapshot()

        if self._difficulty.deadline_seconds is not None:
            assert self._deadline_remaining is not None
            self._deadline_remaining = max(0.0, self._deadline_remaining - elapsed)
            if self._deadline_remaining <= 0.0:
                return self.next_target()

        count_is_match = detected_count == self._target
        hand_is_present = hand_count > 0 or self._target == 0

        if count_is_match and hand_is_present:
            self._stable_seconds = min(
                self._difficulty.confirmation_seconds,
                self._stable_seconds + elapsed,
            )
            if self._stable_seconds >= self._difficulty.confirmation_seconds:
                self._status = GameStatus.VALIDATED
                self._successful_attempts += 1
                self._score += 10
                self._validated_seconds = 0.0
        else:
            self._stable_seconds = 0.0

        return self.snapshot()

    def snapshot(self) -> GameSnapshot:
        """Retourne une copie indépendante des valeurs visibles du jeu."""
        if self._difficulty.confirmation_seconds <= 0:
            ratio = 0.0
        else:
            ratio = min(
                1.0,
                self._stable_seconds / self._difficulty.confirmation_seconds,
            )
        return GameSnapshot(
            target=self._target,
            detected_count=self._detected_count,
            score=self._score,
            successful_attempts=self._successful_attempts,
            attempt_count=self._attempt_count,
            status=self._status,
            stable_ratio=ratio,
            deadline_remaining=self._deadline_remaining,
        )

    def _choose_target(self) -> int:
        """Choisit un entier dans la plage du niveau actuel."""
        span = self._difficulty.maximum - self._difficulty.minimum + 1
        random_value = min(1.0, max(0.0, float(self._random_source())))
        if random_value >= 1.0:
            return self._difficulty.maximum
        return self._difficulty.minimum + int(random_value * span) % span
