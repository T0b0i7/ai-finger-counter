# Active les annotations de type modernes.
from __future__ import annotations

# Sequence décrit une liste ou une autre collection parcourable.
from typing import Sequence

# OpenCV dessine les lignes, cercles et textes sur les images.
import cv2
# MediaPipe fournit la liste officielle des connexions entre les 21 points.
import mediapipe as mp
# NumPy décrit les images sous forme de tableaux.
import numpy as np
from numpy.typing import NDArray

# Ces structures contiennent les mains observées et les résultats comptés.
from src.gesture_analyzer import FrameResult
from src.hand_detector import HandObservation


# Les couleurs sont exprimées en BGR, ordre utilisé par OpenCV.
_HAND_COLORS = ((255, 170, 72), (204, 112, 255))  # Couleurs alternatives des mains.
_ACCENT_COLOR = (255, 196, 64)  # Couleur principale du résumé.
_TEXT_COLOR = (245, 245, 250)  # Couleur du texte clair.
_BACKGROUND_COLOR = (23, 24, 35)  # Couleur sombre utilisée derrière le texte.
_FONT = cv2.FONT_HERSHEY_SIMPLEX  # Police simple fournie par OpenCV.
# Les connexions indiquent quels points doivent être reliés pour dessiner le squelette.
_CONNECTIONS = mp.tasks.vision.HandLandmarksConnections.HAND_CONNECTIONS


# Cette fonction convertit un point normalisé en position réelle en pixels.
def _pixel_position(point, width: int, height: int) -> tuple[int, int]:
    # round arrondit les coordonnées après multiplication par la taille de l'image.
    return round(point.x * width), round(point.y * height)


# Cette fonction dessine une main, ses doigts actifs et son libellé sur l'image.
def _draw_hand(
    frame: NDArray[np.uint8],
    observation: HandObservation,
    result_hand,
    hand_index: int,
) -> None:
    # On récupère les dimensions réelles de l'image.
    height, width = frame.shape[:2]
    # Chaque main reçoit une couleur différente grâce au modulo.
    color = _HAND_COLORS[hand_index % len(_HAND_COLORS)]
    # Cette liste contient les 21 positions converties en pixels.
    positions = [
        _pixel_position(point, width, height)
        for point in observation.landmarks
    ]

    # Chaque connexion relie deux points du squelette de la main.
    for connection in _CONNECTIONS:
        cv2.line(
            frame,
            positions[connection.start],
            positions[connection.end],
            color,
            2,
            cv2.LINE_AA,  # LINE_AA ajoute un léger lissage aux traits.
        )
    # Cette boucle affiche un petit cercle sur chacun des 21 points.
    for position in positions:
        cv2.circle(frame, position, 4, _TEXT_COLOR, cv2.FILLED, cv2.LINE_AA)

    # title() met une majuscule au nom left/right ; sinon on numérote la main.
    label = result_hand.handedness.title() if result_hand.handedness else f"Main {hand_index + 1}"
    # join assemble les noms séparés par des virgules ; sinon aucun doigt n'est levé.
    finger_names = ", ".join(result_hand.fingers.raised_names) or "aucun doigt"
    text = f"Main {label}: {result_hand.fingers.count} - {finger_names}"
    # Le texte reste dans les limites horizontales et sous le haut de l'image.
    label_position = (max(8, min(width - 8, positions[0][0])), max(20, positions[0][1] - 12))
    # Une première épaisse couche sombre améliore la lisibilité.
    cv2.putText(frame, text, label_position, _FONT, 0.48, _BACKGROUND_COLOR, 4, cv2.LINE_AA)
    # Une seconde couche claire donne la couleur visible du texte.
    cv2.putText(frame, text, label_position, _FONT, 0.48, _TEXT_COLOR, 1, cv2.LINE_AA)


# Cette fonction crée une nouvelle image annotée avec le squelette et les statistiques.
def draw_results(
    frame_bgr: NDArray[np.uint8],
    observations: Sequence[HandObservation],
    result: FrameResult,
    fps: float,
) -> NDArray[np.uint8]:
    """Dessine le squelette des mains et le résumé sur une copie de l'image."""
    # Les observations doivent avoir exactement le même nombre d'éléments que les résultats.
    if len(observations) != len(result.hands):
        raise ValueError("The number of hand observations and results must match.")

    # copy évite de modifier directement l'image reçue depuis la caméra.
    frame = frame_bgr.copy()
    height, width = frame.shape[:2]
    # zip associe chaque observation à son résultat correspondant.
    for index, (observation, hand_result) in enumerate(zip(observations, result.hands)):
        _draw_hand(frame, observation, hand_result, index)

    # Lorsqu'aucune main n'est détectée, un message central informe l'utilisateur.
    if not result.hands:
        message = "Aucune main detectee"
        message_size, _ = cv2.getTextSize(message, _FONT, 0.8, 2)
        position = (max(8, (width - message_size[0]) // 2), max(24, height // 2))
        cv2.putText(frame, message, position, _FONT, 0.8, _TEXT_COLOR, 2, cv2.LINE_AA)

    # Cette chaîne résume les doigts, les mains et la vitesse de traitement.
    summary = (
        f"DOIGTS: {result.total_fingers}  |  MAINS: {result.hand_count}  |  "
        f"FPS: {max(0.0, fps):.1f}"
    )
    # rectangle dessine une barre supérieure sombre sur toute la largeur.
    cv2.rectangle(frame, (0, 0), (width, 34), _BACKGROUND_COLOR, cv2.FILLED)
    # putText écrit le résumé dans cette barre.
    cv2.putText(frame, summary, (10, 23), _FONT, 0.52, _ACCENT_COLOR, 1, cv2.LINE_AA)
    return frame
