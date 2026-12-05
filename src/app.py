from __future__ import annotations

# threading permet de faire tourner la webcam dans un fil séparé de l'interface.
import threading
# time fournit les horloges utilisées pour calculer les FPS.
import time
# tkinter fournit la base technique utilisée par CustomTkinter.
import tkinter as tk
# dataclass représente simplement une image et ses résultats.
from dataclasses import dataclass
# Callable décrit les fonctions utilisées comme fabriques de caméra et de détecteur.
from typing import Callable

# cv2 convertit les couleurs des images OpenCV.
import cv2
# ctk fournit les widgets modernes de la fenêtre.
import customtkinter as ctk
# NumPy décrit les tableaux d'images.
import numpy as np
# Pillow transforme une image NumPy en image affichable par CustomTkinter.
from PIL import Image
from numpy.typing import NDArray

# Les modules locaux réalisent la caméra, l'analyse et le dessin.
from src.camera import Camera
from src.game_engine import GameEngine, GameSnapshot, GameStatus
from src.gesture_analyzer import FrameResult, GestureAnalyzer
from src.hand_detector import HandDetector
from src.visualizer import draw_results


# La boucle graphique vérifie les nouvelles images environ trente fois par seconde.
POLL_INTERVAL_MS = 33
# La fermeture attend au maximum deux secondes que le worker termine.
WORKER_JOIN_TIMEOUT_SECONDS = 2.0
# Rapport largeur/hauteur utilisé pour afficher l'aperçu vidéo.
VIDEO_ASPECT_RATIO = 4 / 3
# Les couleurs suivantes appliquent le thème sombre de l'application.
BACKGROUND = "#101117"
PANEL = "#191b25"
PANEL_ALT = "#20232f"
ACCENT = "#6c7cff"
TEXT = "#f3f4f8"
MUTED = "#9ca3b8"
SUCCESS = "#49d89a"
ERROR = "#ff667a"
# Chaque couple contient le nom affiché et la clé interne de l'indicateur.
FINGER_LABELS = (
    ("Pouce", "thumb"),
    ("Index", "index"),
    ("Majeur", "middle"),
    ("Annulaire", "ring"),
    ("Auriculaire", "pinky"),
)


@dataclass(frozen=True, slots=True)
class _FrameSnapshot:
    # Image déjà dessinée pour l'affichage.
    frame: NDArray[np.uint8] | None
    # Résultat complet des mains détectées.
    result: FrameResult | None
    # Nombre d'images traitées par seconde.
    fps: float
    # Message d'état de la caméra.
    status: str


