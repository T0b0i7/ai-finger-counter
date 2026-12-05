# Permet d'utiliser les annotations de type modernes sans charger toutes les classes avant.
from __future__ import annotations

# dataclass simplifie la création de petites structures contenant des données.
from dataclasses import dataclass
# Path représente les chemins de fichiers Windows ou Linux de manière portable.
from pathlib import Path

# cv2 convertit les formats d'image et fournit les opérations OpenCV.
import cv2
# mp est l'interface principale de MediaPipe.
import mediapipe as mp
# NumPy représente les images et les tableaux numériques.
import numpy as np
from numpy.typing import NDArray
# vision contient les classes spécifiques à la détection des mains.
from mediapipe.tasks.python import vision


def _resolve_model_path(module_file: str | Path) -> Path:
    """Return the model path relative to the application package root."""
    return Path(module_file).resolve().parents[1] / "models" / "hand_landmarker.task"


# Cette constante pointe vers le modèle IA inclus dans le dossier du projet.
MODEL_PATH = _resolve_model_path(__file__)
MAX_HANDS = 2  # Au maximum deux mains seront recherchées dans une image.
MIN_HAND_DETECTION_CONFIDENCE = 0.5  # Seuil minimum pour détecter une main.
MIN_HAND_PRESENCE_CONFIDENCE = 0.5  # Seuil minimum pour confirmer sa présence.
MIN_TRACKING_CONFIDENCE = 0.5  # Seuil minimum pour continuer à suivre une main.


# Chaque Landmark représente un seul point détecté sur une main.
@dataclass(frozen=True, slots=True)
class Landmark:
    x: float  # Position horizontale normalisée.
    y: float  # Position verticale normalisée.
    z: float  # Profondeur relative estimée par MediaPipe.


# HandObservation rassemble tous les points d'une main et les informations associées.
@dataclass(frozen=True, slots=True)
class HandObservation:
    landmarks: tuple[Landmark, ...]  # 21 points pour une main complète.
    handedness: str | None  # left pour gauche, right pour droite, ou None.
    confidence: float | None  # Confiance donnée par MediaPipe.
    image_size: tuple[int, int]  # Largeur et hauteur de l'image d'origine.


# Cette classe charge le modèle IA puis l'utilise sur chaque nouvelle image.
class HandDetector:
    """Exécute MediaPipe Hand Landmarker en mode vidéo pour des images successives."""

    def __init__(self, model_path: str | Path | None = None) -> None:
        # Si aucun chemin n'est donné, on utilise automatiquement MODEL_PATH.
        self.model_path = Path(model_path) if model_path is not None else MODEL_PATH
        # Un modèle absent doit provoquer une erreur claire avant toute détection.
        if not self.model_path.is_file():
            raise FileNotFoundError(
                f"MediaPipe hand model not found at '{self.model_path}'. "
                "Download hand_landmarker.task and place it in the models folder."
            )

        # Les options indiquent au modèle comment il doit fonctionner.
        options = vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(self.model_path)),
            running_mode=vision.RunningMode.VIDEO,  # Mode adapté à des images en continu.
            num_hands=MAX_HANDS,
            min_hand_detection_confidence=MIN_HAND_DETECTION_CONFIDENCE,
            min_hand_presence_confidence=MIN_HAND_PRESENCE_CONFIDENCE,
            min_tracking_confidence=MIN_TRACKING_CONFIDENCE,
        )
        try:
            # Cette instruction charge réellement le fichier .task dans MediaPipe.
            self._landmarker: vision.HandLandmarker | None = (
                vision.HandLandmarker.create_from_options(options)
            )
        except (OSError, RuntimeError, ValueError) as error:
            raise RuntimeError(
                f"Could not load the MediaPipe hand model at '{self.model_path}'. "
                "Check that the model file is valid and matches Hand Landmarker."
            ) from error

        # Le premier timestamp est volontairement inférieur à toutes les valeurs futures.
        self._last_timestamp_ms = -1

    def detect(self, frame_bgr: NDArray[np.uint8], timestamp_ms: int) -> list[HandObservation]:
        """Retourne les observations de 21 points pour chaque main détectée."""
        # On refuse d'utiliser la détection après fermeture du modèle.
        if self._landmarker is None:
            raise RuntimeError("HandDetector is closed.")
        # Les images doivent avoir des timestamps strictement croissants en mode vidéo.
        if timestamp_ms <= self._last_timestamp_ms:
            raise ValueError("Video timestamps must be strictly increasing.")

        self._last_timestamp_ms = timestamp_ms
        # frame_bgr.shape[:2] contient (hauteur, largeur).
        height, width = frame_bgr.shape[:2]
        # OpenCV utilise BGR, mais MediaPipe attend généralement RGB.
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        # mp.Image transforme le tableau NumPy en objet accepté par MediaPipe.
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
        # detect_for_video analyse l'image avec le timestamp fourni.
        result = self._landmarker.detect_for_video(mp_image, timestamp_ms)

        observations: list[HandObservation] = []
        # result contient les groupes de points et la latéralité détectés.
        all_landmarks = result.hand_landmarks or []
        handedness_groups = result.handedness or []

        # enumerate fournit à la fois l'index de la main et ses 21 points.
        for hand_index, hand_landmarks in enumerate(all_landmarks):
            if len(hand_landmarks) != 21:
                raise ValueError(
                    f"Expected 21 hand landmarks, received {len(hand_landmarks)}."
                )

            # Chaque point MediaPipe est converti en notre structure Landmark.
            landmarks = tuple(
                Landmark(float(point.x), float(point.y), float(point.z))
                for point in hand_landmarks
            )
            # On récupère la latéralité correspondant au même index de main.
            category = (
                handedness_groups[hand_index][0]
                if hand_index < len(handedness_groups) and handedness_groups[hand_index]
                else None
            )
            # category_name peut être left ou right ; strip retire les espaces inutiles.
            label = category.category_name.strip().lower() if category else None
            if label not in {"left", "right"}:
                label = None
            # score indique la confiance de MediaPipe lorsque cette information existe.
            confidence = float(category.score) if category and category.score is not None else None
            observations.append(
                HandObservation(landmarks, label, confidence, (int(width), int(height)))
            )

        return observations

    def close(self) -> None:
        """Ferme la tâche MediaPipe ; plusieurs appels successifs sont sécurisés."""
        # close libère les ressources internes de MediaPipe.
        if self._landmarker is not None:
            self._landmarker.close()
            # None indique ensuite que le détecteur est fermé.
            self._landmarker = None
