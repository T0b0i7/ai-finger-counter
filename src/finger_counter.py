# Active les annotations modernes pour rendre les signatures plus lisibles.
from __future__ import annotations

# dataclass permet de créer simplement des objets contenant plusieurs valeurs.
from dataclasses import dataclass
# acos calcule un angle en radians ; degrees le transforme ensuite en degrés.
from math import acos, degrees
# Sequence représente une collection dont les éléments peuvent être parcourus.
from typing import Sequence

# NumPy permet de réaliser rapidement les calculs mathématiques sur les points.
import numpy as np
# NDArray décrit pour les outils de vérification un tableau NumPy multidimensionnel.
from numpy.typing import NDArray

# Landmark est la petite structure contenant les coordonnées x, y et z d'un point.
from src.hand_detector import Landmark


# EPSILON évite les divisions par des nombres presque égaux à zéro.
EPSILON = 1e-8
# Un doigt est considéré tendu seulement si ses articulations forment presque une ligne.
FINGER_EXTENSION_ANGLE_DEGREES = 150.0
# Cette valeur exige aussi que le bout du doigt soit assez loin de sa base.
FINGER_EXTENSION_PROJECTION = 1.5
# Le pouce utilise un seuil d'angle légèrement différent des quatre autres doigts.
THUMB_EXTENSION_ANGLE_DEGREES = 145.0
# Fraction minimale du mouvement latéral nécessaire pour reconnaître le pouce levé.
THUMB_LATERAL_FRACTION = 0.25
# Les noms servent à afficher les doigts actifs dans l'interface.
FINGER_NAMES = ("Pouce", "Index", "Majeur", "Annulaire", "Auriculaire")

# Chaque tuple contient les indices MediaPipe des quatre articulations d'un doigt :
# base MCP, articulation PIP, articulation DIP et bout du doigt.
_FINGER_JOINTS = (
    (5, 6, 7, 8),   # Index
    (9, 10, 11, 12), # Majeur
    (13, 14, 15, 16), # Annulaire
    (17, 18, 19, 20), # Auriculaire
)


# Cette structure immuable représente les cinq doigts levés ou repliés.
@dataclass(frozen=True, slots=True)
class FingerStates:
    thumb: bool
    index: bool
    middle: bool
    ring: bool
    pinky: bool

    # sum() additionne les booléens : Python compte True comme 1 et False comme 0.
    @property
    def count(self) -> int:
        return sum(self.as_tuple())

    # Cette propriété retourne uniquement les noms des doigts actuellement levés.
    @property
    def raised_names(self) -> tuple[str, ...]:
        return tuple(name for name, raised in zip(FINGER_NAMES, self.as_tuple()) if raised)

    # as_tuple fournit les cinq états dans un ordre simple et prévisible.
    def as_tuple(self) -> tuple[bool, bool, bool, bool, bool]:
        return (self.thumb, self.index, self.middle, self.ring, self.pinky)


# Cette fonction calcule l'angle formé par trois points autour d'une articulation centrale.
def _angle_degrees(first: NDArray[np.float64], joint: NDArray[np.float64],
                   last: NDArray[np.float64]) -> float:
    # Chaque vecteur part du point central vers les deux autres points.
    first_vector = first - joint
    last_vector = last - joint
    # Le dénominateur contient les longueurs des deux vecteurs.
    denominator = float(np.linalg.norm(first_vector) * np.linalg.norm(last_vector))
    # Si une longueur est nulle, l'angle ne peut pas être calculé correctement.
    if denominator <= EPSILON:
        return 0.0

    # Le produit scalaire permet de retrouver le cosinus de l'angle.
    cosine = float(np.dot(first_vector, last_vector) / denominator)
    # La plage -1 à 1 évite des erreurs d'arrondi ; acos puis degrees donnent des degrés.
    return degrees(acos(max(-1.0, min(1.0, cosine))))


# Cette fonction détermine si un doigt autre que le pouce est levé.
def _finger_is_extended(points: NDArray[np.float64], indexes: tuple[int, int, int, int]) -> bool:
    # On extrait les quatre indices du doigt dans l'ordre allant de la paume au bout.
    mcp_index, pip_index, dip_index, tip_index = indexes
    # On récupère ensuite les coordonnées correspondantes dans le tableau NumPy.
    mcp = points[mcp_index]
    pip = points[pip_index]
    dip = points[dip_index]
    tip = points[tip_index]

    # On calcule l'angle aux deux principales articulations du doigt.
    pip_angle = _angle_degrees(mcp, pip, dip)
    dip_angle = _angle_degrees(pip, dip, tip)
    # axis représente la direction générale du doigt depuis sa base.
    axis = pip - mcp
    # Cette longueur au carré permet de vérifier que l'axe existe.
    axis_length_squared = float(np.dot(axis, axis))
    if axis_length_squared <= EPSILON:
        return False

    # Le produit scalaire mesure si le bout du doigt suit réellement cette direction.
    extension = float(np.dot(tip - mcp, axis) / axis_length_squared)
    return (
        # Les deux angles doivent être suffisamment proches d'une ligne droite.
        min(pip_angle, dip_angle) >= FINGER_EXTENSION_ANGLE_DEGREES
        # Le bout doit aussi être assez distant de la base du doigt.
        and extension >= FINGER_EXTENSION_PROJECTION
    )


