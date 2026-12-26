# lp1-pro-desktop

**Unofficial desktop app, command-line tool and Python library for the LaserPecker LP1 / LP1 Pro
laser engraver (Bluetooth LE). Not affiliated with LaserPecker / Hingin.**

**Application PC non officielle, commande en ligne et bibliothèque Python pour le graveur laser
LaserPecker LP1 / LP1 Pro. Sans lien avec LaserPecker / Hingin.**

[English](#english) · [Français](#français) · Full docs / documentation complète :
[English](docs/DOCUMENTATION.en.md) · [Français](docs/DOCUMENTATION.fr.md)

| Dark theme / thème sombre | Light theme / thème clair |
|---|---|
| ![Main window, dark theme](docs/img/ecran-sombre.png) | ![Main window, light theme](docs/img/ecran-clair.png) |

| Brush the missed parts, re-engrave only those / peindre les ratés, ne regraver qu'eux | Rate a test grid, get the right setting / noter une grille, obtenir le bon réglage |
|---|---|
| ![Miss correction](docs/img/correction.png) | ![Calibration](docs/img/calibration.png) |

| Batches in the same place and scale / séries au même endroit, à la même échelle | Outline style: the laser follows the edges / style Contour : le laser suit les bords |
|---|---|
| ![Batch](docs/img/serie.png) | ![Contour style](docs/img/contour.png) |

Every feature explained in pictures / toutes les fonctions expliquées en images :
[English](docs/DOCUMENTATION.en.md#the-features-in-pictures) ·
[Français](docs/DOCUMENTATION.fr.md#les-fonctions-en-images)

---

## English

### Why
The old LaserPecker Android app crashes on recent phones, and the new LaserPecker Design Space app
only accepts the LP1 Pro from firmware 2.7.0, with no way to update an older machine. This project
brings these first-generation engravers back to life from a PC.

### Built with AI, in one evening (then a few days of real use)
To be fully transparent: the first version was made **in one evening and one night (22–23 Dec 2026)**
by an LP1 Pro owner **with the help of an AI** (Claude, by Anthropic), then extended over the next three
days through real use (a batch of engraved knife handles). The AI analysed the crash, read
the official app's decompiled code, decoded Bluetooth captures and wrote the code and docs; the
human led the project, ran every test on the real machine, reported what happened, decided the
features and approved every engraving. It has been **tested on a single LP1 Pro (firmware 200) under
Windows only**. Mistakes were made and fixed along the way; others may remain.

### Feedback very welcome
**All criticism and improvement ideas are welcome**: bugs, failed engravings, other firmwares or
models, feature ideas, translations. Please open an issue or a pull request. A Bluetooth capture of
the official app in a still-unknown mode (G-code…) would be especially valuable.

### Features
- Modern Windows 11-style interface, dark or light theme, sharp text on scaled displays (GUI in French)
- Device picker: finds the laser in 1–2 s, auto-reconnects, checks compatibility, reads model and firmware
- Styles: Line, Dither (best for photos), Pencil, Stamp, Grey, and **Contour**: the laser follows the
  shapes' edges in continuous lines (polyline mode); threshold, brightness, contrast, invert
- Size in mm with locked aspect ratio (100 mm max), auto-fit
- Material presets from the official app (editable), power, depth, passes, saved setting sets
- **Continuous framing** without pauses: rectangle, real outline of the drawing, or a draggable
  horizontal / vertical **centring line**
- Engraving with transfer and progress bars, remaining time, temperature, laser error messages, pause, stop
- Re-engrave an area in place; **miss correction**: brush the missed parts, re-engrave only those
- **Material test grid** (filled or outlined cells) and **calibration**: rate each cell, get the
  recommended setting, random misses and start overlap
- **Batches**: several images engraved in the same place at the same scale, aligned centre / left /
  right, shortest / longest / tallest and envelope checked on the workpiece first, saved and resumable
- `lp1` command-line tool and an asyncio Python library

### Quick start
```bash
python -m venv .venv
.venv/Scripts/python -m pip install bleak pillow sv-ttk   # Windows (Linux/macOS: .venv/bin/pip)
python app.py                                              # graphical app
python lp1cli.py engrave logo.png --width 40 --style line --power 80 --depth 70
```
Or `pip install .` to get the `lp1` and `lp1-gui` commands. Linux/macOS: untested (testers welcome).

### Safety
Wear laser safety glasses, ventilate, never leave an engraving unattended.

---

## Français

### Pourquoi
L'ancienne appli Android LaserPecker plante sur les téléphones récents, et la nouvelle appli
LaserPecker Design Space n'accepte le LP1 Pro qu'à partir du firmware 2.7.0, sans moyen de mettre à
jour une machine plus ancienne. Ce projet redonne vie à ces graveurs de 1re génération depuis un PC.

### Fait avec une IA, en une soirée (puis quelques jours d'usage réel)
En toute transparence : la première version a été réalisée **en une soirée et une nuit (22 et
23 décembre 2026)** par un propriétaire de LP1 Pro, **avec l'aide d'une IA** (Claude, d'Anthropic),
puis enrichie les trois jours suivants au fil d'un usage réel (une série de manches de couteaux
gravés). L'IA a analysé le plantage, lu le code décompilé de l'appli officielle, décodé les captures
Bluetooth et écrit le code et la documentation ; l'humain a mené le projet, fait chaque essai sur la
vraie machine, rapporté les résultats, décidé des fonctions et validé chaque gravure. Il n'a été
**testé que sur un seul LP1 Pro (firmware 200), sous Windows**. Des erreurs ont été commises et
corrigées en route ; il peut en rester.

### Retours bienvenus
**Toutes les critiques et propositions d'amélioration sont accueillies avec plaisir** : défauts,
gravures ratées, autres firmwares ou modèles, idées, traductions. Ouvrez un ticket ou une
proposition de modification. Une capture Bluetooth de l'appli officielle sur un mode encore inconnu
(G-code…) serait particulièrement utile.

### Fonctions
- Interface moderne façon Windows 11, thème sombre ou clair, texte net sur écran agrandi
- Recherche du laser en 1 à 2 s, reconnexion automatique, vérification de compatibilité, lecture du
  modèle et du firmware
- Styles Trait, Tramé (photos), Crayon, Tampon, Gris, et **Contour** : le laser suit le bord des formes
  en lignes continues (mode tracés)
- **Cadrage continu** sans pause : rectangle, contour réel du dessin, ou **trait de centrage** horizontal
  ou vertical déplaçable à la souris
- Gravure avec suivi, pause, arrêt ; regravure d'une zone ; **correction des ratés** au pinceau
- **Grille de test** (cases pleines ou en contour) et **calibration** : réglage conseillé, ratés au
  hasard, repasse du début
- **Séries** : plusieurs images au même endroit, à la même échelle, alignées, contrôlées sur la pièce
  (plus courte, plus longue, plus haute, enveloppe), enregistrées et reprises plus tard
- Commande en ligne `lp1` et bibliothèque Python

### Démarrage rapide
```bash
python -m venv .venv
.venv/Scripts/python -m pip install bleak pillow sv-ttk   # Windows (Linux/macOS : .venv/bin/pip)
python app.py                                              # application graphique
python lp1cli.py graver logo.png --largeur 40 --style trait --puissance 80 --profondeur 70
```
Ou `pip install .` pour obtenir les commandes `lp1` et `lp1-gui`. Linux/macOS : non testés.

### Sécurité
Lunettes de protection adaptées, pièce aérée, ne jamais laisser une gravure sans surveillance.

---

## Tests
```bash
python tests/test_core.py                         # protocol core, real frames / coeur du protocole
python tests/test_segments_appli.py               # mode-40 encoder vs. the official app's loop
python tests/test_traces.py                       # mode-30 polylines vs. the official app's logic
python tests/test_interface.py examples/mire.png  # GUI without a laser / interface sans laser
```
Every file in `tests/` runs without a laser (a fake laser stands in) and ends with a summary line.
Tous les fichiers de `tests/` tournent sans laser (un faux laser le remplace) et finissent par un bilan.

License: MIT · Author / auteur : [Trytotry2](https://github.com/Trytotry2)
