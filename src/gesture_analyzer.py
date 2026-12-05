# Active les annotations Python modernes.
from __future__ import annotations

# deque est une file limitée : elle conserve seulement les dernières valeurs.
from collections import deque
# dataclass permet de représenter simplement les résultats et les pistes de mains.
from dataclasses import dataclass, field
from typing import Sequence

# Ces imports fournissent le comptage géométrique et la structure des mains détectées.
from src.finger_counter import FingerStates, classify_fingers
from src.hand_detector import HandObservation


# HISTORY_SIZE limite le vote majoritaire aux cinq dernières détection.
HISTORY_SIZE = 5
# Une main disparue pendant plus de 0,5 seconde est supprimée du suivi.
TRACK_TIMEOUT_SECONDS = 0.5


# HandResult associe la latéralité de la main à ses doigts comptés.
@dataclass(frozen=True, slots=True)
class HandResult:
    handedness: str | None
    fingers: FingerStates


# FrameResult contient toutes les informations utiles pour une image de la webcam.
@dataclass(frozen=True, slots=True)
class FrameResult:
    hands: tuple[HandResult, ...]
    total_fingers: int  # Total de tous les doigts des mains visibles.
    hand_count: int  # Nombre de mains actuellement visibles.


# _HandTrack garde l'historique récent d'une main gauche ou droite.
@dataclass(slots=True)
class _HandTrack:
    # deque garde au plus cinq états et supprime automatiquement les plus anciens.
    history: deque[FingerStates] = field(
        default_factory=lambda: deque(maxlen=HISTORY_SIZE)
    )
    # last_seen mémorise le dernier instant où cette main a été vue.
    last_seen: float = 0.0


# Cette fonction choisit la valeur la plus fréquente pour stabiliser le résultat.
def _majority_vote(history: Sequence[FingerStates]) -> FingerStates:
    # latest représente les cinq états les plus récents.
    latest = history[-1].as_tuple()
    # Pour chaque doigt, on compte combien de fois il a été considéré levé.
    votes = tuple(
        sum(state.as_tuple()[index] for state in history)
        for index in range(len(latest))
    )
    # Le milieu sert à déterminer si un doigt atteint la majorité.
    midpoint = len(history) / 2
    return FingerStates(
        # En cas d'égalité, on conserve la décision la plus récente.
        *(votes[index] > midpoint or (votes[index] == midpoint and latest[index])
          for index in range(len(latest)))
    )


# GestureAnalyzer transforme les observations brutes en résultat stable pour l'interface.
class GestureAnalyzer:
    """Classe les mains, stabilise leurs pistes et calcule les totaux."""

    def __init__(self) -> None:
        # Les pistes sont classées dans un dictionnaire par left ou right.
        self._tracks: dict[str, _HandTrack] = {}

    def update(self, observations: Sequence[HandObservation], now: float) -> FrameResult:
        """Retourne les mains actuelles après lissage temporel."""
        # tuple(...) permet de parcourir une copie sûre pendant les suppressions.
        for handedness, track in tuple(self._tracks.items()):
            # Une piste trop ancienne n'est plus liée à une main visible.
            if now - track.last_seen > TRACK_TIMEOUT_SECONDS:
                del self._tracks[handedness]

        # Cette étape compte les mains associées à chaque latéralité.
        known_counts: dict[str, int] = {}
        for observation in observations:
            if observation.handedness in {"left", "right"}:
                known_counts[observation.handedness] = (
                    known_counts.get(observation.handedness, 0) + 1
                )
        # Deux mains avec le même côté sont ambiguës : leur historique est supprimé.
        for handedness, count in known_counts.items():
            if count > 1:
                self._tracks.pop(handedness, None)

        results: list[HandResult] = []
        for observation in observations:
            # classify_fingers réalise le calcul géométrique des cinq doigts.
            fingers = classify_fingers(
                observation.landmarks,
                observation.handedness,
                observation.image_size,
            )
            handedness = observation.handedness
            # Sans latéralité connue ou avec un doublon ambigu, aucun vote n'est appliqué.
            if handedness not in {"left", "right"} or known_counts[handedness] > 1:
                results.append(HandResult(handedness, fingers))
                continue

            # setdefault récupère la piste existante ou crée une nouvelle piste.
            track = self._tracks.setdefault(handedness, _HandTrack())
            track.history.append(fingers)
            track.last_seen = now
            # On affiche le vote majoritaire au lieu du résultat brut potentiellement instable.
            results.append(HandResult(handedness, _majority_vote(tuple(track.history))))

        hands = tuple(results)
        return FrameResult(
            hands=hands,
            total_fingers=sum(hand.fingers.count for hand in hands),
            hand_count=len(hands),
        )

    def reset(self) -> None:
        """Efface toute la mémoire temporelle des mains."""
        self._tracks.clear()