# Cette fonction possède une logique séparée car le pouce se déplace latéralement.
def _thumb_is_extended(
    points: NDArray[np.float64],
    handedness: str | None,
) -> bool:
    # Chaque variable représente un repère précis du modèle MediaPipe.
    wrist = points[0]
    index_mcp = points[5]
    middle_mcp = points[9]
    pinky_mcp = points[17]
    thumb_base = points[2]
    thumb_ip = points[3]
    thumb_tip = points[4]

    # Cette direction va du poignet vers le majeur et sert d'axe central de la paume.
    palm_axis = middle_mcp - wrist
    palm_axis_length = float(np.linalg.norm(palm_axis))
    if palm_axis_length <= EPSILON:
        return False
    palm_axis /= palm_axis_length

    # On calcule le centre approximatif de la paume.
    palm_center = (index_mcp + pinky_mcp) / 2
    # thumb_side représente la position du pouce par rapport à cette paume.
    thumb_side = thumb_base - palm_center
    # On retire la composante parallèle à l'axe afin de garder uniquement le côté latéral.
    thumb_side -= float(np.dot(thumb_side, palm_axis)) * palm_axis
    thumb_side_length = float(np.linalg.norm(thumb_side))

    # Si le côté latéral ne peut pas être calculé, la latéralité connue donne une direction.
    if thumb_side_length <= EPSILON:
        if handedness not in {"left", "right"}:
            return False
        thumb_side = index_mcp - pinky_mcp
        # Left et right utilisent un sens inverse pour adapter la comparaison.
        sign = 1.0 if handedness == "left" else -1.0
        thumb_side *= sign
        thumb_side_length = float(np.linalg.norm(thumb_side))
        if thumb_side_length <= EPSILON:
            return False

    # On normalise la direction latérale pour obtenir une longueur égale à 1.
    thumb_side /= thumb_side_length
    palm_width = float(np.linalg.norm(index_mcp - pinky_mcp))
    thumb_angle = _angle_degrees(points[1], thumb_base, thumb_ip)
    lateral_extension = float(np.dot(thumb_tip - thumb_base, thumb_side))

    return (
        # Le pouce doit former un angle suffisamment tendu.
        thumb_angle >= THUMB_EXTENSION_ANGLE_DEGREES
        # Son bout doit avancer latéralement d'au moins 25 % de la largeur de la paume.
        and lateral_extension >= palm_width * THUMB_LATERAL_FRACTION
    )


# Cette fonction publique reçoit les 21 points détectés et retourne leur interprétation.
def classify_fingers(
    landmarks: Sequence[Landmark],
    handedness: str | None,
    image_size: tuple[int, int],
) -> FingerStates:
    """Classe les cinq doigts à partir de 21 points MediaPipe normalisés."""
    # Une main valide doit contenir exactement 21 repères.
    if len(landmarks) != 21:
        raise ValueError(f"Expected 21 hand landmarks, received {len(landmarks)}.")

    # image_size doit toujours contenir une largeur et une hauteur.
    if len(image_size) != 2:
        raise ValueError("Image size must be a (width, height) pair.")
    width, height = image_size
    # Une largeur ou une hauteur nulle empêcherait les calculs géométriques.
    if width <= 0 or height <= 0:
        raise ValueError("Image width and height must be positive.")

    # Le rapport largeur/hauteur corrige les déformations selon les dimensions de l'image.
    aspect_ratio = width / height
    # np.asarray convertit les points de MediaPipe en tableau NumPy utilisable.
    points = np.asarray(
        [(point.x * aspect_ratio, point.y, point.z * aspect_ratio) for point in landmarks],
        dtype=np.float64,
    )
    # isfinite vérifie que toutes les coordonnées sont des nombres normaux.
    if not np.isfinite(points).all():
        raise ValueError("Landmark coordinates must be finite.")

    # On transforme left/right en minuscules pour accepter les variations de format.
    normalized_handedness = handedness.lower() if handedness is not None else None
    # On commence par déterminer l'état du pouce.
    extended = [_thumb_is_extended(points, normalized_handedness)]
    # extend ajoute ensuite l'état des quatre autres doigts.
    extended.extend(_finger_is_extended(points, joints) for joints in _FINGER_JOINTS)
    # FingerStates assemble les cinq booléens en une seule structure.
    return FingerStates(*extended)
