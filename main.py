# argparse lit les options écrites après le nom du fichier lors du lancement.
import argparse

# cv2 fournit les fonctions OpenCV pour afficher les images de la webcam.
import cv2


# Cette fonction affiche simplement la webcam pour vérifier que celle-ci fonctionne.
def run_camera_preview() -> None:
    # L'import est placé ici pour ne pas charger les autres modules au simple démarrage.
    from src.camera import Camera

    # On crée un objet Camera avec l'index 0 : il représente généralement la première webcam.
    camera = Camera()
    # camera.open() tente de connecter réellement la caméra à l'application.
    if not camera.open():
        print("Could not open the webcam. Check that it is connected and not in use.")
        return

    try:
        # Une boucle while True lit une image en continu jusqu'à l'arrêt demandé.
        while True:
            # read() récupère une image et indique si la lecture a réussi.
            success, frame = camera.read()
            # Si aucune image n'est disponible, on affiche un message puis on quitte la boucle.
            if not success or frame is None:
                print("Could not read a frame from the webcam.")
                break

            # imshow ouvre une petite fenêtre contenant l'image reçue.
            cv2.imshow("AI Finger Counter - Camera Check", frame)
            # waitKey attend 1 milliseconde et detecte si l'utilisateur presse une touche.
            # La touche q permet de sortir de la boucle.
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        # release ferme l'accès à la webcam, même si une erreur survient.
        camera.release()
        # Cette instruction ferme toutes les fenêtres ouvertes par OpenCV.
        cv2.destroyAllWindows()


# Cette fonction est le point d'entrée principal de l'application graphique.
def main() -> None:
    # ArgumentParser prépare la lecture des options facultatives lancées en ligne de commande.
    parser = argparse.ArgumentParser(description="Count raised fingers using your webcam.")
    # Cette option permet de lancer uniquement une vérification simple de la webcam.
    parser.add_argument(
        "--camera-check",
        action="store_true",
        help="show a simple webcam preview to verify camera access",
    )
    # parse_args transforme les arguments écrits dans le terminal en valeurs Python.
    arguments = parser.parse_args()

    # Si --camera-check est présent, on lance uniquement la prévisualisation.
    if arguments.camera_check:
        run_camera_preview()
        return

    # CustomTkinter fournit l'interface graphique moderne de l'application.
    import customtkinter as ctk
    # FingerCounterApp construit les boutons, les zones de texte et la caméra.
    from src.app import FingerCounterApp

    # CTk crée la fenêtre principale.
    root = ctk.CTk()
    # FingerCounterApp organise tous les éléments graphiques à l'intérieur de cette fenêtre.
    FingerCounterApp(root)
    # mainloop garde la fenêtre ouverte et répond aux clics de l'utilisateur.
    root.mainloop()


# Ce bloc s'exécute seulement lorsque main.py est lancé directement.
# Il ne s'exécute pas lorsqu'un autre fichier importe main.py.
if __name__ == "__main__":
    main()
