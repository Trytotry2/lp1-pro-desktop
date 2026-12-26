# Graveur LP1 Pro : documentation

Application Windows (et, en principe, Linux / macOS), commande en ligne et bibliothèque Python pour
piloter un graveur laser **LaserPecker LP1 / LP1 Pro** (1re génération) en Bluetooth, sans
l'application mobile officielle.

Ce document sert à deux publics :
- **l'utilisateur** qui veut comprendre l'outil et s'en servir (parties 1 à 4) ;
- **le développeur** qui veut l'étendre ou réutiliser ce qu'on a appris du laser (parties 5 à 10).

> **Projet non officiel**, sans aucun lien avec LaserPecker / Hingin. Utilisation à vos risques.

Niveau de certitude de chaque information :
- **[vérifié]** : essayé sur un vrai LP1 Pro (firmware 200) ;
- **[appli]** : lu dans le code de l'application officielle, cohérent avec nos captures, mais pas
  encore envoyé tel quel au laser ;
- **[expérimental]** : lu dans le code de l'appli, jamais essayé ;
- **[testé sans laser]** : fonction de cette application vérifiée par les tests automatiques (faux
  laser), pas encore utilisée en conditions réelles.

## Un projet mené avec une IA, en une soirée (puis quelques jours d'usage réel)

