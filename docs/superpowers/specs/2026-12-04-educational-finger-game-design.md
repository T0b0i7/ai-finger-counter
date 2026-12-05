# Mode jeu éducatif - Finger Challenge

## Intent

Transformer AI Finger Counter en un exercice interactif pour apprendre les
nombres avec les doigts. L'application continue de fonctionner entièrement
hors ligne, sans enregistrer les images de la webcam.

## Goals

- Demander à l'utilisateur de représenter un nombre entre 0 et 10 avec une
  ou deux mains.
- Valider automatiquement une réponse lorsque le nombre détecté reste égal
  au nombre demandé pendant une courte période.
- Afficher le score, le nombre d'essais réussis et la difficulté actuelle.
- Fournir un retour clair pour les réussites, les erreurs et les nombres
  attendus.
- Conserver le mode compteur actuel comme mode alternatif.
- Garder l'interface adaptable aux petits écrans et suffisamment explicite
  pour un débutant.

## Non-goals

- Ajouter une reconnaissance vocale, des comptes utilisateurs ou une base de
  données.
- Ajouter un classement en ligne ou enregistrer les performances sur disque.
- Multiplier les types de gestes comme les lettres ou les signes personnalisés.
- Garantir le comptage de plus de dix doigts avec une seule personne.
- Envoyer des vidéos ou des résultats vers un serveur externe.

## Constraints

- Réutiliser l'architecture existante : la caméra et MediaPipe restent dans le
  worker, tandis que les widgets Tk sont mis à jour sur le thread principal.
- Réutiliser `FrameResult.total_fingers` pour valider la réponse.
- Reposer sur le vote majoritaire existant afin de réduire les faux succès.
- Utiliser uniquement les dépendances déjà présentes dans le projet.
- Rendre les valeurs temporaires de jeu testables sans webcam.
- Préserver les fonctionnalités actuelles de démarrage, d'arrêt et de fermeture.

## Approaches

1. **Défi automatique périodique (selected).** Une cible est choisie au hasard,
   puis la réponse est validée automatiquement après stabilité. Le défi suivant
   apparaît après une courte confirmation ou un bouton "Suivant". Cette option
   est claire, rapide à apprendre et facile à tester.
2. **Chronomètre libre.** L'utilisateur doit obtenir le maximum de succès dans
   une durée limitée. Elle est plus compétitive, mais demande une gestion plus
   complexe du temps, des pauses et des scores.
3. **Mode jeu uniquement avec une main.** Les nombres seraient limités à 0-5,
   ce qui simplifie la détection mais abandonne une grande partie de la valeur
   pédagogique des deux mains.

The selected approach is the first option, with a target 0-10 and automatic
validation followed by a short success message.

## Game rules

The game has a simple state machine:

```text
INACTIF -> PRET -> EN_COURS -> VALIDE -> PRET
```

- `INACTIF`: aucune partie démarrée.
- `PRET`: une cible est choisie mais aucune caméra n'est active.
- `EN_COURS`: l'utilisateur lève les doigts ; le compteur est analysé.
- `VALIDE`: le nombre stable correspond à la cible.
- `PRET`: la cible suivante est proposée après le délai de confirmation.

A target counts as correct only when:

1. `FrameResult.total_fingers` equals the target.
2. The same result remains stable for at least 1.2 seconds.
3. No hand disappears during this confirmation window.

If the first stable result is incorrect, the application keeps the challenge
active and updates an "essaye encore" hint without incrementing the score.

## Difficulty levels

The MVP defines three named levels:

- **Découverte**: targets 0-5, 1.8 seconds of confirmation.
- **Normal**: targets 0-10, 1.2 seconds of confirmation.
- **Expert**: targets 0-10, 0.8 seconds of confirmation and a 10-second
  deadline per challenge.

The difficulty selector is a build-time UI choice for the MVP. A separate
configuration menu is not required.

## UI

The existing window keeps the webcam preview and current finger indicators.
A challenge card is added below or beside the counter and contains:

- a target number;
- the text "Montrez X doigts";
- the current detected number;
- a progress bar for the 1.2-second confirmation;
- score, successful attempts and remaining time if applicable;
- a button to start or reset the challenge;
- visible feedback: "Correct !", "Essayez encore" or "À vous de jouer".

The dark visual style, accent color and status handling remain consistent with
the current application. Success and error states use the existing green/red
palette.

## Implementation modules

- `src/game_engine.py`: target selection, challenge state, stable count,
  confirmation timer and score. This module must not import Tkinter or OpenCV
  so it can be tested as pure Python.
- `src/app.py`: starts and stops the game, forwards each `FrameResult` to the
  engine, and updates the challenge widgets.
- `tests/test_game_engine.py`: target boundaries, stable success, incorrect
  answers, reset behavior and difficulty values.
- `tests/test_app_lifecycle.py`: game start/stop integration and UI callbacks
  when the camera cannot open or stops.
- `README.md`: explain how to launch and use the challenge mode.

## Data model

The pure game engine owns the following values:

- `target: int`;
- `detected_count: int`;
- `score: int`;
- `successful_attempts: int`;
- `attempt_count: int`;
- `status: GameStatus`;
- `stable_count_seconds: float`;
- `deadline_remaining_seconds: float | None`.

The engine exposes methods similar to:

- `start()`;
- `reset()`;
- `set_difficulty(difficulty)`;
- `next_target()`;
- `update(detected_count, hand_count, elapsed_seconds)`;
- `snapshot()`.

Exact names remain an implementation choice, but the module must stay free of
UI and webcam dependencies.

## Validation

- Unit tests for all target limits: 0, 5 and 10.
- Unit tests for stable and unstable counts.
- Unit tests for repeated incorrect answers.
- Unit tests for disappearing hands during confirmation.
- Unit tests for reset and next-target behavior.
- Unit tests for each difficulty level.
- Existing 46 tests must remain passing.
- A manual Windows webcam test must verify that a target is accepted only after
  a stable count and that restarting or closing the app releases the camera.

## Builder decisions left open

- The exact animation and text position inside the existing CustomTkinter layout.
- The random generator method and whether a target is allowed to repeat.
- The delay between a success and the next target.
- The labels and colors for intermediate progress.

These details must preserve the selected rules and must not change the existing
camera/privacy behavior.