class FingerCounterApp:
    """Coordonne l'interface CustomTkinter et le worker vision en arrière-plan."""

    def __init__(
        self,
        root: ctk.CTk,
        camera_factory: Callable[[], Camera] = Camera,
        detector_factory: Callable[[], HandDetector] = HandDetector,
        build_ui: bool = True,
    ) -> None:
        # On conserve la fenêtre principale reçue depuis main.py.
        self.root = root
        # Les fabriques permettent de remplacer facilement caméra/détecteur pendant les tests.
        self._camera_factory = camera_factory
        self._detector_factory = detector_factory
        self._ui_enabled = build_ui
        # Le verrou protège les données échangées entre le thread UI et le worker.
        self._lock = threading.Lock()
        self._latest_snapshot: _FrameSnapshot | None = None
        self._last_rendered_snapshot: _FrameSnapshot | None = None
        self._status = "Caméra inactive"
        self._worker: threading.Thread | None = None
        self._stop_event: threading.Event | None = None
        self._after_id: str | None = None
        self._closed = False
        self._video_image: ctk.CTkImage | None = None
        # Le moteur de jeu reste indépendant de la caméra et de l'interface.
        self._game_engine = GameEngine("normal")
        self._game_snapshot: GameSnapshot | None = None
        self._game_lock = threading.RLock()
        self._camera: Camera | None = None

        if self._ui_enabled:
            # Toutes les fenêtres utilisées ici auront un thème sombre.
            ctk.set_appearance_mode("dark")
            self._create_ui()
        # Cette fonction est appelée lorsqu'on clique sur la croix de fermeture.
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    @property
    def status_text(self) -> str:
        # Le with garantit que personne ne lit l'état pendant qu'il est modifié.
        with self._lock:
            return self._status

    def _set_status(self, status: str) -> None:
        # Le verrou évite une modification simultanée depuis plusieurs threads.
        with self._lock:
            self._status = status

    @property
    def game_snapshot(self) -> GameSnapshot:
        # Retourne le dernier état du jeu sous une lecture protégée.
        with self._lock:
            if self._game_snapshot is None:
                with self._game_lock:
                    return self._game_engine.snapshot()
            return self._game_snapshot

    @property
    def game_status_text(self) -> str:
        return self.game_snapshot.status.value.upper()

    def start_game(self) -> GameSnapshot:
        """Démarre un défi et ouvre la caméra si nécessaire."""
        if self._closed:
            return self.game_snapshot
        with self._game_lock:
            snapshot = self._game_engine.start()
        self._update_game(snapshot)
        self.start_camera()
        return snapshot

    def reset_game(self) -> GameSnapshot:
        """Remet le défi à zéro sans fermer la webcam."""
        with self._game_lock:
            snapshot = self._game_engine.reset()
        self._update_game(snapshot)
        return snapshot

    def set_game_difficulty(self, name: str) -> GameSnapshot:
        """Change le niveau puis retourne l'état remis à zéro."""
        with self._game_lock:
            snapshot = self._game_engine.set_difficulty(name)
        self._update_game(snapshot)
        return snapshot

    def _difficulty_changed(self, label: str) -> None:
        # L'OptionMenu affiche des noms français et le moteur utilise des clés simples.
        names = {"Découverte": "decouverte", "Normal": "normal", "Expert": "expert"}
        self.set_game_difficulty(names[label])

    def _update_game(self, snapshot: GameSnapshot) -> None:
        # Le verrou protège le snapshot utilisé ensuite par le thread principal.
        with self._lock:
            self._game_snapshot = snapshot

    def _create_ui(self) -> None:
        self.root.title("AI Finger Counter")
        self.root.geometry("1180x760")
        self.root.minsize(940, 640)
        self.root.configure(fg_color=BACKGROUND)
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self.root, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=28, pady=(22, 16))
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            header,
            text="AI Finger Counter",
            font=ctk.CTkFont(size=27, weight="bold"),
            text_color=TEXT,
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            header,
            text="Détection des mains en temps réel · traitement local",
            font=ctk.CTkFont(size=13),
            text_color=MUTED,
        ).grid(row=1, column=0, sticky="w", pady=(3, 0))
        self._status_label = ctk.CTkLabel(
            header,
            text="●  Caméra inactive",
            text_color=MUTED,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color=PANEL,
            corner_radius=18,
            padx=14,
            pady=8,
        )
        self._status_label.grid(row=0, column=1, rowspan=2, sticky="e")

        body = ctk.CTkFrame(self.root, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew", padx=28, pady=(0, 24))
        body.grid_columnconfigure(0, weight=7, uniform="main")
        body.grid_columnconfigure(1, weight=4, uniform="main")
        body.grid_rowconfigure(0, weight=1)

        video_card = ctk.CTkFrame(body, fg_color=PANEL, corner_radius=18)
        video_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        video_card.grid_columnconfigure(0, weight=1)
        video_card.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(
            video_card,
            text="APERÇU DE LA CAMÉRA",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=MUTED,
        ).grid(row=0, column=0, sticky="w", padx=20, pady=(18, 12))
        self._video_label = ctk.CTkLabel(
            video_card,
            text="Démarrez la caméra pour lancer la détection",
            font=ctk.CTkFont(size=15),
            text_color=MUTED,
            fg_color="#0c0d12",
            corner_radius=12,
        )
        self._video_label.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 16))

        panel = ctk.CTkFrame(body, fg_color="transparent")
        panel.grid(row=0, column=1, sticky="nsew", padx=(12, 0))
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(0, weight=1)

        counter_card = ctk.CTkFrame(panel, fg_color=PANEL, corner_radius=18)
        counter_card.grid(row=0, column=0, sticky="new")
        ctk.CTkLabel(
            counter_card,
            text="DOIGTS DÉTECTÉS",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=MUTED,
        ).grid(row=0, column=0, sticky="w", padx=20, pady=(18, 0))
        self._total_label = ctk.CTkLabel(
            counter_card,
            text="0",
            font=ctk.CTkFont(size=72, weight="bold"),
            text_color=TEXT,
        )
        self._total_label.grid(row=1, column=0, sticky="w", padx=18, pady=(0, 4))
        self._hands_count_label = ctk.CTkLabel(
            counter_card,
            text="0 main détectée",
            font=ctk.CTkFont(size=13),
            text_color=MUTED,
        )
        self._hands_count_label.grid(row=2, column=0, sticky="w", padx=20, pady=(0, 16))

        fingers_card = ctk.CTkFrame(panel, fg_color=PANEL, corner_radius=18)
        fingers_card.grid(row=1, column=0, sticky="ew", pady=(14, 0))
        fingers_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            fingers_card,
            text="DOIGTS LEVÉS",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=MUTED,
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(16, 8))
        self._finger_indicators: dict[str, ctk.CTkLabel] = {}
        for row, (label, key) in enumerate(FINGER_LABELS, start=1):
            indicator = ctk.CTkLabel(
                fingers_card,
                text=f"○  {label}",
                font=ctk.CTkFont(size=13),
                text_color=MUTED,
                fg_color=PANEL_ALT,
                corner_radius=9,
                anchor="w",
            )
            indicator.grid(row=row, column=0, sticky="ew", padx=14, pady=3)
            self._finger_indicators[key] = indicator
        self._hand_details_label = ctk.CTkLabel(
            fingers_card,
            text="Aucune main détectée",
            font=ctk.CTkFont(size=12),
            text_color=MUTED,
            anchor="w",
            justify="left",
            wraplength=330,
        )
        self._hand_details_label.grid(row=6, column=0, sticky="ew", padx=18, pady=(12, 16))

        controls = ctk.CTkFrame(panel, fg_color="transparent")
        controls.grid(row=2, column=0, sticky="ew", pady=(14, 0))
        controls.grid_columnconfigure((0, 1), weight=1)
        self._start_button = ctk.CTkButton(
            controls,
            text="Démarrer",
            command=self.start_camera,
            height=42,
            corner_radius=12,
            fg_color=ACCENT,
            hover_color="#5667ec",
            font=ctk.CTkFont(size=14, weight="bold"),
        )
        self._start_button.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self._stop_button = ctk.CTkButton(
            controls,
            text="Arrêter",
            command=self.stop_camera,
            height=42,
            corner_radius=12,
            fg_color=PANEL_ALT,
            hover_color="#303442",
            text_color=TEXT,
            font=ctk.CTkFont(size=14, weight="bold"),
            state="disabled",
        )
        self._stop_button.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        self._fps_label = ctk.CTkLabel(
            panel,
            text="Traitement : — FPS",
            font=ctk.CTkFont(size=12),
            text_color=MUTED,
        )
        self._fps_label.grid(row=3, column=0, sticky="w", padx=4, pady=(12, 0))

        game_card = ctk.CTkFrame(panel, fg_color=PANEL, corner_radius=18)
        game_card.grid(row=4, column=0, sticky="ew", pady=(12, 0))
        game_card.grid_columnconfigure((0, 1), weight=1)
        ctk.CTkLabel(
            game_card,
            text="DÉFI DES DOIGTS",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=MUTED,
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=18, pady=(14, 4))
        self._game_target_label = ctk.CTkLabel(
            game_card,
            text="Montrez 0 doigts",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=TEXT,
        )
        self._game_target_label.grid(row=1, column=0, columnspan=2, sticky="w", padx=18)
        self._game_detected_label = ctk.CTkLabel(
            game_card,
            text="Détecté : 0",
            font=ctk.CTkFont(size=12),
            text_color=MUTED,
        )
        self._game_detected_label.grid(row=2, column=0, sticky="w", padx=18, pady=(4, 0))
        self._game_score_label = ctk.CTkLabel(
            game_card,
            text="Score : 0",
            font=ctk.CTkFont(size=12),
            text_color=MUTED,
        )
        self._game_score_label.grid(row=2, column=1, sticky="e", padx=18, pady=(4, 0))
        self._game_progress = ctk.CTkProgressBar(
            game_card,
            height=8,
            corner_radius=4,
            progress_color=ACCENT,
        )
        self._game_progress.grid(row=3, column=0, columnspan=2, sticky="ew", padx=18, pady=(8, 4))
        self._game_progress.set(0)
        self._game_feedback_label = ctk.CTkLabel(
            game_card,
            text="Commencez un défi",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=MUTED,
        )
        self._game_feedback_label.grid(row=4, column=0, columnspan=2, sticky="w", padx=18)
        self._game_deadline_label = ctk.CTkLabel(
            game_card,
            text="",
            font=ctk.CTkFont(size=12),
            text_color=MUTED,
        )
        self._game_deadline_label.grid(row=5, column=0, columnspan=2, sticky="w", padx=18)
        self._difficulty_menu = ctk.CTkOptionMenu(
            game_card,
            values=["Découverte", "Normal", "Expert"],
            command=self._difficulty_changed,
        )
        self._difficulty_menu.grid(row=6, column=0, sticky="ew", padx=(18, 6), pady=(10, 14))
        self._start_game_button = ctk.CTkButton(
            game_card,
            text="Commencer",
            command=self.start_game,
            fg_color=ACCENT,
        )
        self._start_game_button.grid(row=6, column=1, sticky="ew", padx=(6, 18), pady=(10, 14))
        self._reset_game_button = ctk.CTkButton(
            game_card,
            text="Recommencer",
            command=self.reset_game,
            fg_color=PANEL_ALT,
            hover_color="#303442",
            text_color=TEXT,
        )
        self._reset_game_button.grid(row=7, column=0, columnspan=2, sticky="ew", padx=18, pady=(0, 14))

    def start_camera(self) -> None:
        """Démarre le worker : la webcam ne s'ouvre qu'après cette action explicite."""
        # Après fermeture, aucun nouveau démarrage n'est autorisé.
        if self._closed:
            return
        # Si le worker tourne déjà, on ne crée pas un second traitement.
        if self._worker is not None and self._worker.is_alive():
            return

        # Event permet d'envoyer une demande d'arrêt propre au worker.
        self._stop_event = threading.Event()
        self._set_status("Connexion à la webcam…")
        if self._ui_enabled:
            # Pendant le démarrage, le bouton Démarrer est désactivé.
            self._start_button.configure(state="disabled")
            self._stop_button.configure(state="normal")

        # Thread exécute _process_camera indépendamment du reste de l'interface.
        self._worker = threading.Thread(
            target=self._process_camera,
            args=(self._stop_event,),
            name="finger-counter-camera",
            daemon=True,
        )
        self._worker.start()
        # root.after planifie les mises à jour périodiques des widgets Tk.
        self._schedule_poll()

    def stop_camera(self) -> None:
        """Demande un arrêt propre sans bloquer la boucle d'événements de l'interface."""
        if self._stop_event is not None:
            # set déclenche l'arrêt lorsqu'il est lu dans la boucle du worker.
            self._stop_event.set()

        if self._worker is None or not self._worker.is_alive():
            self._set_status("Caméra arrêtée.")
            if self._ui_enabled:
                self._start_button.configure(state="normal")
                self._stop_button.configure(state="disabled")
            return

        self._set_status("Arrêt de la caméra en cours…")
        self._schedule_poll()

    def on_close(self) -> None:
        """Arrête le traitement, annule le polling et ferme la fenêtre principale."""
        if self._closed:
            return
        # L'application ne traite plus les mises à jour après cette fermeture.
        self._closed = True
        if self._stop_event is not None:
            self._stop_event.set()
        # Si une lecture OpenCV reste bloquée, release coupe aussi la caméra directement.
        with self._lock:
            camera = self._camera
        if camera is not None:
            try:
                camera.release()
            except cv2.error:
                pass
        if self._worker is not None:
            # join attend la fin du worker pendant au plus le délai configuré.
            self._worker.join(timeout=WORKER_JOIN_TIMEOUT_SECONDS)
        if self._after_id is not None:
            # after_cancel annule la prochaine mise à jour déjà programmée.
            self.root.after_cancel(self._after_id)
            self._after_id = None
        self.root.destroy()

    def _schedule_poll(self) -> None:
        # On évite de programmer deux boucles de mise à jour simultanément.
        if self._closed or self._after_id is not None:
            return
        self._after_id = self.root.after(POLL_INTERVAL_MS, self._poll_updates)

    def _poll_updates(self) -> None:
        # Il n'existe plus aucune mise à jour programmée au début de cette exécution.
        self._after_id = None
        if self._closed:
            return

        # On prend une copie rapide du snapshot et de l'état sous le verrou.
        with self._lock:
            snapshot = self._latest_snapshot
            status = self._status

        if self._ui_enabled:
            self._render_status(status)
            self._render_game_snapshot(self.game_snapshot)
            if snapshot is not None and snapshot is not self._last_rendered_snapshot:
                self._last_rendered_snapshot = snapshot
                if snapshot.frame is not None and snapshot.result is not None:
                    self._render_snapshot(snapshot)

        if self._worker is not None and not self._worker.is_alive():
            self._worker = None
            if self._ui_enabled:
                self._start_button.configure(state="normal")
                self._stop_button.configure(state="disabled")
        elif self._worker is not None:
            self._schedule_poll()

    def _render_status(self, status: str) -> None:
        if status.startswith("Erreur") or status.startswith("Impossible"):
            color = ERROR
        elif status.startswith("Caméra connectée"):
            color = SUCCESS
        else:
            color = MUTED
        self._status_label.configure(text=f"●  {status}", text_color=color)

    def _render_game_snapshot(self, snapshot: GameSnapshot) -> None:
        """Affiche la cible, le nombre détecté, le score et la stabilité du défi."""
        if not self._ui_enabled:
            return
        self._game_target_label.configure(text=f"Montrez {snapshot.target} doigts")
        self._game_detected_label.configure(text=f"Détecté : {snapshot.detected_count}")
        self._game_score_label.configure(
            text=f"Score : {snapshot.score} · Réussites : {snapshot.successful_attempts}"
        )
        self._game_progress.set(snapshot.stable_ratio)
        if snapshot.deadline_remaining is None:
            self._game_deadline_label.configure(text="")
        else:
            self._game_deadline_label.configure(
                text=f"Temps restant : {max(0.0, snapshot.deadline_remaining):.1f} s"
            )
        if snapshot.status == GameStatus.VALIDATED:
            self._game_feedback_label.configure(text="Bravo !", text_color=SUCCESS)
        elif snapshot.status == GameStatus.IN_PROGRESS:
            if snapshot.stable_ratio >= 0.75:
                feedback = "Compte stable…"
            elif snapshot.detected_count == snapshot.target:
                feedback = "Gardez la position"
            else:
                feedback = "Essayez encore"
            self._game_feedback_label.configure(text=feedback, text_color=MUTED)
        elif snapshot.status == GameStatus.READY:
            self._game_feedback_label.configure(text="À vous de jouer", text_color=MUTED)
        else:
            self._game_feedback_label.configure(text="Commencez un défi", text_color=MUTED)

    def _render_snapshot(self, snapshot: _FrameSnapshot) -> None:
        if snapshot.frame is None or snapshot.result is None:
            return
        image_rgb = cv2.cvtColor(snapshot.frame, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(image_rgb)
        available_width = max(self._video_label.winfo_width() - 24, 320)
        available_height = max(self._video_label.winfo_height() - 24, 240)
        display_width = min(available_width, round(available_height * VIDEO_ASPECT_RATIO))
        display_height = round(display_width / VIDEO_ASPECT_RATIO)
        image = image.resize((display_width, display_height), Image.Resampling.LANCZOS)
        self._video_image = ctk.CTkImage(
            light_image=image,
            dark_image=image,
            size=(display_width, display_height),
        )
        self._video_label.configure(image=self._video_image, text="")

        result = snapshot.result
        self._total_label.configure(text=str(result.total_fingers))
        noun = "main détectée" if result.hand_count == 1 else "mains détectées"
        self._hands_count_label.configure(text=f"{result.hand_count} {noun}")
        self._fps_label.configure(text=f"Traitement : {snapshot.fps:.1f} FPS")

        active_names = {
            name
            for hand in result.hands
            for name in hand.fingers.raised_names
        }
        name_by_key = dict((key, name) for name, key in FINGER_LABELS)
        for key, indicator in self._finger_indicators.items():
            name = name_by_key[key]
            active = name in active_names
            indicator.configure(
                text=f"{'●' if active else '○'}  {name}",
                text_color=SUCCESS if active else MUTED,
                fg_color="#20322f" if active else PANEL_ALT,
            )

        if not result.hands:
            details = "Aucune main détectée"
        else:
            details = "\n".join(
                f"Main {self._hand_label(hand.handedness, index)} · {hand.fingers.count}/5 · "
                f"{', '.join(hand.fingers.raised_names) or 'aucun doigt levé'}"
                for index, hand in enumerate(result.hands)
            )
        self._hand_details_label.configure(text=details)

    @staticmethod
    def _hand_label(handedness: str | None, index: int) -> str:
        labels = {"left": "gauche", "right": "droite"}
        return labels.get(handedness, str(index + 1))

    def _process_camera(self, stop_event: threading.Event) -> None:
        # Ces variables restent disponibles ici pour fermer proprement les ressources.
        camera: Camera | None = None
        detector: HandDetector | None = None
        status = "Caméra arrêtée."
        try:
            # La fabrique crée une caméra OpenCV réelle ou une fausse caméra dans les tests.
            camera = self._camera_factory()
            with self._lock:
                self._camera = camera
            if not camera.open():
                status = "Erreur : impossible d’ouvrir la webcam."
                with self._game_lock:
                    failed_snapshot = self._game_engine.reset()
                self._update_game(failed_snapshot)
                return

            # Le détecteur charge le modèle MediaPipe et l'analyseur stabilise les gestes.
            detector = self._detector_factory()
            analyzer = GestureAnalyzer()
            self._set_status("Caméra connectée")
            # perf_counter donne une horloge précise pour mesurer le temps entre deux images.
            previous_frame_time = time.perf_counter()
            fps = 0.0
            last_timestamp_ms = -1

            # La boucle continue jusqu'à ce que stop_event reçoit l'ordre d'arrêt.
            while not stop_event.is_set():
                success, frame = camera.read()
                if not success or frame is None:
                    if stop_event.is_set():
                        status = "Caméra arrêtée."
                    else:
                        status = "Erreur : impossible de lire une image de la webcam."
                    break

                current_time = time.perf_counter()
                elapsed = current_time - previous_frame_time
                previous_frame_time = current_time
                if elapsed > 0:
                    # Une moyenne pondérée évite que les FPS oscillent violemment.
                    instantaneous_fps = 1.0 / elapsed
                    fps = instantaneous_fps if fps == 0 else fps * 0.8 + instantaneous_fps * 0.2

                # Le timestamp doit être strictement croissant pour MediaPipe.
                timestamp_ms = max(time.monotonic_ns() // 1_000_000, last_timestamp_ms + 1)
                last_timestamp_ms = timestamp_ms
                # La détection trouve les mains dans cette image.
                observations = detector.detect(frame, timestamp_ms)
                # L'analyseur compte les doigts et stabilise les résultats.
                result = analyzer.update(observations, time.monotonic())
                # Le moteur reçoit les totaux uniquement si un défi est actif.
                if self.game_snapshot.status != GameStatus.INACTIVE:
                    with self._game_lock:
                        game_snapshot = self._game_engine.update(
                            result.total_fingers,
                            result.hand_count,
                            elapsed,
                        )
                    self._update_game(game_snapshot)
                # Le visualiseur dessine le squelette sur une copie de l'image.
                annotated = draw_results(frame, observations, result, fps)
                # publish rend cette nouvelle image disponible au thread principal.
                self._publish_snapshot(
                    _FrameSnapshot(annotated, result, fps, "Caméra connectée")
                )
        except (OSError, RuntimeError, ValueError, cv2.error) as error:
            status = f"Erreur : {error}"
        finally:
            try:
                if detector is not None:
                    # close libère les ressources internes du modèle MediaPipe.
                    detector.close()
            except (OSError, RuntimeError) as error:
                status = f"Erreur lors de la fermeture du détecteur : {error}"
            finally:
                try:
                    if camera is not None:
                        # release rend la webcam disponible aux autres applications.
                        camera.release()
                except cv2.error as error:
                    status = f"Erreur lors de la libération de la webcam : {error}"
                finally:
                    with self._lock:
                        if self._camera is camera:
                            self._camera = None
            # Enfin, l'état final est publié pour la mise à jour de l'interface.
            self._set_status(status)

    def _publish_snapshot(self, snapshot: _FrameSnapshot) -> None:
        # Le verrou empêche la boucle Tk et le worker de modifier les données ensemble.
        with self._lock:
            self._latest_snapshot = snapshot
            self._status = snapshot.status