Soyons transparents : la **première version** a été réalisée **en une soirée et une nuit** (22 et
23 décembre 2026), par un propriétaire de LP1 Pro qui ne pouvait plus s'en servir, **avec l'aide d'une
IA** (Claude, d'Anthropic, utilisée comme assistant de développement). Elle a ensuite été enrichie
**pendant les trois jours suivants**, au fil d'un usage réel (une série de manches de couteaux gravés) :
chaque nouvelle fonction (grille de test, tracés, calibration, correction des ratés, séries) est née
d'un besoin ou d'un défaut constaté sur la machine.

Répartition du travail :
- **l'IA** a analysé le plantage, lu le code décompilé de l'appli officielle, décodé les captures
  Bluetooth, proposé et écrit le code de l'application et cette documentation ;
- **l'humain** a mené le projet, fourni le matériel, fait chaque essai sur le vrai laser, observé et
  rapporté les résultats (« le cadre est tracé », « c'est minuscule », « illisible »), décidé des
  fonctions et de l'ergonomie, et validé chaque gravure avant qu'elle parte.

De la première question (« mon appli plante, que faire ? ») à l'application avec interface, il s'est
écoulé quelques heures. Plusieurs erreurs ont été commises en route (partie 9) et corrigées grâce aux
essais réels : c'est la combinaison des deux, l'IA pour analyser et écrire vite, l'humain pour tester
sur la machine et juger le résultat, qui a fonctionné.

Ce que ça implique pour vous :
- le code a été **testé sur un seul LP1 Pro** (firmware 200), sous Windows ;
- il peut contenir des erreurs que nos essais n'ont pas révélées ;
- toute observation sur votre propre machine est précieuse.

## Critiques et propositions bienvenues

Ce projet est ouvert, et **toutes les critiques et propositions d'amélioration sont accueillies avec
plaisir** : défaut constaté, gravure ratée, autre firmware ou autre modèle, idée de fonction,
traduction, correction de cette documentation… Ouvrez un ticket (« issue ») ou proposez une
modification (« pull request »). Une capture Bluetooth de l'appli officielle sur un mode encore
inconnu (G-code par exemple) serait particulièrement utile (méthode en partie 8).

---

## 1. Pourquoi cette application existe

- L'ancienne application Android « LaserPecker » (version Community 4.36) **plante** sur les
  téléphones récents (Android 17) : une ligne de débogage tente de convertir une image en texte JSON,
  boucle sans fin et fait tomber l'application.
- La nouvelle application **LaserPecker Design Space** ne reconnaît le LP1 Pro qu'à partir du
  **firmware 2.7.0**, et une machine restée en 2.0.0 n'a aucun moyen de se mettre à jour par les
  applications actuelles.
- Résultat : un laser en parfait état devenu inutilisable. Cette application rend la machine
  utilisable à nouveau, depuis un PC.
- **Mise à jour (23/12/2026)** : sur demande, le support LaserPecker fournit une version **4.40** de
  l'ancienne appli (même signature officielle). Elle **corrige ce plantage** (conversion limitée à des
  champs simples, toutes les erreurs interceptées) et retire un serveur web de débogage resté dans
  l'appli. Elle ne contient **aucun firmware** et ne permet donc pas de passer en 2.7.0 ; le protocole
  Bluetooth est inchangé. Le support propose sinon l'achat d'une tête laser LP1 Plus.

## 2. Installation

Prérequis : Python 3.10 ou plus récent, Bluetooth Low Energy.

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install bleak pillow sv-ttk     (Windows)
.venv/bin/pip install bleak pillow sv-ttk                       (Linux / macOS)
```

`sv-ttk` (thème moderne façon Windows 11) est facultatif : sans lui, l'interface fonctionne avec le
thème Tk de base.

Lancement de l'interface : `lancer-le-graveur.bat` (Windows) ou `lancer-le-graveur.sh`
(Linux / macOS, **non testé**). Sous Linux il faut BlueZ et souvent le paquet `python3-tk`.

Installation comme paquet (`pip install .` dans le dossier) : fournit les commandes `lp1` et `lp1-gui`.

Réglages enregistrés : à côté de l'application si un `config.json` s'y trouve (mode portable),
sinon dans `%APPDATA%\lp1-pro-desktop` (Windows), `~/.config/lp1-pro-desktop` (Linux) ou
`~/Library/Application Support/lp1-pro-desktop` (macOS) :

| Fichier | Contenu |
|---|---|
| `config.json` | derniers réglages, adresse du laser, vitesses mesurées pour les estimations |
| `mes-reglages.json` | la bibliothèque « Mes réglages enregistrés » |
| `materiaux.json` | vos modifications des matériaux et vos matériaux personnels (repasse comprise) |
| `calibrations.json` | historique des grilles notées dans l'outil de calibration |
| `corrections.json` | historique des corrections des ratés (sert au conseil de réglage) |
| `journal.log` | journal de l'application, pour comprendre un problème après coup (reste sur le PC) |
| `*.lp1serie` | vos séries enregistrées, à l'endroit choisi (liste, gravures faites, réglages) |

## 3. Utilisation de l'interface

![Fenêtre principale, thème sombre](img/ecran-sombre.png)

L'interface s'ouvre en **thème sombre** ; le bouton en haut à droite passe en **thème clair** (et
inversement), en direct, et le choix est retenu. Le bandeau affiche l'état du laser (connexion,
température). Sur un écran agrandi par Windows (125 %, 150 %…), le texte reste net.

1. **Choisir le laser…** : recherche Bluetooth au fil de l'eau (le laser est trouvé en 1 à 2 s).
   Le laser déjà utilisé est reconnecté automatiquement. L'application vérifie la compatibilité
   (service Bluetooth du LP1 et réponse au protocole), puis affiche **le modèle et le firmware** lus
   sur la machine, et prévient si le modèle n'a jamais été testé.
   Le laser n'accepte **qu'une connexion à la fois** : fermer l'appli LaserPecker du téléphone, et
   utiliser « Se déconnecter » pour lui rendre la main.
2. **Choisir une image…**, puis un **style** : Trait (texte, logos, dessins), Tramé (le meilleur choix
   pour une photo), Crayon (contours), Tampon (inversé et en miroir), Gris (peu lisible sur ce laser),
   **Contour** : le laser **suit le bord** des formes noires d'un trait continu (mode tracés), au lieu
   de balayer l'image ligne par ligne [vérifié]. Seuil, luminosité, contraste et inversion s'ajustent,
   avec un bouton « défaut » pour chacun.
3. **Taille** : largeur **ou** hauteur en mm, l'autre suit ; 100 mm maximum par côté, réduction
   automatique au-delà. Option **« Rogner les marges blanches »** : la taille s'applique au dessin
   lui-même, sans le blanc qui l'entoure.
4. **Réglages du laser** : matériau (préréglages de l'appli officielle pour votre modèle, modifiables),
   puissance, profondeur, passes, et pour le style Contour une **repasse du début** facultative (le laser
   rate souvent les premiers millimètres d'un tracé, voir 6.9). Chaque réglage a une bulle d'aide (« ? »).
5. **Cadrage continu** : le point lumineux tourne **sans pause** jusqu'à « Cadrage : arrêter ». Au choix,
   il suit le **rectangle** du dessin ou son **contour** (lettres, symboles : pratique pour caler la
   pièce) [vérifié]. **Centrage** : un **trait horizontal ou vertical**, dessiné en bleu sur l'aperçu et
   déplaçable à la souris (par exemple au milieu des lettres), que le laser trace en aller-retour pour
   centrer la pièce [testé sans laser]. (Sur LP1 / LP1 Pro, l'intensité du point n'est pas réglable.)
6. **GRAVER** : récapitulatif, barre d'envoi (trames acquittées), barre de gravure (pourcentage
   renvoyé par le laser, temps écoulé et restant), température. **ARRÊT** interrompt à tout moment.
   En cas d'arrêt d'urgence du laser (choc, surchauffe, objet dans la zone…), un message l'explique.
   **Pause / Reprendre** : le laser reprend avec les réglages du départ ; changer la puissance ou la
   profondeur pendant la pause n'a pas d'effet [vérifié]. Pour repasser plus fort : « Regraver une zone ».
7. **Mes réglages enregistrés** : tous les réglages sous un nom.
8. **Regraver une zone** (images en points) : tracer un rectangle sur l'aperçu (ou « Partie déjà gravée »
   d'après l'avancement), régler, puis « Regraver la zone » : même taille et même position, tout le
   reste est blanchi donc ignoré. Ne pas bouger la pièce entre les deux gravures. [vérifié]
9. **Correction des ratés** (style Contour) : peindre au pinceau les morceaux que le laser a ratés ; le
   point lumineux repasse dessus en continu pour vérifier ; la passe corrective grave **seulement** ces
   morceaux, à la même place, en prenant de l'**élan** sur le trait déjà gravé (le début raté tombe sur
   du déjà gravé) ; une boucle presque entièrement peinte est regravée entière. On indique ensuite si
   c'est corrigé ; l'application garde ces sessions et en tire un **conseil de réglage** pour les
   prochaines gravures. [vérifié]
10. **Grille de test de matériau** (« Grille de test… ») : une grille de carrés où la puissance varie
    par ligne et la profondeur par colonne, valeurs gravées à côté. Le laser n'appliquant qu'un réglage
    par gravure, chaque case est une gravure séparée, à sa place. Cases **pleines** (gravure en points)
    ou **en contour** (tracés). Les étiquettes ont leur propre réglage. Ensuite, **« Calibrer »** : pour
    chaque case, un verdict (bien, partiel, rien, trop) et le pinceau sur les parties non gravées ;
    l'application en déduit le réglage conseillé (avec une marge), repère les **ratés au hasard** et
    calcule la **repasse du début** ; elle propose une grille resserrée si aucune case n'a réussi. [vérifié]
11. **Série d'images** (« Série d'images… ») : plusieurs images gravées **au même endroit** (un objet
    posé dans un gabarit, un prénom par objet), toutes **à la même échelle**, alignées **au centre, à
    gauche ou à droite** (complétées de blanc, qui n'est pas gravé). L'application repère la plus
    **courte**, la plus **longue** et la plus **haute** (jambages compris) et calcule l'**enveloppe** de
    toute la série : on cadre ces cas sur la pièce avant de commencer, et si l'enveloppe tient, aucune
    image ne débordera. Chaque image se charge ensuite pour le cadrage et la gravure, et se coche
    « gravée » [vérifié]. La série s'**enregistre** (`.lp1serie`) et se **reprend** plus tard là où on
    l'avait laissée (liste, gravures faites, réglages, contrôles, trait de centrage) [testé sans laser].

**Garde-fous** : la molette ou le pavé tactile ne modifie jamais un champ (ils font défiler la colonne) ;
dans une série, un réglage différent des images déjà gravées déclenche un avertissement avant la
gravure ; un seul envoi vers le laser à la fois ; chaque action est notée dans `journal.log`.

Conseil : toujours faire un essai sur une chute de la même matière. Le LP1 Pro est un laser diode de
faible puissance : il marque bois, cuir, carton, papier, liège, mais pas l'acier inoxydable nu.

### Les fonctions en images

Captures faites avec des exemples (« Bonjour », « Café »…) et un laser simulé.

#### Style Contour : le laser suit le bord des lettres

![Style Contour](img/contour.png)

L'aperçu montre exactement les lignes que le laser va suivre : le tour de chaque lettre, et l'intérieur
du « B » et des « o ». Rien n'est rempli.

#### Trait de centrage : aligner la pièce sur le milieu des lettres

![Trait de centrage](img/centrage.png)

Le trait bleu se déplace à la souris. Ici, il est posé au milieu des petites lettres et non au milieu de
l'image, que le point et la boucle du « j » décalent. « Cadrage : démarrer » fait aller et venir le
point lumineux sur ce trait : il reste à glisser la pièce dessous.

#### Regraver une zone : repasser sur une partie seulement

![Regraver une zone](img/zone.png)

Le cadre jaune se trace à la souris sur l'aperçu. « Regraver la zone » grave uniquement ce qu'il
contient, au même endroit que la première fois. Utile si une partie est restée trop pâle.

#### Correction des ratés : peindre ce que le laser a manqué

![Correction des ratés](img/correction.png)

1. En regardant la pièce, on passe le pinceau (clic gauche, **halo orange clair**) sur les endroits
   manqués. Clic droit pour effacer.
2. L'application retient les bouts de tracé touchés, en **orange vif** : c'est ce qui sera regravé.
3. « Aperçu » fait repasser le point lumineux dessus, pour vérifier sur la pièce avant de graver.
4. Après la passe, on répond « Corrigé », « En partie » ou « Pas du tout ». L'application propose alors
   la suite et, au fil des gravures, un meilleur réglage de départ.

#### Grille de test : trouver le réglage d'un nouveau matériau

![Grille de test](img/grille.png)

Chaque ligne a sa puissance (P), chaque colonne sa profondeur (D). On grave la grille sur une chute, on
clique sur la case la plus réussie, et son réglage est appliqué ou enregistré comme matériau.

#### Calibration : noter la grille, l'application conclut

![Calibration](img/calibration.png)

- À droite, un verdict par case : bien, partiel, rien, trop.
- Au pinceau, en orange, les parties non gravées. La petite **flèche verte** montre où le laser démarre :
  ici, il rate le début de presque chaque case.
- « Analyser » encadre en jaune la case conseillée, marque « **hasard** » celle qui a raté sans raison de
  réglage, et calcule la repasse du début.

#### Série : plusieurs images au même endroit

![Série d'images](img/serie.png)

La liste donne la taille réelle de chaque dessin et repère la plus courte, la plus longue et la plus
haute (ici « Épices », à cause du « p » qui descend). On cadre ces trois-là sur la pièce, ou
l'enveloppe de toute la série, avant de graver. Les images déjà gravées passent en vert.

#### Matériaux : la bibliothèque de réglages

![Matériaux](img/materiaux.png)

Les valeurs de l'appli officielle, modifiables, avec retour possible à l'origine, plus vos propres
matériaux.

## 4. Commande en ligne et bibliothèque Python

### Commande `lp1`

```
lp1 recherche                                   (scan)    appareils à portée
lp1 etat                                        (status)  modèle, firmware, état, température
lp1 cadrage logo.png --largeur 40 --duree 20    (frame)   trace le cadre 20 s
lp1 graver logo.png --largeur 40 --style trait --puissance 80 --profondeur 70
lp1 graver photo.jpg --hauteur 50 --style trame --materiau Bois
lp1 graver logo.png --largeur 40 --simulation   prépare tout sans rien envoyer
lp1 arret                                       (stop)    arrête cadrage ou gravure
```

Options utiles : `--adresse` (sinon recherche automatique), `--seuil`, `--luminosite`, `--contraste`,
`--inverser`, `--passes`, `--modele` (table de matériaux), `--oui` (pas de confirmation).
Sans installation : `python lp1cli.py …` à la racine du dépôt.

### Bibliothèque

```python
import asyncio
import lp1core as core
from lp1device import LP1Device

async def main():
    lasers = []
    await LP1Device.scan_stream(lasers.append)                  # s'arrête dès qu'un laser est vu
    addr = next(d["address"] for d in lasers if d["likely"])
    dev = LP1Device(lambda kind, data: print(kind, data))     # événements : progress, done, laser_error...
    await dev.connect(addr)                                    # vérifie la compatibilité, lit le modèle
    src = core.load_image("logo.png")
    w, h, _, _ = core.size_px(src, "w", 40)                    # 40 mm de large
    img = core.render(src, w, h, style="Trait", threshold=128)
    await dev.start_preview(w, h); await asyncio.sleep(10); await dev.stop_preview()
    job = core.build_job(img, power=80, passes=1, mode=0x40, depth=70)
    if await dev.engrave(job):
        await dev.wait_done()
    await dev.disconnect()

asyncio.run(main())
```

`lp1core` ne fait aucune entrée/sortie : il fabrique et décode les trames, ce qui permet de l'utiliser
avec une autre bibliothèque Bluetooth ou un autre langage comme référence.

## 5. Comment l'application a été créée

1. **Diagnostic du plantage** (`adb logcat`) : `StackOverflowError` dans Gson, appelé par un message de
   débogage qui contient une image.
2. **Lecture du code de l'appli officielle** (jadx, apktool), pour l'interopérabilité avec une machine
   dont on est propriétaire. Une correction de l'APK a été essayée, mais l'appli vérifie sa propre
   signature au démarrage : cette voie a été abandonnée, et cette protection n'a **pas** été contournée.
3. **Écriture de notre propre client**, à partir du protocole décrit dans le code de l'appli
   (`com.hingin.bluetooth.*`, `com.hingin.coredata.code.DataHandle`, `PrintParameterObject`,
   `DeviceVersionUtil`…).
4. **Captures du trafic réel** sur une tablette plus ancienne où l'appli fonctionne (journal
   Bluetooth HCI), décodées par nos scripts.
5. **Preuves croisées** : code de l'appli, captures, et tests (aller-retour sur une capture, et
   comparaison avec une transposition littérale des boucles Java de l'appli).
6. **Essais sur le laser**, du plus sûr au plus engageant : lecture d'état, cadrage, puis gravure.

Aucun code de LaserPecker n'est redistribué : tout est réécrit à partir du protocole observé.

## 6. Le protocole Bluetooth du LP1

### 6.1 Transport [vérifié]

| Élément | Valeur |
|---|---|
| Nom Bluetooth | `LaserPecker-XXXXXX` |
| Service | `00001000-0000-1000-8000-00805f9b34fb` |
| Écriture des commandes | `00001001-…` (écriture sans réponse) |
| Notifications | `00001002-…` |
| Autres | `00001003` (non utilisée), `0x180A` (infos appareil), `f000ffd0` (non utilisée) |

Une seule connexion à la fois ; attendre **3 s** après la connexion ; Windows regroupe parfois deux
réponses dans une notification (il faut redécouper le flux).

### 6.2 Format de trame [vérifié]

```
AA BB | LEN (1 octet) | DONNÉES | SOMME (2 octets, gros-boutiste)
LEN   = nombre d'octets de DONNÉES + 2
SOMME = somme des octets de DONNÉES, sur 16 bits
```

Premier octet des données = code de fonction : `00` requête, `01` gravure, `02` cadrage, `04` mise au
point, `05` fichier, `06` réglages machine, `0F` réglages usine, `D0` données de fichier,
`DA`/`DD` mise à jour du firmware, `FF` sortie / arrêt.

### 6.3 Requêtes (code 00)

Forme : `00 [type] [complément] 00 00 00` ; la réponse se termine par le type.

| Type | Rôle | Réponse |
|---|---|---|
| `00` (compl. `06`) | **état** [vérifié] | `00 mode état avancement puissance vitesse erreur ? nom(4) température` |
| `01` | **liste des fichiers en mémoire** [expérimental] | `00 n noms(4 octets chacun) ? 01` |
| `02` (compl. `0C`) | **réglages machine** [vérifié, sens des champs : appli] | `00 libre buzzer aperçu aperçuVectoriel sécurité 02` |
| `03` (compl. `0B`) | **version** [vérifié] | `00 firmware(2) matériel(4) 03` |
| `04` | compte / code de sécurité [appli] | non utilisé |

Champs de l'état [vérifié] : mode `06` au repos, `01` en gravure, `07` en veille ; avancement en % ;
température en °C (dernier octet). Codes d'erreur [appli] :

| Code | Signification |
|---|---|
| 2 | Arrêt d'urgence : hors limites (refaire le réglage automatique de la mise au point) |
| 3 | Arrêt d'urgence : température du laser trop élevée |
| 4 | Arrêt d'urgence : machine cognée ou secouée |
| 5 | Arrêt d'urgence : un objet est entré dans la zone de gravure |
| 6 | Anomalie de la machine (texte de l'appli non retrouvé) |
| 10 | Erreur de données : recentrer l'image ou baisser la précision |
| 1 | **Ignoré par l'appli** (aucun message). Vu en fin de grille de test [vérifié], sens inconnu : noté au journal, sans alerte |

### 6.4 Modèle et firmware [vérifié pour le LP1 Pro, le reste : appli]

Le numéro de firmware renvoyé encode aussi le modèle (`DeviceVersionUtil`) :

| Numéro | Modèle | | Numéro | Modèle |
|---|---|---|---|---|
| 100-149 | LP1 | | 300-399 | LP2 (autre protocole) |
| 150-199 | LP1 Z | | 550-599 | LP3 |
| **200-249** | **LP1 Pro** | | 650-699 | LP4 |
| 250-299 | LP1 Z Pro | | 700-799 | C1 / C2 |

(Les numéros à 4 chiffres, 1000-1049 etc., désignent les mêmes modèles.)

### 6.5 Taille et position [vérifié]

Grille de **1000 × 1000 points centrée sur (500, 500)**, **10 points par mm**, 100 mm au maximum.
`X = int(500 − largeur / 2)`, `Y = int(500 − hauteur / 2)`. Ce sont les champs X et Y de la commande
de gravure qui fixent la taille gravée.

### 6.6 Cadrage

| Commande | Rôle |
|---|---|
| `02 02 L(2) H(2) X(2) Y(2) 60 04 P 00 00` | rectangle [vérifié avec P = 2] ; P = intensité du point, 1 à 10, **sans effet sur LP1 / LP1 Pro** [vérifié ; l'appli cache ce réglage pour ces modèles] |
| `02 01 nom(4) X(2) Y(2) 60 04 P 00 00` | « aperçu du tracé » d'un fichier déjà envoyé (sans le graver) : sur un **fichier de tracés** (mode 30), le point **suit la forme réelle** [vérifié]. L'octet après Y doit valoir **`60`** comme dans l'appli ; avec `00`, seul le rectangle d'une image était tracé |
| `02 06 …` | support motorisé (accessoire) [appli] |

Une commande = **un seul passage** : le point s'arrête ensuite. Fin du cadrage : `FF 15 …` puis `FF 06 …`.

**Cadrage continu** [vérifié] : l'application envoie un **fichier d'aperçu à part, jamais gravé**, dont
le tracé est **répété** (une forme fermée fait plusieurs tours, un trait ouvert devient un aller-retour),
puis renvoie la commande `02 01` juste avant la fin de chaque passage. La vitesse du point en aperçu
est d'environ **34 mm/s** quelle que soit la forme (mesurée deux fois). Le fichier d'aperçu est court
(environ 6 s) : à l'arrêt du cadrage, le laser **termine le fichier en cours** et refuse un nouvel envoi
pendant ce temps. Le rectangle, le contour et le trait de centrage utilisent tous ce mécanisme.

### 6.7 Gravure [vérifié]

```
01 01 P V nom(4) X(2) Y(2) 1A passes 01 00 00 03     puis
01 01 P V nom(4) X(2) Y(2) 1B passes 01 00 00
```

P = puissance %, V = vitesse (voir 6.8), `01` = type de laser, `00 00` = diamètre d'objet (module
rotatif), `03` = précision (résolution, rôle exact inconnu). Réponse à la 2e commande :
`01 01 P V 01 00` = démarrage ; `… 00 00` = refus.

Pause et reprise (`printOrderHex`) : `01 04 P V nom X Y 1B passes 01 00 00` (pause),
`01 02 P V nom X Y 1B passes 01 00 00` (reprise) [appli]. La reprise porte P et V, mais le LP1 Pro
**les ignore** et garde les réglages du départ [vérifié : 70 % → 14 % de profondeur sans effet visible].

### 6.8 Profondeur et vitesse [vérifié]

`vitesse = 100 − profondeur` ; 0 devient 1 ; sur firmware < 300, 99 devient 100.

### 6.9 Fichiers [vérifié sauf mention]

```
FF 20 …            remise à zéro
05 01 N(2) 20 00   ouverture, N = nombre total de trames D0 (en-tête compris)
D0 0000 D8 …       trame 0 = en-tête (216 octets complétés de zéros)
D0 i(2) L …        trames de données : L octets utiles, complétés de zéros jusqu'à 216
FF 19 …            fin de fichier
01 … 1A / 01 … 1B  gravure
```

Trois règles indispensables : annoncer le **vrai nombre de trames** ; donner à chaque fichier un
**nom neuf** (le laser garde ses fichiers ; l'appli prend 6 chiffres de l'heure en millisecondes et
refuse un nom contenant `AABB`) ; envoyer les trames **une par une**, chacune après l'accusé
`D0 i L 00 00` de la précédente (les octets `01`/`02` qui suivent sont la somme de contrôle).

| Mode (1er octet de l'en-tête) | En-tête | Données |
|---|---|---|
| `10` niveaux de gris [vérifié] | `10 L H nom` | 1 octet par point, lignes de haut en bas, clair = 255 |
| `40` noir et blanc [vérifié] | `40 L H nom nbSegments(4)` | segments `X Y longueur` (2 octets chacun), voir ci-dessous |
| `20` G-code [expérimental] | `20 00000000 nom` | texte G-code ; l'appli l'adapte (échelle, origine) avant l'envoi, adaptation non reproduite |
| `30` tracés [vérifié] | `30 L H nom nbTracés(2) X(2) Y(2)` puis zéros jusqu'à 216 octets | par tracé : `7FFE`, nb de points (2), points `x y` (2 + 2), `7FFA` |

**Mode 40, parcours en serpentin** (`DataHandle.bitmapToPath`) : sens aller = segments de gauche à
droite, X = premier point noir ; sens retour = de droite à gauche, X = dernier point noir **+ 1** ;
le sens ne s'inverse **qu'après une ligne contenant du noir** (une ligne vide n'émet rien et ne change
pas le sens). Notre encodeur est identique à une transposition littérale de la boucle Java
(`tests/test_segments_appli.py`), puis validé en gravure réelle [vérifié].

**Mode 30, tracés** (`DataHandle.linePathToBytes`) [vérifié : carré, diagonale, cercle, lettrage] :
les points sont en dixièmes de millimètre et **absolus** dans la grille 1000 × 1000 (sur LP1 / LP1 Pro,
l'appli centre le dessin elle-même) ; `X, Y` = coin haut gauche des points, `L, H` = leur étendue ; la
commande de gravure est la même qu'en mode 40, avec ce même X, Y. Des tracés placés hors du centre
(cases d'une grille) sont acceptés. Particularités observées sur LP1 Pro :
- le laser **rate le début de chaque tracé**, sur 2 à 8 mm selon les fois, quel que soit le réglage
  (même à une énergie qui traverse le papier) et quel que soit le point de départ ; cause exacte
  (temps d'allumage ou distance) non établie. Parade : prolonger chaque contour fermé sur son début
  (« repasse »), autant de tours qu'il le faut pour un petit contour ;
- près du seuil de marquage d'un matériau, des morceaux sont ratés **au hasard**, voire un tracé presque
  entier : d'où la grille de test, la calibration et la correction des ratés ;
- un aller-retour répété sur place pour corriger un raté **brûle** le matériau (chaque point reçoit
  plusieurs passages) : la correction prend plutôt de l'élan sur le trait déjà gravé ;
- vitesse de gravure : environ **0,15 mm/s par unité de vitesse** (soit environ 5 mm/s à profondeur 65),
  mesurée sur une gravure, affinée ensuite par l'application.

**Réponse à l'ouverture d'un fichier** [vérifié, sens déduit] : `05 01 00 …` quand le laser accepte,
`05 01 01 …` quand il refuse (par exemple pendant qu'il termine un aperçu).

### 6.10 Matériaux (puissance %, profondeur %) [appli]

| Matériau | LP1 Pro | LP1 | LP1 Z / Z Pro (1K) |
|---|---|---|---|
| Papier recyclé | 100 / 70 | 100 / 50 | 100 / 50 |
| Papier ondulé / carton | 100 / 70 | 100 / 70 | 100 / 50 |
| Cuir | 70 / 90 | 100 / 20 | 70 / 70 |
| Bambou | 100 / 70 | 100 / 80 | 100 / 80 |
| Bois | 100 / 80 | 100 / 70 | 100 / 80 |
| Liège | 20 / 1 | 5 / 1 | 40 / 60 |
| Plastique | 30 / 30 | 20 / 5 | 50 / 60 |
| Tissu | 100 / 70 | 100 / 70 | 90 / 70 |
| Feutre | 100 / 1 | 100 / 10 | 80 / 20 |
| Acrylique opaque | 60 / 5 | 50 / 5 | 80 / 80 |
| Tampon photosensible | 5 / 75 | 5 / 5 | 50 / 10 |
| Écorce de fruit | 100 / 100 | 100 / 100 | 100 / 90 |

Le LP1 Z propose aussi des résolutions 1,3K et 2K, avec d'autres valeurs (non reprises).

### 6.11 Repères de durée [vérifié]

Mode gris : environ **122 points par seconde** et par passe. Transfert : environ 15 trames par
seconde. Mode noir et blanc : durée liée au nombre de points noirs, environ **30 points noirs par
seconde** (un prénom de 47 × 7 mm : 2 à 3 minutes sur du bois). Tracés : longueur ÷ vitesse (6.9).
L'application mesure chaque type de gravure et affine ses estimations.

## 7. Architecture du code

```
(racine du dépôt)
  lp1core.py              protocole pur : trames, requêtes, décodage des réponses, fichiers (modes
                          10, 40, 30, 20), contours d'une image, aperçu continu, calibration,
                          correction des ratés, séries, modèles, matériaux, image, estimation
  lp1device.py            Bluetooth (bleak, asyncio) : recherche, connexion + vérification, état,
                          cadrage, envoi avec accusés (un seul à la fois), attente de fin, arrêt
  lp1cli.py               commande en ligne « lp1 »
  app.py                  interface Tkinter (la partie Bluetooth tourne dans un fil séparé) ;
                          fenêtres grille, calibration, correction des ratés, série
tests/                    tous exécutables sans laser (faux laser) ; voir la liste dans le dossier,
                          par exemple test_traces.py (mode 30 contre la logique de l'appli),
                          test_contours.py (aire exacte), test_serie.py, test_apercu_concurrent.py
tools/
  parse_btsnoop.py        extrait et classe les trames d'un journal Bluetooth HCI
  parse_d0.py             analyse des trames d'image
  essai_vectoriel.py      essais du mode tracés en ligne de commande (carré, cercle, texte, image)
```

## 8. Étendre l'application

**Ajouter un style** : `STYLES` et `render()` dans `lp1core.py` ; tout résultat noir et blanc passe
par le mode 40. **Ajouter une commande** : construire les données, `wrap()`, `LP1Device._write()`,
traiter la réponse dans `LP1Device._on_notify()`.

**Découvrir un format inconnu** (G-code…) :
1. sur un téléphone ou une tablette où l'appli officielle fonctionne : options de développement,
   « journal de surveillance Bluetooth HCI », puis **couper et rallumer le Bluetooth** (sur Samsung,
   `dumpsys bluetooth_manager` doit afficher `sSnoopLogSettingAtEnable = FULL`) ;
2. faire l'opération dans l'appli ;
3. `adb bugreport capture`, extraire `btsnoop_hci.log` du zip ;
4. `python tools/parse_btsnoop.py btsnoop_hci.log` ;
5. confirmer dans le code de l'appli, écrire un test **avant** d'envoyer quoi que ce soit au laser.

Méthode : toujours du plus sûr au plus engageant (lecture d'état, cadrage, petite gravure sur chute).

## 9. Pièges rencontrés

| Symptôme | Cause réelle |
|---|---|
| L'appli officielle plante sur Android 17 | message de débogage qui sérialise une image (récursion infinie) |
| Journal Bluetooth vide sur Samsung | réglage activé mais Bluetooth pas redémarré |
| Le laser n'apparaît pas à la recherche | il est déjà connecté ailleurs (tablette, autre programme) |
| Gravure toujours de la même petite taille | champs X/Y recopiés d'une autre image |
| Le laser regrave une ancienne image | nom de fichier réutilisé |
| Grille de test : seules les étiquettes se regravent, jamais les cases | les 6 chiffres du nom ne changent que tous les 1/10 s : les 10 fichiers préparés d'un coup avaient le même nom (corrigé : un nom déjà donné est refusé) |
| Fichier reçu mais pas de démarrage | trames envoyées sans attendre les accusés |
| « Erreur 02 » dans les accusés | c'était l'octet de poids fort de la somme de contrôle |
| Fausse température affichée | lecture d'un octet du nom de fichier au lieu du dernier octet |
| Cadrage tracé une seule fois | une commande = un tracé, il faut la répéter |
| Test aller-retour réussi mais encodeur faux | test circulaire : décodage et réencodage avec la même hypothèse ; seule la comparaison avec le code de l'appli a révélé l'erreur (sens du serpentin, X + 1) |
| Fenêtre ou bulles hors de l'écran | affichage Windows agrandi : raisonner en zone utile de l'écran |
| Aperçu du tracé = rectangle seulement | octet `00` au lieu de `60` dans la commande `02 01` |
| Marquage plus faible d'un côté de la zone, toujours le même | **optique sale** (traces sèches sur la vitre) ; nettoyée, la gravure est redevenue uniforme |
| Grille au marquage incohérent sur papier | papier pile au seuil : la moindre variation (planéité, optique) fait basculer |
| Arrêter la grille laissait la fenêtre bloquée | le laser arrêté ne signale jamais « terminé » : l'arrêt doit lever l'attente |
| « Code d'erreur 1 » en fin de gravure | code ignoré par l'appli officielle : noté au journal, sans alerte |
| Correction qui brûle le matériau | aller-retour répété sur place : plusieurs passages par point |
| Point du « i » jamais gravé | contour plus court que le début raté, repasse limitée à un tour |
| Nombre de passes changé sans le vouloir | sous Windows, le défilement au pavé tactile modifie le **dernier champ cliqué** |
| Cadrage refusé trois fois de suite | plusieurs envois d'aperçu simultanés : chacun remettait le laser à zéro (`FF 20`) au milieu de l'autre |
| Dessins d'une série à des échelles différentes | rognage des marges : les jambages (p, y) changent la hauteur du dessin ; une série se grave sans rognage, à la même échelle |

## 10. Ce qui reste inconnu ou à faire

- **Liste des fichiers** (`00 01`) : à essayer.
- **Pause / reprise** : pause vérifiée ; un changement de réglages à la reprise est ignoré (LP1 Pro).
- **G-code** (mode 20) : adaptation faite par l'appli à reproduire ; une capture serait utile.
- **Début raté des tracés** : temps d'allumage ou distance ? Un départ « sur place » le supprimerait
  peut-être ; à essayer sur une chute.
- **Image en points décentrée** (X, Y hors du centre) : acceptée pour les tracés, pas encore essayée en
  mode 40 ; permettrait un décalage fin du dessin depuis le logiciel.
- **Remplissage en tracés** (hachures reliées en zigzag par lettre) : plus rapide que le mode 40 ? À
  mesurer.
- Octet « précision » (`03`) et résolutions 1,3K / 2K du LP1 Z.
- Réglages machine en écriture (`06 01 …` : buzzer, sécurité…) : format lu, volontairement pas
  proposé tant qu'il n'est pas testé.
- Linux et macOS : jamais testés ; autres modèles et firmwares : jamais testés.

## Sécurité

- Lunettes de protection adaptées, pièce aérée, ne jamais laisser une gravure sans surveillance.
- L'ancienne appli Android écrit l'identifiant et le **mot de passe du compte LaserPecker en clair**
  dans le journal du téléphone : si vous l'avez utilisée, changez ce mot de passe.

## Historique

- **22/12/2026** : diagnostic, décodage du protocole, application v1 (recherche et reconnexion,
  styles, cadrage en boucle, gravure avec suivi, matériaux modifiables, réglages enregistrés, aide).
- **23/12/2026 (nuit)** : décompilation complète de l'appli ; décodage complet de l'état (mode,
  erreurs, température), de la version et du modèle ; codes d'erreur ; matériaux du LP1 et du LP1 Z ;
  intensité du point de cadrage ; correction de l'encodeur noir et blanc (règle exacte du serpentin) ;
  dernière trame complétée comme l'appli ; noms de fichiers comme l'appli ; cadrage au contour,
  liste des fichiers et G-code en expérimental ; commande en ligne `lp1` ; bibliothèque ; paquet
  installable ; lanceur Linux / macOS.
- **23/12/2026 (journée)** : encodeur noir et blanc validé en réel ; pause, regravure d'une zone ;
  grille de test de matériau ; **mode tracés** validé (carré, diagonale, cercle, lettrage) ; aperçu du
  tracé corrigé (octet `60`) et **cadrage continu** ; style **Contour** ; grille en contours ;
  **calibration** ; **correction des ratés** ; découverte du début raté des tracés et de l'optique sale.
- **23-24/12/2026** : première série réelle (manches de couteaux en bois) : fenêtre **Série** (même
  échelle, alignement, plus courte / longue / haute, enveloppe), cadrage au choix rectangle ou contour,
  garde-fou des réglages de série, molette neutralisée sur les champs, journal sur disque, un seul envoi
  d'aperçu à la fois.
- **25/12/2026** : séries **enregistrables** et reprises plus tard ; **trait de centrage** horizontal ou
  vertical, déplaçable à la souris.
- **26/12/2026** : interface modernisée (thème sombre / clair façon Windows 11, bandeau d'état, boutons
  d'action mis en avant, texte net sur écran agrandi). Puis, le même jour : fenêtres adaptées à la taille
  de l'écran (sur un écran agrandi, certains boutons étaient hors de la fenêtre), listes lisibles en
  thème sombre, molette neutralisée aussi dans les fenêtres secondaires, visite en images.

