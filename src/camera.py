# from __future__ import annotations active les annotations modernes de Python.
# Cette syntaxe permet par exemple d'écrire des types même pendant l'interprétation.
from __future__ import annotations

import sys

# TYPE_CHECKING vient du module typing et permet d'indiquer des imports réservés
# aux vérificateurs de types. Ces imports ne sont pas indispensables à l'exécution.
from typing import TYPE_CHECKING

# On importe cv2, la bibliothèque OpenCV utilisée pour ouvrir et lire la webcam.
import cv2

# Le bloc suivant s'exécute uniquement lorsqu'un outil analyse les types.
# TYPE_CHECKING vaut False pendant le fonctionnement normal du programme.
if TYPE_CHECKING:
    # NumPy fournit le tableau multidimensionnel utilisé pour représenter une image.
    # L'import est placé ici pour éviter une dépendance inutile au démarrage.
    import numpy as np


# Cette classe rassemble toutes les opérations nécessaires à une webcam.
# Elle garde en mémoire l'appareil sélectionné et son objet OpenCV de capture.
class Camera:
    """Gère l'ouverture, la lecture et la fermeture d'une webcam OpenCV."""

    # Le constructeur est appelé automatiquement lors de la création de Camera.
    # device_index identifie la webcam : 0 désigne généralement la première caméra.
    def __init__(self, device_index: int = 0) -> None:
        # On mémorise le numéro de la caméra choisie par l'utilisateur ou le programme.
        self.device_index = device_index
        # Au départ, aucune caméra n'est ouverte : la capture vaut donc None.
        self._capture: cv2.VideoCapture | None = None

    # Cette méthode ouvre la webcam configurée au moment de la création de l'objet.
    # Elle retourne True si l'ouverture réussit, sinon elle retourne False.
    def open(self) -> bool:
        """Ouvre la caméra configurée et ferme une ancienne capture si nécessaire."""
        # On ferme d'abord une éventuelle capture déjà active pour éviter deux ouvertures.
        self.release()
        # DirectShow évite les échecs de lecture du backend automatique sur Windows.
        if sys.platform == "win32":
            capture = cv2.VideoCapture(self.device_index, cv2.CAP_DSHOW)
        else:
            capture = cv2.VideoCapture(self.device_index)
        # isOpened() indique si OpenCV a réussi à accéder à la caméra.
        if not capture.isOpened():
            # Si l'accès échoue, on libère immédiatement les ressources partiellement créées.
            capture.release()
            # False informe le reste du programme que la caméra n'est pas disponible.
            return False

        # Lorsque l'ouverture réussit, on conserve l'objet capture dans l'attribut de la classe.
        self._capture = capture
        # True confirme que la webcam est prête à fournir des images.
        return True

    # Cette méthode récupère la prochaine image disponible depuis la webcam.
    # Le couple booléen/tableau indique séparément si la lecture a réussi.
    def read(self) -> tuple[bool, np.ndarray | None]:
        """Renvoie l'image suivante, ou (False, None) si aucune image n'est disponible."""
        # Si la caméra n'a jamais été ouverte, il n'existe aucune capture à lire.
        if self._capture is None:
            # Le premier False signifie que la lecture a échoué.
            # Le second None signifie qu'aucune image n'a été récupérée.
            return False, None

        # read() demande une nouvelle image à OpenCV.
        # success vaut True si une image a été obtenue.
        # frame contient l'image sous forme de tableau NumPy si success est True.
        success, frame = self._capture.read()
        # Une lecture échoue si success est False ou si OpenCV renvoie une image vide.
        if not success or frame is None:
            # Dans ce cas, on indique l'échec et l'absence d'image.
            return False, None
        # Si tout va bien, on renvoie True accompagné de l'image lue.
        return True, frame

    # Cette méthode ferme proprement l'accès à la webcam.
    # Elle peut être appelée plusieurs fois sans provoquer d'erreur.
    def release(self) -> None:
        """Libère la webcam active ; plusieurs appels successifs sont sécurisés."""
        # On vérifie qu'une caméra est réellement enregistrée avant de la fermer.
        if self._capture is not None:
            # release() demande à OpenCV de libérer la webcam pour les autres applications.
            self._capture.release()
            # On remet l'attribut à None pour indiquer qu'il n'y a plus de capture active.
            self._capture = None

    # Cette méthode spéciale permet l'utilisation de Camera dans un bloc with.
    # Python l'appelle automatiquement à l'entrée du bloc.
    def __enter__(self) -> Camera:
        # On tente d'ouvrir la caméra lorsque le bloc with commence.
        if not self.open():
            # Si l'ouverture échoue, une erreur explicite est envoyée au programme.
            raise RuntimeError(f"Could not open camera device {self.device_index}.")
        # La méthode retourne l'objet Camera pour être utilisé après le mot-clé as.
        return self

    # Cette méthode spéciale est appelée automatiquement à la sortie du bloc with.
    # Elle permet toujours de libérer la caméra, même si une erreur a été levée dedans.
    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        # On libère la webcam dans tous les cas afin de ne pas laisser la caméra verrouillée.
        self.release()
