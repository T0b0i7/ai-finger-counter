# AI Finger Counter

## Démonstration vidéo

<video controls width="720">
  <source src="https://github.com/T0b0i7/ai-finger-counter/releases/download/v1.0.0/video%20demo.mp4" type="video/mp4">
  Votre navigateur ne prend pas en charge la lecture vidéo.
</video>

[Télécharger la vidéo MP4](https://github.com/T0b0i7/ai-finger-counter/releases/download/v1.0.0/video%20demo.mp4).

## Guide débutant : comprendre le projet

Ce README explique le projet dans un ordre simple. Les termes techniques sont
définis au premier usage afin qu'un débutant puisse suivre le code.

- **Application** : programme Python qui affiche une fenêtre sur l'écran.
- **Webcam** : caméra reliée à l'ordinateur et utilisée pour obtenir une image.
- **Image** : tableau NumPy contenant les couleurs de chaque pixel.
- **Pixel** : plus petit point coloré d'une image.
- **Frame** : une seule image prise par la webcam à un instant précis.
- **Thread** : portion du programme qui travaille indépendamment des autres.
- **Worker** : thread chargé de lire la caméra et d'analyser les images.
- **MediaPipe** : bibliothèque Google qui trouve vingt et un points sur une main.
- **Landmark** : point repère, comme le bout du pouce ou le poignet.
- **Latéralité** : indique si MediaPipe pense avoir détecté une main gauche ou droite.
- **FPS** : nombre d'images traitées par seconde.
- **Dataclass** : classe courte servant surtout à conserver plusieurs valeurs ensemble.
- **Tuple** : liste dont les valeurs ne sont pas modifiées après sa création.
- **Annotation de type** : indication comme `int` ou `bool` qui décrit une valeur.

### Comment l'application fonctionne

1. `main.py` démarre CustomTkinter et crée la fenêtre principale.
2. `src/app.py` affiche les boutons et prépare l'interface.
3. Quand l'utilisateur clique sur **Démarrer**, `start_camera()` crée un worker.
4. Le worker ouvre la webcam grâce à `src/camera.py`.
5. Chaque image est convertie de BGR vers RGB dans `src/hand_detector.py`.
6. MediaPipe retrouve jusqu'à deux mains et vingt et un points par main.
7. `src/finger_counter.py` calcule si chaque doigt semble levé ou plié.
8. `src/gesture_analyzer.py` mémorise les dernières décisions pour éviter les tremblements.
9. `src/visualizer.py` dessine le squelette et les textes sur une copie de l'image.
10. Le thread principal utilise `root.after()` pour actualiser uniquement les widgets Tkinter.

Les deux règles importantes sont :

- les accès à Tkinter restent dans le thread principal ;
- la lecture vidéo reste dans le thread worker pour ne pas bloquer les boutons.

### Où modifier quoi

- Pour changer les couleurs ou les textes de la fenêtre : `src/app.py`.
- Pour changer l'identification de la webcam : `src/camera.py`.
- Pour changer le modèle ou les options MediaPipe : `src/hand_detector.py`.
- Pour changer les seuils des doigts : `src/finger_counter.py`.
- Pour changer la stabilisation sur plusieurs images : `src/gesture_analyzer.py`.
- Pour changer les lignes, cercles ou textes dessinés : `src/visualizer.py`.
- Pour lancer l'application : `main.py`.

### Structure simple d'une détection

```text
Webcam
  -> frame OpenCV
  -> conversion BGR vers RGB
  -> modèle MediaPipe
  -> 21 Landmark par main
  -> FingerStates avec cinq booléens
  -> stabilisation par vote majoritaire
  -> affichage dans la fenêtre
```

Application de bureau qui détecte les mains par webcam et estime en temps réel
quels doigts sont levés. OpenCV, le modèle MediaPipe et l'interface tournent
localement : aucune image n'est envoyée ou enregistrée. La caméra est ouverte
uniquement après un clic sur **Démarrer**.

> **État de validation :** les 71 tests passent et l'exécutable Windows a démarré.
> Sa caméra a fourni une image visible et le traitement affichait environ 25 FPS.
> Aucune main n'étant visible dans le cadre pendant ce contrôle, le comptage réel
> de doigts reste à vérifier avec une main présentée à la caméra.

## Architecture

```text
                  ┌─────────────────────────────┐
                  │ Fenêtre CustomTkinter       │
                  │ compteur, état, commandes   │
                  └──────────────▲──────────────┘
                                 │ dernière image/résultat
                          root.after (UI)
                                 │
Caméra ──► OpenCV ──► MediaPipe Tasks ──► géométrie des doigts
  │          BGR       21 points/main       angles + projections
  │                                         │
  └────────────── thread de traitement ─────┴──► vote temporel
                                                   fenêtre de 5 images
```

Le thread de travail lit une image, détecte au plus deux mains, compte et
stabilise les doigts, puis remplace un unique instantané partagé avec l'interface.
La file d'images ne peut donc pas s'accumuler et afficher une vidéo en retard.
Les widgets Tk sont mis à jour exclusivement par le thread principal.

```text
frame BGR ──► RGB ──► MediaPipe ──► landmarks + côté de la main
     ──► 5 états de doigts/main ──► vote temporel ──► dessin + UI
```

## Structure des fichiers

| Fichier | Responsabilité |
|---|---|
| `main.py` | Point d'entrée graphique et commande facultative de vérification de caméra. |
| `src/__init__.py` | Déclare `src` comme paquet Python. |
| `src/camera.py` | Ouverture différée, lecture et libération de la webcam OpenCV. |
| `src/hand_detector.py` | Chargement local du modèle MediaPipe, conversion BGR/RGB et adaptation des résultats en objets typés. |
| `src/finger_counter.py` | Calcul géométrique pur des cinq doigts, sans accès caméra ou interface. |
| `src/gesture_analyzer.py` | Résultats par main, total, vote temporel et expiration des anciennes pistes. |
| `src/visualizer.py` | Dessin OpenCV du squelette, des noms, du total et des FPS sur une copie de l'image. |
| `src/game_engine.py` | Logique pure du défi éducatif : cible, difficulté, stabilité, score et succès. |
| `src/app.py` | Interface sombre, commandes, thread caméra et arrêt propre de l'application. |
| `tests/test_camera.py` | Tests du cycle de vie de la caméra avec capture simulée. |
| `tests/test_hand_detector.py` | Tests de conversion MediaPipe simulée, erreurs de modèle, timestamps et points invalides. |
| `tests/test_finger_counter.py` | Tests géométriques synthétiques pour 0–5 doigts, mains gauche/droite et poses inclinées. |
| `tests/test_gesture_analyzer.py` | Tests des totaux, fenêtres majoritaires, pertes de main et latéralités ambiguës. |
| `tests/test_visualizer.py` | Tests du dessin sur des images synthétiques, sans fenêtre graphique. |
| `tests/test_app_lifecycle.py` | Tests avec fausses caméra et fenêtre pour le démarrage, l'arrêt et les erreurs. |
| `tests/test_game_engine.py` | Tests des objectifs, validations stables, scores, difficultés et délais du jeu. |
| `requirements.txt` | Versions validées des dépendances de l'application. |
| `requirements-dev.txt` | Dépendances applicatives et pytest pour les tests. |
| `requirements-build.txt` | Dépendance PyInstaller réservée à la création de l'exécutable Windows. |
| `ai_finger_counter.spec` | Configuration PyInstaller pour le paquet Windows en dossier. |
| `scripts/build_windows.ps1` | Construit l'exécutable et le ZIP distribuable sous Windows. |
| `LICENSE` | Licence MIT du code original du projet. |
| `THIRD_PARTY_NOTICES.txt` | Provenance et licence du modèle MediaPipe inclus. |
| `LICENSES/Apache-2.0.txt` | Texte complet de la licence du modèle redistribué. |
| `models/hand_landmarker.task` | Modèle préentraîné téléchargé localement (ignoré par Git, 7,8 Mo). |
| `.gitignore` | Ignore l'environnement Python, les caches et le binaire du modèle. |

### Objets et fonctions

- **`Camera`** (`src/camera.py`) : `open()` tente d'ouvrir l'index caméra choisi
  (0 par défaut) ; `read()` retourne `(succès, image BGR ou None)` ;
  `release()` libère la ressource et peut être rappelée. Sous Windows, DirectShow
  est utilisé pour fiabiliser la lecture des trames. Le gestionnaire de contexte
  ouvre la caméra et la libère à la sortie.
- **`Landmark` et `HandObservation`** (`src/hand_detector.py`) : un point
  flottant `(x, y, z)` et une main de 21 points, avec latéralité, confiance et
  dimensions de l'image. `HandDetector.detect(image, timestamp_ms)` renvoie
  zéro, une ou deux observations ; les timestamps vidéo doivent augmenter.
  `close()` ferme le modèle MediaPipe.
- **`FingerStates`** (`src/finger_counter.py`) : cinq booléens dans l'ordre
  pouce, index, majeur, annulaire, auriculaire ; `count`, `raised_names` et
  `as_tuple()` exposent le total et les doigts actifs.
  `classify_fingers(landmarks, handedness, image_size)` valide et classe les
  21 coordonnées.
- **`HandResult` et `FrameResult`** (`src/gesture_analyzer.py`) : résultat
  stabilisé par main et total de la trame. `GestureAnalyzer.update(observations,
  now)` met à jour les pistes ; `reset()` vide leur historique.
- **`draw_results(frame_bgr, observations, result, fps)`** (`src/visualizer.py`)
  rend une copie annotée de l'image, sans modifier l'originale.
- **`FingerCounterApp`** (`src/app.py`) : `start_camera()` lance le worker
  seulement à la demande ; `stop_camera()` demande un arrêt sans bloquer la
  fenêtre ; `on_close()` arrête le travail, annule la mise à jour programmée et
  ferme l'application. Le traitement vidéo est isolé de Tkinter.
- **`GameEngine`** (`src/game_engine.py`) : `start()` choisit une cible,
  `update(detected_count, hand_count, elapsed_seconds)` mesure la stabilité,
  `reset()` remet la partie à zéro et `set_difficulty()` applique les règles
  Découverte, Normal ou Expert. Ce moteur ne connaît ni la caméra ni Tkinter.
- **`main()`** (`main.py`) démarre la fenêtre. `run_camera_preview()` offre un
  contrôle minimal de webcam via `--camera-check`.

## Comment MediaPipe trouve les 21 points

Le fichier `.task` regroupe deux modèles préentraînés :

1. Le détecteur de paume repère une région de main dans l'image.
2. Le modèle de landmarks examine cette région et prédit 21 points.
3. En mode `VIDEO`, MediaPipe suit la main d'une image à l'autre et ne relance
   la détection de paume que si le suivi échoue. Le timestamp monotone identifie
   l'ordre des images.

Coordonnées de l'image : `x` et `y` sont normalisés séparément entre 0 et 1 par
la largeur et la hauteur. `z` donne la profondeur relative (poignet comme
origine), pas une distance calibrée à la caméra. Le modèle renvoie aussi une
latéralité gauche/droite et un score de confiance. La latéralité désigne la main
du sujet ; elle peut être inversée si l'image passée au modèle est miroir.

| Index | Point | Index | Point |
|---:|---|---:|---|
| 0 | Poignet | 11 | Articulation distale du majeur (DIP) |
| 1 | CMC du pouce | 12 | Bout du majeur |
| 2 | MCP du pouce | 13 | MCP de l'annulaire |
| 3 | IP du pouce | 14 | PIP de l'annulaire |
| 4 | Bout du pouce | 15 | DIP de l'annulaire |
| 5 | MCP de l'index | 16 | Bout de l'annulaire |
| 6 | PIP de l'index | 17 | MCP de l'auriculaire |
| 7 | DIP de l'index | 18 | PIP de l'auriculaire |
| 8 | Bout de l'index | 19 | DIP de l'auriculaire |
| 9 | MCP du majeur | 20 | Bout de l'auriculaire |
| 10 | PIP du majeur | | |

`MCP` = articulation à la paume, `PIP` = articulation médiane, `DIP` = distale,
`IP` = articulation interphalangienne du pouce, `CMC` = base du pouce.

```text
                 8  12  16  20   ← bouts des doigts
                 |   |   |   |
                 7  11  15  19
                 |   |   |   |
                 6  10  14  18
                 |   |   |   |
                 5   9  13  17   ← MCP, ligne de la paume
                  \  |  |  /
                     0             ← poignet
      pouce : 1 ─ 2 ─ 3 ─ 4
```

## Pourquoi la géométrie compte

Une simple comparaison « bout du doigt plus haut que l'articulation » échoue
lorsque la main pivote ou que la paume est tournée. Le compteur combine donc
l'angle des articulations avec la projection de la chaîne du doigt dans sa
propre direction.

Pour un doigt (MCP, PIP, DIP, bout), on calcule notamment l'angle au PIP :

```text
             (A - B) · (C - B)
θ(B) = arccos ───────────────────────────
          ||A - B|| × ||C - B||
```

où `A`, `B`, `C` sont les articulations successives. Le cosinus est limité à
`[-1, 1]` avant `arccos` pour éviter les erreurs d'arrondi ; un vecteur de
longueur nulle ne produit pas un doigt levé.

Les coordonnées sont corrigées du rapport largeur/hauteur avant le calcul :

```text
P' = (x × largeur / hauteur, y, z × largeur / hauteur)
axe = PIP' - MCP'
extension = ((bout' - MCP') · axe) / (axe · axe)
```

Un doigt est classé étendu si ses angles PIP et DIP dépassent le seuil de
150° et si sa projection le long de l'axe dépasse 1,5 longueur MCP–PIP.
Ces seuils sont des heuristiques explicites, pas un modèle statistique.

Le pouce a une direction latérale différente. Son angle au MCP doit dépasser
145° et son bout doit s'écarter latéralement du centre de la paume d'au moins
25 % de la largeur index–auriculaire. Si le vecteur latéral dégénère, la
latéralité gauche/droite fournit une direction de secours ; si elle est
inconnue, le pouce est déclaré replié plutôt que deviné.

Enfin, chaque main reconnue est lissée indépendamment par un vote majoritaire
sur cinq images. En cas d'égalité, l'observation la plus récente l'emporte.
Une latéralité inconnue ou dupliquée n'est pas fusionnée dans une piste
existante. Une piste connue expire après 0,5 seconde sans observation ; l'écran
n'affiche cependant que les mains détectées dans l'image actuelle.

**Limites :** la géométrie peut se tromper si les doigts se chevauchent, si la
main est très inclinée dans l'espace, partiellement hors champ, masquée ou trop
petite. Éclairage et flou de mouvement affectent d'abord les landmarks
MediaPipe ; des caméras et processeurs différents changent aussi le FPS.
Les seuils sont faciles à étudier et ajuster, mais ne garantissent pas la
précision d'un classificateur entraîné sur des images représentatives.

## Installation (Windows / PowerShell)

Python 3.11 ou plus récent est recommandé. La validation faite dans ce projet
utilise Python 3.14.6 ; le choix NumPy 2.3.4 conserve aussi une distribution
Python 3.11. Si le lanceur `py` n'est pas installé, remplacez `py -3.11` par
`python` pour employer votre version courante.

```powershell
cd "C:\Users\Eucher O. ABATTI\Music\Projets Externes\AI FINGER COUNTER"
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

Télécharger une seule fois le modèle Hand Landmarker indiqué par la
documentation MediaPipe (environ 7,8 Mo) :

```powershell
New-Item -ItemType Directory -Force models | Out-Null
curl.exe -L --fail -o models\hand_landmarker.task `
  "https://huggingface.co/litert-community/MediaPipe-HandLandmarker-Full/resolve/main/hand_landmarker.task"
```

Le fichier doit exister à `models\hand_landmarker.task`. Après installation des
paquets et téléchargement du modèle, l'application n'a pas besoin d'Internet
pour tourner. Le premier lancement de `pip` et le téléchargement du modèle,
eux, requièrent un accès réseau.

Le modèle local fourni pendant la réalisation correspond au modèle décrit dans
la documentation, de somme SHA-256
`fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1`.
Le dépôt du modèle indique la licence Apache 2.0 ; si vous redistribuez ce
binaire, conservez également les conditions et notices de licence applicables.

## Exécution et vérification

```powershell
# Lancer la fenêtre : la webcam n'est pas ouverte avant le clic sur Démarrer.
python main.py

# Test facultatif de la caméra avant de lancer l'interface ; q ferme l'aperçu.
python main.py --camera-check

# Exécuter tous les tests sans webcam physique et sans téléchargement du modèle.
python -m pytest -q

# Vérifier la syntaxe des modules.
python -m compileall src main.py
```

Dans l'application, appuyez sur **Démarrer** pour autoriser l'accès caméra, puis
sur **Arrêter** ou fermez la fenêtre pour libérer les ressources. Le compteur
affiche les doigts totaux (0–10), les états individuels, chaque main et les FPS.
La cible de conception est environ 20 FPS à 640×480 ; vérifiez-la sur votre
ordinateur. La caméra utilisée, sa résolution réelle et l'éclairage influencent
le résultat.

## Exécutable Windows

Le paquet Windows 64 bits est un dossier autonome : Python n'est pas nécessaire
sur l'ordinateur qui l'utilise. Téléchargez `AI_Finger_Counter_Windows.zip`
depuis la section **Releases** du dépôt GitHub, extrayez tout le ZIP, puis
lancez `AI Finger Counter.exe` dans le dossier extrait. Gardez les fichiers
extraits ensemble ; ne déplacez pas l'exécutable seul. Si Windows le demande,
autorisez l'accès à la caméra dans **Paramètres > Confidentialité et sécurité >
Caméra** pour les applications de bureau.

Pour générer le paquet depuis une copie du projet, utilisez Windows x64 et
Python 3.11 ou plus récent. Le modèle `models\hand_landmarker.task` doit avoir
été téléchargé suivant la section Installation ci-dessus. Depuis la racine du
projet :

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -r requirements-build.txt
.\scripts\build_windows.ps1
```

Le dossier exécutable est créé dans `dist\AI Finger Counter\` et l'archive
distribuable dans `dist\AI_Finger_Counter_Windows.zip`. Le script de build doit
être exécuté sur Windows ; PyInstaller ne produit pas cet exécutable Windows
depuis un autre système.

Pour publier le paquet, le propriétaire du dépôt peut ouvrir **Releases** sur
GitHub, créer une release avec un tag de version, joindre
`dist\AI_Finger_Counter_Windows.zip`, puis publier la release. Il n'est pas
nécessaire de publier les dossiers `build\` ou `dist\` dans le dépôt source.

### Mode jeu éducatif

Dans la carte **DÉFI DES DOIGTS** :

1. Choisissez **Découverte**, **Normal** ou **Expert**.
2. Cliquez sur **Commencer** pour démarrer la partie et la caméra.
3. Levez exactement le nombre de doigts indiqué.
4. Gardez la position jusqu'à la barre de validation :
   - Découverte : objectifs de 0 à 5, validation après 1,8 seconde ;
   - Normal : objectifs de 0 à 10, validation après 1,2 seconde ;
   - Expert : objectifs de 0 à 10, validation après 0,8 seconde et limite de
     10 secondes par objectif.
5. Une réussite ajoute 10 points, puis un nouvel objectif apparaît.

**Recommencer** remet le score à zéro sans fermer la webcam. **Arrêter** ferme
uniquement la caméra : le défi peut ensuite être relancé avec **Commencer**.

## Tests et essais pratiques

Les tests automatisés fabriquent des landmarks synthétiques ou remplacent la
frontière caméra/MediaPipe. Ils couvrent :

- poing fermé, chaque doigt seul, 2/3/4 doigts, combinaison index + auriculaire,
  paume ouverte ;
- mains gauche et droite, rotation dans l'image et vecteurs dégénérés ;
- deux mains (par exemple 2 + 3 = 5), vote majoritaire, disparition temporaire
  ou durable et latéralité inconnue ;
- échec de caméra/modèle, fermeture, conversion des landmarks et rendu sans
  interface graphique.

Essais manuels recommandés avec la webcam : répéter chaque pose de 0 à 5 doigts,
incliner et tourner la main, présenter les deux mains, éloigner la main,
réduire l'éclairage et tester un mouvement rapide. Répéter ces vérifications
après un changement de résolution ou de caméra.

## Erreurs courantes

| Symptôme | Vérification |
|---|---|
| `Impossible d’ouvrir la webcam` | Vérifiez la permission caméra Windows, l'index vidéo 0 et qu'aucune autre application ne monopolise la webcam ; essayez `--camera-check`. |
| `hand_landmarker.task` introuvable | Téléchargez le fichier dans `models\` depuis la racine du projet. Vérifiez son nom exact et sa taille (environ 7,8 Mo), pas une page HTML enregistrée à sa place. |
| `No module named ...` | Activez `.venv`, puis relancez `python -m pip install -r requirements-dev.txt` avec Python 3.11 ou plus récent. |
| La main n'apparaît pas | Augmentez la lumière, rapprochez la main, gardez les cinq bouts dans le cadre et limitez le flou. |
| Le compte fluctue | Gardez la pose immobile un instant ; le filtre de cinq observations atténue les transitions, mais ne corrige pas une main occultée ou mal détectée. |
| FPS faible | Fermez les applications vidéo concurrentes et vérifiez que la webcam fournit une résolution raisonnable ; cette version ne redimensionne pas encore les images d'entrée. |
| `python` démarre une autre version | Vérifiez `python --version` après activation de l'environnement et sélectionnez Python 3.11+ lors de la création de `.venv`. |

## Confidentialité

- La caméra reste fermée avant le clic sur **Démarrer**.
- Les images restent en mémoire et ne sont ni téléversées, ni enregistrées, ni
  sauvegardées dans un fichier.
- Aucun compte, base de données, télémétrie ou collecte de données personnelles.
- Le modèle `.task` est un fichier applicatif local ; il ne contient pas les
  images de l'utilisateur.

## Licences

Le code original du projet est distribué sous licence MIT (voir `LICENSE`).
Cette licence ne remplace pas celles des dépendances tierces. Le modèle
MediaPipe Hand Landmarker reste sous Apache 2.0 ; sa notice et une copie de la
licence sont fournies dans `THIRD_PARTY_NOTICES.txt` et
`LICENSES/Apache-2.0.txt`.

## Références officielles

- [MediaPipe Hand Landmarker pour Python](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker/python) — modes, image d'entrée, timestamps, résultats et latéralité.
- [Présentation et index des 21 landmarks](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python) — modèles de paume/landmarks, coordonnées et tableau des points.
- [Carte du modèle MediaPipe Hand Landmarker Full](https://huggingface.co/litert-community/MediaPipe-HandLandmarker-Full) — taille, checksum SHA-256, provenance et licence Apache 2.0 ; la carte précise que les poids sont identiques à l'artifact Google amont.
- [CustomTkinter 6.0](https://customtkinter.tomschimansky.com/documentation/) — fenêtre, widgets, apparence et images.
- [Modèle de threads et boucle d'événements Tkinter](https://docs.python.org/3/library/tkinter.html#threading-model) — les gestionnaires d'événements doivent répondre vite ; les tâches longues s'exécutent dans un autre thread.
- [Fonctions de dessin OpenCV](https://docs.opencv.org/4.x/d6/d6e/group__imgproc__draw.html) — primitives de dessin et ordre BGR des canaux couleur.
