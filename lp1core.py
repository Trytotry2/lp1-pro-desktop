"""Coeur du protocole LaserPecker LP1 / LP1 Pro : trames, commandes, fichiers, image, estimation.

Etat de verification (voir DOCUMENTATION.md) :
  [VERIFIE]  teste sur un vrai LP1 Pro (firmware 200) le 22/12/2026 ;
  [APPLI]    lu dans le code de l'appli officielle, coherent avec les captures, pas encore
             renvoye tel quel au laser ;
  [EXPERIMENTAL] lu dans le code de l'appli, jamais essaye : a tester avant tout usage reel.
Ce module ne fait aucune entree/sortie Bluetooth : voir lp1device.py.
"""
import time
from PIL import Image, ImageOps, ImageEnhance

# ---------------------------------------------------------------- transport [VERIFIE]
SERVICE_UUID = "00001000-0000-1000-8000-00805f9b34fb"
WRITE_UUID = "00001001-0000-1000-8000-00805f9b34fb"
NOTIFY_UUID = "00001002-0000-1000-8000-00805f9b34fb"
NAME_PREFIX = "LaserPecker"

POINTS_PER_MM = 10          # grille 1000 x 1000 = 100 mm (PRINT_PX_MAX = 1000 dans l'appli)
MAX_MM = 100
CHUNK = 216                 # octets utiles par trame de fichier D0

# Firmware lu sur la machine a la connexion (reponse de version) ; None = inconnu.
FIRMWARE = None

# ---------------------------------------------------------------- modeles [APPLI]
# DeviceVersionUtil : le numero de firmware encode aussi le modele.
MODELS = [
    ((100, 150), "LP1"), ((1000, 1050), "LP1"),
    ((150, 200), "LP1 Z"), ((1500, 1600), "LP1 Z"),
    ((200, 250), "LP1 Pro"), ((2000, 2050), "LP1 Pro"),
    ((250, 300), "LP1 Z Pro"), ((2500, 2600), "LP1 Z Pro"),
    ((300, 400), "LP2"), ((3000, 3600), "LP2"),
    ((550, 600), "LP3"), ((5500, 5600), "LP3"),
    ((650, 700), "LP4"), ((6500, 6600), "LP4"),
    ((700, 750), "C1"), ((7000, 7100), "C1"),
    ((750, 800), "C2"), ((7500, 7600), "C2"),
]
SUPPORTED_MODELS = ("LP1", "LP1 Pro", "LP1 Z", "LP1 Z Pro")   # meme protocole L1 dans l'appli
TESTED_MODELS = ("LP1 Pro",)

def model_from_firmware(fw):
    for (lo, hi), name in MODELS:
        if fw is not None and lo <= fw < hi:
            return name
    return None

def depth_to_speed(depth: int, firmware=None) -> int:
    """Profondeur (%) -> octet vitesse. Regle de l'appli (PrintParameterView) :
    vitesse = 100 - profondeur ; 0 devient 1 ; sur firmware < 300, 99 devient 100.
    [VERIFIE] profondeur 70 % -> 0x1E (30)."""
    fw = FIRMWARE if firmware is None else firmware
    speed = 100 - max(1, min(100, int(depth)))
    if (fw is None or fw < 300) and speed == 99:
        speed = 100
    return max(1, speed)

# ---------------------------------------------------------------- materiaux [APPLI]
# PrintParameterObject.initDevice*Parma : (puissance %, profondeur %) par materiau, resolution 1K.
MATERIAL_NAMES = ["Papier recyclé", "Papier ondulé / carton", "Cuir", "Bambou", "Bois", "Liège",
                  "Plastique", "Tissu", "Feutre", "Acrylique opaque", "Tampon photosensible",
                  "Écorce de fruit"]
_TABLES = {
    "LP1 Pro": [(100, 70), (100, 70), (70, 90), (100, 70), (100, 80), (20, 1), (30, 30), (100, 70),
                (100, 1), (60, 5), (5, 75), (100, 100)],
    "LP1": [(100, 50), (100, 70), (100, 20), (100, 80), (100, 70), (5, 1), (20, 5), (100, 70),
            (100, 10), (50, 5), (5, 5), (100, 100)],
    "LP1 Z": [(100, 50), (100, 50), (70, 70), (100, 80), (100, 80), (40, 60), (50, 60), (90, 70),
              (80, 20), (80, 80), (50, 10), (100, 90)],
}
_TABLES["LP1 Z Pro"] = _TABLES["LP1 Z"]          # meme table dans l'appli

def materials_for(model: str):
    t = _TABLES.get(model, _TABLES["LP1 Pro"])
    return dict(zip(MATERIAL_NAMES, t))

MATERIALS = materials_for("LP1 Pro")               # remplace par set_model() a la connexion

def set_model(firmware):
    """A appeler apres lecture de la version : regle firmware, modele et table de materiaux."""
    global FIRMWARE, MATERIALS
    FIRMWARE = firmware
    MATERIALS.clear(); MATERIALS.update(materials_for(model_from_firmware(firmware) or "LP1 Pro"))
    return model_from_firmware(firmware)

# ---------------------------------------------------------------- trames [VERIFIE]
def wrap(data: bytes) -> bytes:
    """AABB + LEN(nb octets data + 2) + DATA + SOMME(2 octets, big-endian)."""
    s = sum(data) & 0xFFFF
    return bytes([0xAA, 0xBB, (len(data) + 2) & 0xFF]) + data + bytes([s >> 8, s & 0xFF])

def unwrap(fr: bytes):
    if len(fr) < 5 or fr[0] != 0xAA or fr[1] != 0xBB:
        return None
    ln = fr[2]
    data = fr[3:3 + ln - 2]
    summ = fr[3 + ln - 2:5 + ln - 2]
    if len(data) != ln - 2 or len(summ) != 2 or (sum(data) & 0xFFFF) != ((summ[0] << 8) | summ[1]):
        return None
    return bytes(data)

class FrameSplitter:
    """Windows colle parfois plusieurs notifications : on redecoupe en trames AABB."""
    def __init__(self):
        self.buf = bytearray()

    def feed(self, chunk: bytes):
        self.buf += chunk
        out = []
        while True:
            i = self.buf.find(b"\xAA\xBB")
            if i < 0:
                self.buf.clear(); break
            if i:
                del self.buf[:i]
            if len(self.buf) < 3:
                break
            total = self.buf[2] + 3
            if len(self.buf) < total:
                break
            out.append(bytes(self.buf[:total])); del self.buf[:total]
        return out

def u16(v: int) -> bytes:
    return bytes([(v >> 8) & 0xFF, v & 0xFF])

def start_xy(w: int, h: int) -> bytes:
    """Coin de depart dans la grille 1000x1000 centree sur (500, 500). [VERIFIE]"""
    return u16(int(500 - w / 2)) + u16(int(500 - h / 2))

# ---------------------------------------------------------------- requetes (code 00)
# 00 [type] [custom] 00 00 00 ; la reponse se termine par le type.
Q_STATE = wrap(bytes.fromhex("000006000000"))     # [VERIFIE] etat de travail
Q_FILES = wrap(bytes.fromhex("00010F000000"))     # [EXPERIMENTAL] liste des fichiers en memoire
Q_SETTINGS = wrap(bytes.fromhex("00020C000000"))  # [VERIFIE] reponse recue ; sens des champs [APPLI]
Q_VERSION = wrap(bytes.fromhex("00030B000000"))   # [VERIFIE] firmware + materiel

# ---------------------------------------------------------------- sorties (code FF)
EXIT_STOP = wrap(bytes.fromhex("FF1500000000"))     # [VERIFIE]
EXIT_PREVIEW = wrap(bytes.fromhex("FF0600000000"))  # [VERIFIE]
EXIT_FILE = wrap(bytes.fromhex("FF1900000000"))     # [VERIFIE]
EXIT_RESET = wrap(bytes.fromhex("FF2000000000"))    # [VERIFIE]

# ---------------------------------------------------------------- reponses [APPLI + VERIFIE]
ERRORS = {   # champ « erreur » de l'etat ; textes repris des messages de l'appli
    2: "Arrêt d'urgence : hors limites. Refais le réglage automatique de la mise au point.",
    3: "Arrêt d'urgence : température du laser trop élevée.",
    4: "Arrêt d'urgence : la machine a peut-être été cognée ou secouée.",
    5: "Arrêt d'urgence : un objet est entré dans la zone de gravure.",
    6: "Anomalie de la machine (code 6). Éteins et rallume le laser.",
    10: "Erreur de données : recentre l'image ou baisse la précision.",
}
# Codes que l'appli officielle IGNORE (PrintStateActivity : aucun message, pas d'etat d'erreur).
# Le 1 apparait en fin de grille de test sur le LP1 Pro [VERIFIE le 23/12], sens inconnu :
# on le note dans le journal sans alerter.
SILENT_ERRORS = {1}
MODES = {1: "en gravure", 6: "au repos", 7: "en veille"}

def parse_status(p: bytes):
    """Reponse a Q_STATE : 00 | mode | etat | avancement % | puissance | vitesse | erreur | ?
    | nom (4) | temperature. [VERIFIE] sur captures et en direct (22 degres = 0x16)."""
    if len(p) < 7 or p[0] != 0x00:
        return None
    d = {"mode": p[1], "state": p[2], "pct": p[3], "power": p[4], "speed": p[5], "error": p[6]}
    if len(p) >= 12:
        d["name"] = p[8:12]
    if len(p) >= 13:
        d["temp"] = p[12]
    d["mode_text"] = MODES.get(p[1], f"mode {p[1]}")
    d["error_text"] = ERRORS.get(p[6]) if p[6] else None
    return d

def parse_version(p: bytes):
    """Reponse a Q_VERSION : 00 | firmware (2) | materiel (4) | 03. [VERIFIE] firmware 0x00C8 = 200."""
    if len(p) < 3 or p[0] != 0x00:
        return None
    fw = (p[1] << 8) | p[2]
    hw = p[3:7].hex().upper() if len(p) >= 7 else ""
    return {"firmware": fw, "hardware": hw, "model": model_from_firmware(fw)}

def parse_settings(p: bytes):
    """Reponse a Q_SETTINGS : 00 | mode libre | buzzer | apercu | apercu vectoriel | securite | 02.
    [APPLI] (noms des champs) ; reponse recue le 22/12 : 00 00 00 00 00 01 00 02."""
    if len(p) < 6 or p[0] != 0x00:
        return None
    return {"free": p[1], "buzzer": p[2], "view": p[3], "g_view": p[4], "safe": p[5]}

def parse_file_list(p: bytes):
    """Reponse a Q_FILES [EXPERIMENTAL] : 00 | n | noms (4 octets chacun) | x | 01."""
    if len(p) < 4 or p[0] != 0x00 or p[-1] != 0x01:
        return None
    body = p[2:-2]
    return [body[i:i + 4] for i in range(0, len(body) - 3, 4)]

# ---------------------------------------------------------------- cadrage
PREVIEW_POWER_DEFAULT = 2   # curseur de l'appli : 1 a 10 ; 2 observe dans la capture

def supports_preview_power(model) -> bool:
    """L'appli cache le reglage d'intensite du cadrage pour LP1, LP1 Pro et LP3
    (DeviceVersionUtil.isNotSupportLaserPreview). [VERIFIE] sans effet sur un LP1 Pro."""
    return model not in ("LP1", "LP1 Pro", "LP3")

def preview_frame(w: int, h: int, power: int = PREVIEW_POWER_DEFAULT) -> bytes:
    """Cadrage du rectangle : 02 02 W H X Y 60 04 [puissance du point] 00 00. [VERIFIE] avec 2."""
    p = max(1, min(10, int(power)))
    return wrap(bytes([0x02, 0x02]) + u16(w) + u16(h) + start_xy(w, h) + bytes([0x60, 0x04, p, 0x00, 0x00]))

def path_preview_frame(name: bytes, w: int, h: int, power: int = PREVIEW_POWER_DEFAULT, xy=None) -> bytes:
    """Apercu du TRACE d'un fichier deja envoye (« 路径预览 », BlueOrderAndTagData.previewOrder) :
    02 01 [nom:4] X Y 60 04 [puissance] 00 00. L'appli l'appelle avec custom = CUSTOM_PREVIEW_ONE
    = 60 (PreviewFragBase.orderPreviewByData, masque 55 : custom non par defaut) ; la 1re version
    envoyait 00 et ne tracait que le rectangle d'une image [VERIFIE le 23/12]. [EXPERIMENTAL]"""
    p = max(1, min(10, int(power)))
    pos = u16(xy[0]) + u16(xy[1]) if xy else start_xy(w, h)
    return wrap(bytes([0x02, 0x01]) + name + pos + bytes([0x60, 0x04, p, 0x00, 0x00]))

# ---------------------------------------------------------------- gravure
_last_names = set()

def new_file_name() -> bytes:
    """Nom de fichier comme l'appli (DataNameUtil) : 6 chiffres de l'heure en millisecondes,
    sur 4 octets, en refusant tout nom qui contiendrait AABB (en-tete de trame).
    Les 6 chiffres ne changent que tous les 1/10 s : des fichiers prepares a la suite (grille
    de test) recevaient le MEME nom et le laser regravait le premier [VERIFIE le 23/12].
    On refuse donc tout nom deja donne pendant la session (on passe au suivant)."""
    n = int(str(int(time.time() * 1000))[5:11])
    while True:
        b = n.to_bytes(4, "big")
        if "AABB" not in b.hex().upper() and b not in _last_names:
            _last_names.add(b)
            return b
        n = (n + 1) % 1000000

def print_frames(name: bytes, w: int, h: int, power: int, passes: int, depth: int = 70, firmware=None, xy=None):
    """01 | 01 | puissance | vitesse | nom | X | Y | 1A/1B | passes | type laser 01 | 00 00 | (03 precision).
    xy = (X, Y) explicite (traces places dans un cadre), sinon centrage de L x H."""
    pos = u16(xy[0]) + u16(xy[1]) if xy else start_xy(w, h)
    sp = depth_to_speed(depth, firmware)
    a = bytes([0x01, 0x01, power & 0xFF, sp]) + name + pos + bytes([0x1A, passes & 0xFF, 0x01, 0x00, 0x00, 0x03])
    b = bytes([0x01, 0x01, power & 0xFF, sp]) + name + pos + bytes([0x1B, passes & 0xFF, 0x01, 0x00, 0x00])
    return wrap(a), wrap(b)

def control_frame(state: int, job, power: int, depth: int) -> bytes:
    """Pause (state 04) et reprise (state 02) d'une gravure en cours, comme l'appli
    (PrintStateActivity.mPrintContinueOrder -> printOrderHex) :
    01 | etat | puissance | vitesse | nom | X | Y | 1B | passes | 01 | 00 00.
    [APPLI] La reprise porte puissance et vitesse : le laser les applique-t-il ? A verifier."""
    pos = u16(job["xy"][0]) + u16(job["xy"][1]) if job.get("xy") else start_xy(job["w"], job["h"])
    sp = depth_to_speed(depth)
    return wrap(bytes([0x01, state, power & 0xFF, sp]) + job["name"] + pos
                + bytes([0x1B, job.get("passes", 1) & 0xFF, 0x01, 0x00, 0x00]))

def pause_frame(job, power: int, depth: int) -> bytes:
    return control_frame(0x04, job, power, depth)

def resume_frame(job, power: int, depth: int) -> bytes:
    return control_frame(0x02, job, power, depth)

def only_zone(img: Image.Image, box) -> Image.Image:
    """Meme image, MEME TAILLE (donc meme position sur la piece), tout en blanc sauf la zone
    box = (x0, y0, x1, y1) en points. Sert a regraver une partie sans bouger la piece."""
    x0, y0, x1, y1 = [int(v) for v in box]
    x0, x1 = sorted((max(0, x0), min(img.size[0], x1))); y0, y1 = sorted((max(0, y0), min(img.size[1], y1)))
    out = Image.new("L", img.size, 255)
    if x1 > x0 and y1 > y0:
        out.paste(img.crop((x0, y0, x1, y1)), (x0, y0))
    return out

def spread(lo: int, hi: int, n: int):
    """n valeurs entieres reparties de lo a hi (bornes comprises)."""
    if n <= 1:
        return [int(round((lo + hi) / 2))]
    return [int(round(lo + (hi - lo) * i / (n - 1))) for i in range(n)]

def make_test_grid(rows, cols, p_lo, p_hi, d_lo, d_hi, cell_mm=8.0, gap_mm=3.0, labels=True):
    """Grille de test de materiau : la puissance varie selon les LIGNES, la profondeur selon les
    COLONNES. Chaque case sera gravee separement (le laser n'applique qu'un reglage par gravure),
    toutes avec une image de meme taille, donc a la meme position.
    Renvoie {"size", "cells": [{row, col, power, depth, box}], "labels": image|None, "preview": image}."""
    from PIL import ImageDraw, ImageFont
    k = POINTS_PER_MM
    left = int(9 * k) if labels else 0
    top = int(6 * k) if labels else 0
    c, g = int(cell_mm * k), int(gap_mm * k)
    w = left + cols * c + (cols - 1) * g
    h = top + rows * c + (rows - 1) * g
    if w > MAX_MM * k or h > MAX_MM * k:
        raise ValueError(f"Grille trop grande : {w / k:.0f} x {h / k:.0f} mm (100 mm max)")
    powers, depths = spread(p_lo, p_hi, rows), spread(d_lo, d_hi, cols)
    cells = []
    for r, p in enumerate(powers):
        for col, d in enumerate(depths):
            x0, y0 = left + col * (c + g), top + r * (c + g)
            cells.append({"row": r, "col": col, "power": p, "depth": d, "box": (x0, y0, x0 + c, y0 + c)})
    lab = None
    if labels:
        lab = Image.new("L", (w, h), 255); dr = ImageDraw.Draw(lab)
        try:
            font = ImageFont.truetype("arialbd.ttf", int(2.6 * k))
        except OSError:
            font = ImageFont.load_default()
        for col, d in enumerate(depths):          # profondeurs en haut des colonnes
            x = left + col * (c + g) + c / 2
            dr.text((x, top / 2), str(d), fill=0, font=font, anchor="mm")
        for r, p in enumerate(powers):            # puissances a gauche des lignes
            y = top + r * (c + g) + c / 2
            dr.text((left / 2, y), str(p), fill=0, font=font, anchor="mm")
        dr.text((left / 2, top / 2), "P\\D", fill=0, font=font, anchor="mm")
    prev = lab.copy() if lab else Image.new("L", (w, h), 255)
    pd = ImageDraw.Draw(prev)
    for cell in cells:
        pd.rectangle(cell["box"], fill=0)
    return {"size": (w, h), "cells": cells, "labels": lab, "preview": prev, "powers": powers, "depths": depths}

def cell_image(grid, cell) -> Image.Image:
    """Image pleine taille de la grille, noire uniquement sur la case donnee."""
    from PIL import ImageDraw
    im = Image.new("L", grid["size"], 255)
    x0, y0, x1, y1 = cell["box"]
    ImageDraw.Draw(im).rectangle((x0, y0, x1 - 1, y1 - 1), fill=0)
    return im

def trim_white(src: Image.Image, level: int = 250) -> Image.Image:
    """Rogne les marges blanches (points plus clairs que level) autour du dessin."""
    box = src.point(lambda v: 255 if v < level else 0).getbbox()
    return src.crop(box) if box else src

def encode_segments(img_bw: Image.Image) -> bytes:
    """Mode 40 : segments noirs (X, Y, longueur) en 2 octets chacun, parcours en SERPENTIN,
    reproduit de l'appli officielle (DataHandle.bitmapToPath) :
      - sens aller  : segments de gauche a droite, X = premier point noir ;
      - sens retour : segments de droite a gauche, X = dernier point noir + 1 ;
      - le sens ne s'inverse qu'APRES une ligne qui contient du noir ; une ligne vide
        n'emet rien et ne change pas le sens. On commence en sens aller.
    Point noir = valeur < 128 (l'image recue est deja en noir et blanc).
    Verifie contre une transposition litterale de la boucle Java (test_segments_appli.py),
    puis [VERIFIE] en gravure reelle le 23/12 (style Trait, dessin net)."""
    w, h = img_bw.size
    px = img_bw.load()
    out = bytearray()
    forward = True
    for y in range(h):
        runs = []; x = 0
        while x < w:
            if px[x, y] < 128:
                s = x
                while x < w and px[x, y] < 128:
                    x += 1
                runs.append((s, x - s))
            else:
                x += 1
        if not runs:
            continue
        seq = runs if forward else [(s + l, l) for s, l in reversed(runs)]
        for xx, l in seq:
            out += bytes([xx >> 8, xx & 0xFF, y >> 8, y & 0xFF, l >> 8, l & 0xFF])
        forward = not forward
    return bytes(out)

def _file_frames(meta: bytes, payload: bytes):
    """Trames D0 : en-tete (216 octets) puis donnees par blocs de 216, le dernier complete
    par des zeros avec sa longueur reelle (comme DataHandle.bytesToOrderData)."""
    meta = meta + bytes(CHUNK - len(meta))
    frames = [wrap(bytes([0xD0, 0x00, 0x00, CHUNK]) + meta)]
    for i, off in enumerate(range(0, len(payload), CHUNK), start=1):
        chunk = payload[off:off + CHUNK]
        frames.append(wrap(bytes([0xD0, (i >> 8) & 0xFF, i & 0xFF, len(chunk)]) + chunk + bytes(CHUNK - len(chunk))))
    return frames

def _open_file(nb_frames: int) -> bytes:
    return wrap(bytes([0x05, 0x01]) + u16(nb_frames) + bytes([0x20, 0x00]))

def build_job(img: Image.Image, power: int, passes: int, mode: int = 0x10, depth: int = 70, name=None):
    """Sequence complete pour une image deja a la taille (1 px = 1 point).
    mode 0x10 = niveaux de gris (1 octet par point) ; 0x40 = noir et blanc en segments. [VERIFIE]"""
    w, h = img.size
    name = name or new_file_name()
    if mode == 0x40:
        px = encode_segments(img)
        meta = bytes([0x40]) + u16(w) + u16(h) + name + (len(px) // 6).to_bytes(4, "big")
    else:
        px = img.tobytes()
        meta = bytes([0x10]) + u16(w) + u16(h) + name
    d0 = _file_frames(meta, px)
    pr1, pr2 = print_frames(name, w, h, power, passes, depth)
    return {"name": name, "w": w, "h": h, "mode": mode, "power": power, "depth": depth, "passes": passes,
            "head": [EXIT_RESET, _open_file(len(d0))], "d0": d0, "tail": [EXIT_FILE, pr1, pr2],
            "segments": len(px) // 6 if mode == 0x40 else 0}

LINE_START, LINE_END = 0x7FFE, 0x7FFA     # CoredataConstantsKt (32766, 32762)

def build_path_job(paths, power: int, passes: int, depth: int = 70, name=None, frame=None):
    """Fichier de TRACES (mode 30) [EXPERIMENTAL], reproduit de DataHandle.linePathToBytes :
      en-tete 30 | L(2) | H(2) | nom(4) | nb traces(2) | X(2) | Y(2) | zeros jusqu'a 216 octets ;
      puis pour chaque trace : 7FFE | nb points(2) | (x(2) y(2)) * n | 7FFA.
    paths : liste de traces, chacun une liste de points (x, y) en POINTS (1/10 mm), dans le repere
    du dessin. Comme l'appli pour LP1 / LP1 Pro (SizeSettingFragCoordinate + getCoordinateDataToCenter),
    les points sont ramenes a zero puis centres dans la zone 1000 x 1000 : ils sont ABSOLUS, et
    X, Y = (1000 - L) / 2, (1000 - H) / 2 comme pour une image. La commande de gravure est la meme.
    frame = (L, H) : les traces sont places DANS un cadre de cette taille, lui-meme centre comme une
    image de L x H (contours d'une image, case d'une grille) ; l'en-tete et la commande de gravure
    gardent la regle de l'appli : X, Y = coin haut gauche des points, L, H = leur etendue."""
    pts = [(int(round(x)), int(round(y))) for p in paths for x, y in p]
    if not pts:
        raise ValueError("Aucun tracé")
    x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
    w = max(1, max(p[0] for p in pts) - x0); h = max(1, max(p[1] for p in pts) - y0)
    if w > MAX_MM * POINTS_PER_MM or h > MAX_MM * POINTS_PER_MM:
        raise ValueError(f"Tracé trop grand : {w / 10:.0f} x {h / 10:.0f} mm (100 mm max)")
    if frame:                                  # origine du cadre, centre comme une image
        ox, oy = (1000 - frame[0]) // 2, (1000 - frame[1]) // 2
        sx, sy = ox + x0, oy + y0
    else:
        ox, oy = (1000 - w) // 2 - x0, (1000 - h) // 2 - y0
        sx, sy = (1000 - w) // 2, (1000 - h) // 2
    name = name or new_file_name()
    meta = bytes([0x30]) + u16(w) + u16(h) + name + u16(len(paths)) + u16(sx) + u16(sy)
    body = bytearray()
    for p in paths:
        body += u16(LINE_START) + u16(len(p))
        for x, y in p:
            body += u16(int(round(x)) + ox) + u16(int(round(y)) + oy)
        body += u16(LINE_END)
    d0 = _file_frames(meta, bytes(body))
    pr1, pr2 = print_frames(name, w, h, power, passes, depth, xy=(sx, sy))
    return {"name": name, "w": w, "h": h, "xy": (sx, sy), "mode": 0x30, "power": power, "depth": depth,
            "passes": passes, "head": [EXIT_RESET, _open_file(len(d0))], "d0": d0,
            "tail": [EXIT_FILE, pr1, pr2], "segments": 0, "paths": len(paths)}

# Vitesse du point lumineux pendant l'apercu d'un trace (LP1 Pro) : carre de 20 mm, 20 tours
# (1 600 mm) parcourus en 46,8 s au chronometre [VERIFIE le 23/12, une mesure] -> ~34 mm/s.
PREVIEW_SPEED_MM_S = 34.2

def path_length_mm(paths) -> float:
    """Longueur totale des traces (points en 1/10 mm), sans les sauts entre traces."""
    tot = 0.0
    for p in paths:
        for (x0, y0), (x1, y1) in zip(p, p[1:]):
            tot += ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
    return tot / POINTS_PER_MM

def preview_loop_paths(paths, loops: int = 20):
    """Traces pour l'APERCU continu : chaque trace ouvert devient un aller-retour, et le tout est
    repete `loops` fois en UN SEUL trace, pour que le point lumineux tourne sans pause (une commande
    d'apercu = un seul passage). Ce fichier ne sert qu'a l'apercu : il n'est JAMAIS grave."""
    one = []
    for p in paths:
        p = [tuple(q) for q in p]
        loop = p if p[0] == p[-1] else p + p[-2::-1]       # ferme : tel quel ; ouvert : aller-retour
        one += loop if not one else loop[1:] if one[-1] == loop[0] else loop
    rep = list(one)
    for _ in range(max(1, loops) - 1):
        rep += one[1:] if one[-1] == one[0] else one
    return [rep]

# ---------------------------------------------------------------- contours (image -> traces)
def _rdp(pts, tol):
    """Simplification de Ramer-Douglas-Peucker (garde les deux extremites)."""
    if len(pts) < 3:
        return list(pts)
    keep = [False] * len(pts); keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (ax, ay), (bx, by) = pts[a], pts[b]
        dx, dy = bx - ax, by - ay
        n = (dx * dx + dy * dy) ** 0.5
        best, idx = -1.0, -1
        for i in range(a + 1, b):
            px, py = pts[i]
            d = abs(dy * (px - ax) - dx * (py - ay)) / n if n else ((px - ax) ** 2 + (py - ay) ** 2) ** 0.5
            if d > best:
                best, idx = d, i
        if idx > 0 and best > tol:
            keep[idx] = True
            stack += [(a, idx), (idx, b)]
    return [p for p, k in zip(pts, keep) if k]

def trace_contours(img: Image.Image, tolerance: float = 0.8, min_len: float = 6.0):
    """Contours des formes noires (valeur < 128) d'une image a la taille de gravure (1 px = 1 point).
    Suit le BORD des pixels (coins de pixels, coordonnees 0..L et 0..H) : un trait epais donne ses deux
    bords, une lettre « o » son tour et son trou ; deux pixels qui ne se touchent que par un coin
    restent deux contours separes (pas de pont d'epaisseur nulle).
    Chaque contour est ferme (dernier point = premier), simplifie (marches d'escalier -> droites, ecart
    maximal `tolerance` points) ; ceux de longueur < min_len points (poussieres) sont ecartes.
    Les contours sont ordonnes pour limiter les deplacements a vide. Renvoie une liste de traces."""
    w, h = img.size
    data = img.convert("L").tobytes()
    blk = [bytes(1 if v < 128 else 0 for v in data[y * w:(y + 1) * w]) for y in range(h)]
    empty = bytes(w)
    out = {}                                   # sommet -> sommets suivants (noir toujours a DROITE)
    def add(a, b):
        out.setdefault(a, []).append(b)
    for y in range(h):
        row = blk[y]
        if not any(row):
            continue
        up = blk[y - 1] if y > 0 else empty
        dn = blk[y + 1] if y + 1 < h else empty
        for x in range(w):
            if not row[x]:
                continue
            if not up[x]:
                add((x, y), (x + 1, y))
            if x + 1 >= w or not row[x + 1]:
                add((x + 1, y), (x + 1, y + 1))
            if not dn[x]:
                add((x + 1, y + 1), (x, y + 1))
            if x == 0 or not row[x - 1]:
                add((x, y + 1), (x, y))
    loops = []
    while out:
        v0 = next(iter(out)); v = v0; d = None; pts = [v0]
        while True:
            nxt = out[v]
            if len(nxt) == 1 or d is None:
                e = nxt[0]
            else:                              # sommet ambigu (coins qui se touchent) : tourner a droite
                right = (v[0] - d[1], v[1] + d[0])
                e = right if right in nxt else nxt[0]
            nxt.remove(e)
            if not nxt:
                del out[v]
            d = (e[0] - v[0], e[1] - v[1]); v = e
            pts.append(v)
            if v == v0 or v not in out:
                break
        # retire les points alignes, puis simplifie
        c = [pts[0]]
        for i in range(1, len(pts) - 1):
            (ax, ay), (bx, by), (cx, cy) = c[-1], pts[i], pts[i + 1]
            if (bx - ax) * (cy - by) != (by - ay) * (cx - bx):
                c.append(pts[i])
        c.append(pts[-1])
        c = _rdp(c, tolerance)
        if len(c) >= 3 and path_length_mm([c]) * POINTS_PER_MM >= min_len:
            loops.append(c)
    # ordre : le plus proche du point courant, en commencant chaque contour au sommet le plus proche
    res, cur = [], (0, 0)
    while loops:
        best = None
        for li, lp in enumerate(loops):
            for pi, p in enumerate(lp[:-1]):
                dd = (p[0] - cur[0]) ** 2 + (p[1] - cur[1]) ** 2
                if best is None or dd < best[0]:
                    best = (dd, li, pi)
        _, li, pi = best
        lp = loops.pop(li)
        if pi:
            lp = lp[pi:-1] + lp[:pi + 1]
        res.append(lp); cur = lp[-1]
    return res

# Le LP1 Pro rate le DEBUT d'un trace (~5 a 9 mm sur un cercle de 30 mm, depart a droite comme a
# gauche) [VERIFIE le 23/12] : on prolonge chaque trace FERME sur son propre debut pour le regraver.
DEFAULT_OVERLAP_MM = 12.0

def overlap_paths(paths, mm: float = DEFAULT_OVERLAP_MM):
    """Prolonge chaque trace ferme (dernier point = premier) en repassant sur ses `mm` premiers
    millimetres, en refaisant le tour AUTANT DE FOIS qu'il le faut : un contour plus court que la
    repasse (point du « i », 6 mm) etait limite a un tour de plus et restait rate [VERIFIE le 23/12].
    Les traces ouverts sont laisses tels quels."""
    lim = mm * POINTS_PER_MM
    res = []
    for p in paths:
        p = [tuple(q) for q in p]
        if mm <= 0 or len(p) < 3 or p[0] != p[-1] or path_length_mm([p]) <= 0:
            res.append(p); continue
        ext, done = list(p), 0.0
        while done < lim:
            for (x0, y0), (x1, y1) in zip(p, p[1:]):
                seg = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
                if done + seg >= lim:
                    t = (lim - done) / seg if seg else 0
                    ext.append((round(x0 + (x1 - x0) * t), round(y0 + (y1 - y0) * t)))
                    done = lim
                    break
                ext.append((x1, y1)); done += seg
        res.append(ext)
    return res

def contour_preview_job(paths, power=50, depth=50, target_s: float = 6.0, max_points: int = 3000, frame=None):
    """Fichier d'APERCU continu (jamais grave) : le trace repete pour durer ~target_s secondes au
    rythme du point lumineux, sans depasser max_points points (envoi rapide). Renvoie (job, duree
    d'un passage complet du fichier en s). COURT (6 s, pas 20) : a l'arret du cadrage, le laser
    finit son fichier en cours et refuse un nouvel envoi pendant ce temps [VERIFIE le 23/12 :
    3 refus de suite en changeant d'image pendant un cadrage continu]."""
    one = path_length_mm(paths) / PREVIEW_SPEED_MM_S
    npts = sum(len(p) for p in paths) + 1
    loops = max(1, min(int(target_s / max(one, 0.1)), max_points // npts))
    pl = preview_loop_paths(paths, loops)
    return build_path_job(pl, power, 1, depth, frame=frame), path_length_mm(pl) / PREVIEW_SPEED_MM_S

# ---------------------------------------------------------------- calibration (grille + avis humain)
VERDICTS = ("bien", "partiel", "rien", "trop")   # trop = traverse ou brule

def brushed_along(path, strokes, step: float = 1.0):
    """Echantillonne le trace tous les `step` points et dit, pour chaque echantillon, s'il est sous
    le pinceau. strokes = [(x, y, rayon)] en points. Renvoie [(distance_en_points, marque)]."""
    out, dist = [], 0.0
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        seg = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        n = max(1, int(seg / step))
        for i in range(n):
            t = i / n
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            hit = any((x - sx) ** 2 + (y - sy) ** 2 <= r * r for sx, sy, r in strokes)
            out.append((dist + seg * t, hit))
        dist += seg
    return out

def miss_stats(path, strokes):
    """Manque au DEPART (marques continues depuis le debut du trace, 1 mm de tolerance au premier
    point) et manques AILLEURS, en mm, plus la longueur du trace."""
    s = brushed_along(path, strokes)
    total = path_length_mm([path])
    start = 0.0
    if s and any(hit for d, hit in s if d <= POINTS_PER_MM):
        for d, hit in s:
            if hit:
                start = d
            elif d > start + POINTS_PER_MM:   # trou de plus de 1 mm : fin du manque de depart
                break
        start = min(total, start / POINTS_PER_MM + 0.1)
    elsewhere = sum(1 for d, hit in s if hit and d / POINTS_PER_MM > start) * (total / max(1, len(s)))
    return {"start_mm": round(start, 1), "other_mm": round(elsewhere, 1), "length_mm": round(total, 1)}

def energy(power, depth):
    """Energie relative deposee par mm : puissance / vitesse (vitesse = 100 - profondeur)."""
    return power / depth_to_speed(depth)

def analyze_calibration(cells, overlap_used: float = 0.0, preferred=None):
    """cells = [{power, depth, verdict, start_mm, other_mm, length_mm}] (une par case de la grille).
    Renvoie {power, depth, overlap, model, quality: [...], random: [...], new_grid, notes: [...]}.
    Regles :
      - qualite d'une case : 'trop' si traverse/brule ; 'rien' ; 'faible' si des manques AILLEURS
        qu'au depart couvrent plus de 15 % du trace (ou partiel sans pinceau) ; sinon 'bonne'
        (le manque du depart est systematique : il se regle par la repasse, pas par l'energie) ;
      - rate AU HASARD : case 'rien'/'faible' alors qu'une case de plus faible energie est
        'bonne' ou 'trop' -> ignoree pour le conseil d'energie ;
      - reglage conseille : la case choisie par l'utilisateur (preferred) si elle est 'bonne' ; sinon,
        parmi les cases 'bonnes' au-dessus de toute case 'rien'/'faible' non aleatoire, la plus douce
        ayant au moins 15 % d'energie de MARGE sur la plus faible reussie (sinon la plus forte
        reussie) ; si aucune, nouvelle grille entre la plus forte case faible et la plus faible trop ;
      - repasse : manque au depart des cases gravees. Si le manque varie comme la vitesse (temps
        d'allumage), repasse = temps x vitesse du reglage conseille ; sinon distance fixe ;
        + 2 mm de marge, + la repasse deja utilisee pendant la grille (elle masquait une partie)."""
    q = []
    for c in cells:
        v = c.get("verdict", "bien")
        L = max(c.get("length_mm", 1), 1)
        weak = c.get("other_mm", 0) > 0.15 * L or (v == "partiel" and not
               c.get("other_mm", 0) and not c.get("start_mm", 0))
        # trace peint presque en entier (> 80 %) : c'est « rien », pas un debut rate de 30 mm
        # (cas reel du 23/12 : case peinte en entier en partant de la fleche)
        nothing = v == "rien" or (v != "trop" and c.get("start_mm", 0) + c.get("other_mm", 0) > 0.8 * L)
        q.append("trop" if v == "trop" else "rien" if nothing else "faible" if weak else "bonne")
    E = [energy(c["power"], c["depth"]) for c in cells]
    rnd = [i for i, k in enumerate(q) if k in ("rien", "faible")
           and any(E[j] < E[i] and q[j] in ("bonne", "trop") for j in range(len(cells)))]
    real_low = [E[i] for i, k in enumerate(q) if k in ("rien", "faible") and i not in rnd]
    floor = max(real_low) if real_low else -1
    good = sorted((E[i], i) for i, k in enumerate(q) if k == "bonne" and E[i] > floor)
    res = {"quality": q, "random": rnd, "notes": [], "new_grid": None, "power": None, "depth": None}
    if preferred is not None and q[preferred] == "bonne":
        i = preferred
        res["power"], res["depth"], res["cell"] = cells[i]["power"], cells[i]["depth"], i
        res["notes"].append(f"Réglage retenu : case {i + 1} (ton choix), puissance {cells[i]['power']} %, "
                            f"profondeur {cells[i]['depth']} %.")
    elif good:
        margin = [g for g in good if g[0] >= good[0][0] * 1.15]
        i = (margin[0] if margin else good[-1])[1]
        res["power"], res["depth"], res["cell"] = cells[i]["power"], cells[i]["depth"], i
        res["notes"].append(f"Réglage conseillé : case {i + 1}, puissance {cells[i]['power']} %, "
                            f"profondeur {cells[i]['depth']} % (réussie, avec une marge sur la plus "
                            f"faible case réussie, la {good[0][1] + 1}).")
        if preferred is not None:
            res["notes"].append(f"La case {preferred + 1} que tu as choisie n'est pas notée « bien » : "
                                "conseil automatique à la place.")
    else:
        hi_low = [i for i, k in enumerate(q) if k in ("rien", "faible") and i not in rnd]
        lo_top = [i for i, k in enumerate(q) if k == "trop"]
        a = max(hi_low, key=lambda i: E[i]) if hi_low else None
        b = min(lo_top, key=lambda i: E[i]) if lo_top else None
        if a is not None and b is not None:
            res["new_grid"] = {"p_lo": min(cells[a]["power"], cells[b]["power"]),
                               "p_hi": max(cells[a]["power"], cells[b]["power"]),
                               "d_lo": min(cells[a]["depth"], cells[b]["depth"]),
                               "d_hi": max(cells[a]["depth"], cells[b]["depth"])}
            res["notes"].append("Aucune case réussie : refais une grille resserrée entre la case "
                                f"{a + 1} (trop faible) et la case {b + 1} (trop forte).")
        elif b is not None:
            res["notes"].append("Toutes les cases sont trop fortes : refais une grille plus douce.")
        else:
            res["notes"].append("Aucune case n'a assez marqué : refais une grille plus forte.")
    if rnd:
        res["notes"].append("Ratés au hasard (ignorés pour le réglage) : case(s) "
                            + ", ".join(str(i + 1) for i in rnd) + ". Le laser saute parfois un tracé : "
                            "« Correction des ratés » permet de les reprendre.")
    # repasse du debut
    st = [(cells[i]["start_mm"], depth_to_speed(cells[i]["depth"])) for i in range(len(cells))
          if q[i] in ("bonne", "trop", "faible") and i not in rnd and cells[i].get("start_mm", 0) > 0]
    res["overlap"], res["model"] = 0.0, None
    if st:
        L = [s for s, _ in st]; T = [s / v for s, v in st]
        def cv(xs):
            m = sum(xs) / len(xs)
            return (sum((x - m) ** 2 for x in xs) / len(xs)) ** 0.5 / m if m else 0
        speeds = {v for _, v in st}
        target = depth_to_speed(res["depth"]) if res["depth"] else max(speeds)
        if len(speeds) > 1 and cv(T) < 0.8 * cv(L):
            res["model"] = "temps"
            base = max(T) * target
            res["notes"].append(f"Début raté proportionnel à la vitesse : c'est un temps d'allumage "
                                f"(repasse calculée pour la vitesse conseillée).")
        else:
            res["model"] = "distance"
            base = max(L)
            res["notes"].append(f"Début raté de {min(L):g} à {max(L):g} mm, sans lien net avec la vitesse : "
                                f"distance fixe.")
        res["overlap"] = float(min(50, -(-(base + overlap_used + 2.0) // 1)))   # arrondi au-dessus
        res["notes"].append(f"Repasse du début conseillée : {res['overlap']:g} mm"
                            + (f" (dont {overlap_used:g} mm déjà utilisés pendant la grille)" if overlap_used else "")
                            + ".")
    else:
        res["notes"].append("Aucun début raté signalé : pas de repasse nécessaire.")
    return res

# ---------------------------------------------------------------- correction des rates
def _point_at(path, cum, d):
    """Point a la distance d (en points) le long du trace ; cum = distances cumulees des sommets."""
    for i in range(1, len(path)):
        if cum[i] >= d:
            seg = cum[i] - cum[i - 1]
            t = (d - cum[i - 1]) / seg if seg else 0
            (x0, y0), (x1, y1) = path[i - 1], path[i]
            return (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
    return path[-1]

def _sub_path(path, cum, a, b):
    """Morceau du trace entre les distances a et b (a < b, dans [0, longueur])."""
    pts = [_point_at(path, cum, a)]
    pts += [path[i] for i in range(len(path)) if a < cum[i] < b]
    pts.append(_point_at(path, cum, b))
    return [(round(x), round(y)) for x, y in pts]

def brushed_pieces(paths, strokes, pad_mm: float = 1.0):
    """Morceaux des traces recouverts par le pinceau (strokes = [(x, y, rayon)] en points), allonges
    de pad_mm de chaque cote. Sur un trace ferme, un morceau qui passe par le point de depart reste
    d'un seul tenant. Renvoie une liste de traces OUVERTS."""
    pad = pad_mm * POINTS_PER_MM
    out = []
    for p in paths:
        if len(p) < 2 or not strokes:
            continue
        cum = [0.0]
        for (x0, y0), (x1, y1) in zip(p, p[1:]):
            cum.append(cum[-1] + ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5)
        total = cum[-1]
        if total <= 0:
            continue
        s = brushed_along(p, strokes)
        runs, cur = [], None
        for d, hit in s:
            if hit:
                cur = [d, d] if cur is None else [cur[0], d]
            elif cur is not None and d - cur[1] > 2:
                runs.append(cur); cur = None
        if cur is not None:
            runs.append(cur)
        if not runs:
            continue
        closed = p[0] == p[-1]
        if closed and len(runs) > 1 and runs[0][0] <= 2 and runs[-1][1] >= total - 3:
            last = runs.pop(); first = runs.pop(0)        # morceau a cheval sur le depart
            a, b = last[0] - pad, first[1] + pad
            out.append(_sub_path(p, cum, max(0, a), total) + _sub_path(p, cum, 0, min(total, b))[1:])
        for a, b in runs:
            a, b = a - pad, b + pad
            if closed and a < 0:                           # deborde avant le depart : on reprend la fin
                out.append(_sub_path(p, cum, total + a, total) + _sub_path(p, cum, 0, min(total, b))[1:])
            elif closed and b > total:
                out.append(_sub_path(p, cum, max(0, a), total) + _sub_path(p, cum, 0, b - total)[1:])
            else:
                out.append(_sub_path(p, cum, max(0, a), min(total, b)))
    return [q for q in out if len(q) >= 2]

def _walk(path, cum, start, length):
    """Trace qui part de la distance `start` et parcourt `length` points le long d'un trace FERME,
    en faisant le tour autant de fois qu'il le faut."""
    total = cum[-1]
    s = start % total
    pts = [_point_at(path, cum, s)]
    lap, end = 0.0, s + length
    while True:
        for i in range(1, len(path)):
            d = cum[i] + lap
            if d <= s:
                continue
            if d >= end:
                pts.append(_point_at(path, cum, end - lap))
                return [(round(x), round(y)) for x, y in pts]
            pts.append(path[i])
        lap += total

def correction_paths(paths, strokes, lead_mm: float, pad_mm: float = 1.0, merge_mm: float = 2.0):
    """Correction des rates. Renvoie (morceaux peints a montrer, traces a graver).
    Morceaux peints : parties des traces sous le pinceau, allongees de pad_mm, et REGROUPEES si
    moins de merge_mm les separent (deux touches de pinceau sur une petite boucle = un morceau).
    Trace a graver, sur un contour ferme : on prend de l'ELAN sur `lead_mm` du trait deja grave
    AVANT le morceau (le laser rate le debut d'un trace : ce debut tombe sur du deja grave), puis le
    morceau UNE fois ; si le morceau + l'elan couvrent toute la boucle : la boucle entiere d'un trait,
    avec la repasse. (L'aller-retour sur place repassait 4-5 fois et percait le papier [VERIFIE].)
    Trace ouvert : elan vers l'arriere si la place existe, sinon aller-retour."""
    step = 1.0
    pad, gap, lead = pad_mm * POINTS_PER_MM, merge_mm * POINTS_PER_MM, lead_mm * POINTS_PER_MM
    show, burn = [], []
    for p in paths:
        if len(p) < 2 or not strokes:
            continue
        cum = [0.0]
        for (x0, y0), (x1, y1) in zip(p, p[1:]):
            cum.append(cum[-1] + ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5)
        total = cum[-1]
        if total <= 0:
            continue
        closed = p[0] == p[-1]
        n = max(1, int(total / step))
        hit = []
        for i in range(n):
            x, y = _point_at(p, cum, i * step)
            hit.append(any((x - sx) ** 2 + (y - sy) ** 2 <= r * r for sx, sy, r in strokes))
        if not any(hit):
            continue
        # elargir (pad) puis boucher les petits trous (merge), en tenant compte du tour complet
        k_pad, k_gap = int(pad / step), int(gap / step)
        cov = [False] * n
        for i, h in enumerate(hit):
            if h:
                for j in range(i - k_pad, i + k_pad + 1):
                    if closed:
                        cov[j % n] = True
                    elif 0 <= j < n:
                        cov[j] = True
        def runs_of(c):
            if all(c):
                return [(0, n)]
            if closed:                          # commencer juste apres un trou
                o = c.index(False)
                c2 = c[o:] + c[:o]
            else:
                o, c2 = 0, c
            rs, i = [], 0
            while i < n:
                if c2[i]:
                    j = i
                    while j < n and c2[j]:
                        j += 1
                    rs.append((i + o, j - i)); i = j
                else:
                    i += 1
            return rs
        rs = runs_of(cov)
        if len(rs) > 1:                         # boucher les trous de moins de merge_mm
            for (s1, l1), (s2, l2) in zip(rs, rs[1:] + ([(rs[0][0] + n, rs[0][1])] if closed else [])):
                if 0 < s2 - (s1 + l1) <= k_gap:
                    for j in range(s1 + l1, s2):
                        cov[j % n] = True
            rs = runs_of(cov)
        for s, l in rs:
            a, length = s * step, l * step
            if closed:
                show.append(_walk(p, cum, a, length))
                if length + lead >= total:      # presque toute la boucle : la boucle entiere + repasse
                    burn.append(_walk(p, cum, a, total + lead))
                else:
                    burn.append(_walk(p, cum, a - lead, length + lead))
            else:
                b = min(total, a + length)
                show.append(_sub_path(p, cum, a, b))
                if a >= lead:
                    burn.append(_sub_path(p, cum, a - lead, b))
                else:
                    burn.append(pingpong(_sub_path(p, cum, a, b), lead_mm))
    return [q for q in show if len(q) >= 2], [q for q in burn if len(q) >= 2]

def pingpong(piece, extra_mm: float):
    """Aller-retour sur un morceau, repete jusqu'a couvrir sa longueur + extra_mm (le laser rate le
    debut du trace : ce qui est rate a l'aller est regrave au retour). Au moins un aller-retour."""
    L = path_length_mm([piece]) * POINTS_PER_MM
    if L <= 0:
        return list(piece)
    target = max(2 * L, L + extra_mm * POINTS_PER_MM)
    back = piece[::-1]
    seq, done, fwd = [piece[0]], 0.0, True
    while done < target - 1e-6:
        p = piece if fwd else back
        for (x0, y0), (x1, y1) in zip(p, p[1:]):
            seg = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
            if done + seg >= target:
                t = (target - done) / seg if seg else 0
                seq.append((round(x0 + (x1 - x0) * t), round(y0 + (y1 - y0) * t)))
                done = target
                break
            seq.append((x1, y1)); done += seg
        fwd = not fwd
    return seq

def correction_advice(history, material=None):
    """Conseil pour les prochaines gravures, d'apres les corrections passees (calibrations a part).
    history = [{material, power, depth, length_mm, missed_mm, passes: [{power, depth, result}]}],
    result = 'corrige' / 'partiel' / 'rien'. Renvoie (texte, {power, depth} ou None)."""
    hs = [h for h in history if material is None or h.get("material") == material]
    if not hs:
        return "Pas encore de correction enregistrée pour ce matériau.", None
    tot = sum(h.get("length_mm", 0) for h in hs) or 1
    miss = sum(h.get("missed_mm", 0) for h in hs)
    rate = 100 * miss / tot
    fixed = [(h, p) for h in hs for p in h.get("passes", []) if p.get("result") == "corrige"]
    txt = f"Sur {len(hs)} gravure(s), {rate:.1f} % du tracé raté en moyenne."
    if len(hs) < 3:
        txt += " (À confirmer : moins de 3 gravures corrigées.)"
    if not fixed:
        return txt + " Aucune passe n'a encore tout corrigé : pas de conseil de réglage.", None
    up = [(energy(p["power"], p["depth"]) / energy(h["power"], h["depth"]), p) for h, p in fixed]
    stronger = [(k, p) for k, p in up if k > 1.05]
    if len(stronger) * 2 <= len(up):
        return (txt + " Les ratés se corrigent au MÊME réglage : ce sont des ratés au hasard du laser, "
                      "garde ton réglage et utilise la correction."), None
    k, p = sorted(stronger, key=lambda kp: kp[0])[len(stronger) // 2]
    return (txt + f" Les ratés ne partent qu'avec plus d'énergie (environ +{100 * (k - 1):.0f} %) : pour tes "
                  f"prochaines gravures, essaie puissance {p['power']} %, profondeur {p['depth']} %."), \
        {"power": p["power"], "depth": p["depth"]}

# Vitesse de gravure des traces : inconnue au depart, mesuree a la 1re gravure. Modele :
# mm/s = K x vitesse (vitesse = 100 - profondeur). K par defaut = supposition, affinee ensuite.
DEFAULT_PATH_K = 0.25

def build_upload_only(job):
    """Variante sans les commandes de gravure : sert au cadrage au contour [EXPERIMENTAL]."""
    return dict(job, tail=[EXIT_FILE])

def build_gcode_job(gcode_text: str, w: int, h: int, power: int, passes: int, depth: int = 70, name=None):
    """Fichier G-code [EXPERIMENTAL] (DataHandle.gCodeDataToBytes) : en-tete 20 | 00 00 00 00 | nom
    | zeros, puis le texte G-code tel quel. ATTENTION : l'appli adapte le G-code (echelle, origine)
    avant l'envoi ; cette adaptation n'est pas reproduite. Ne pas utiliser sans capture de reference."""
    name = name or new_file_name()
    meta = bytes([0x20]) + bytes(4) + name
    d0 = _file_frames(meta, gcode_text.encode("utf-8"))
    pr1, pr2 = print_frames(name, w, h, power, passes, depth)
    return {"name": name, "w": w, "h": h, "mode": 0x20,
            "head": [EXIT_RESET, _open_file(len(d0))], "d0": d0, "tail": [EXIT_FILE, pr1, pr2], "segments": 0}

# Garde-fous : on doit retrouver a l'identique les trames capturees avec l'appli officielle
assert preview_frame(75, 100).hex().upper() == "AABB110202004B006401CE01C2600402000002AB"
assert _open_file(36).hex().upper() == "AABB08050100242000004A"
assert print_frames(bytes.fromhex("0009F499"), 75, 100, 0x64, 2, 70, 200)[0][3:-2].hex().upper() == "0101641E0009F49901CE01C21A0201000003"
assert depth_to_speed(70, 200) == 0x1E and depth_to_speed(100, 200) == 1 and depth_to_speed(1, 200) == 100
assert parse_version(bytes.fromhex("0000C801239CC603"))["model"] == "LP1 Pro"
assert parse_status(bytes.fromhex("0006FF00641E00000009F49916"))["temp"] == 22
# pause / reprise = forme exacte de printOrderHex (sans l'octet de precision)
_j = {"name": bytes.fromhex("0009F499"), "w": 75, "h": 100, "passes": 2}
assert pause_frame(_j, 100, 70)[3:-2].hex().upper() == "0104641E0009F49901CE01C21B02010000"
assert resume_frame(_j, 100, 70)[3:-2].hex().upper() == "0102641E0009F49901CE01C21B02010000"

# ---------------------------------------------------------------- image
def load_image(path: str) -> Image.Image:
    return ImageOps.exif_transpose(Image.open(path)).convert("L")

def size_px(src: Image.Image, side: str, mm: float):
    """side = 'w' ou 'h' : taille saisie en mm, l'autre cote garde les proportions."""
    sw, sh = src.size
    if side == "w":
        w_mm = mm; h_mm = mm * sh / sw
    else:
        h_mm = mm; w_mm = mm * sw / sh
    w = max(1, round(w_mm * POINTS_PER_MM)); h = max(1, round(h_mm * POINTS_PER_MM))
    return w, h, w_mm, h_mm

STYLES = {                 # nom affiche -> (mode protocole, description)
    "Gris":   (0x10, "Niveaux de gris : 1 octet par point (peu lisible sur le LP1)"),
    "Trait":  (0x40, "Noir et blanc par seuil : texte, logos, dessins"),
    "Tramé":  (0x40, "Photo en points noirs plus ou moins serrés (tramage)"),
    "Crayon": (0x40, "Seulement les contours de l'image"),
    "Tampon": (0x40, "Trait inversé et en miroir, pour un tampon encreur"),
    "Contour": (0x30, "Le laser suit le bord des formes noires en lignes (tracés, vectoriel)"),
}

def render(src: Image.Image, w: int, h: int, brightness=1.0, contrast=1.0, invert=False,
           style="Gris", threshold=128) -> Image.Image:
    from PIL import ImageFilter
    im = src.resize((w, h), Image.LANCZOS)
    if brightness != 1.0:
        im = ImageEnhance.Brightness(im).enhance(brightness)
    if contrast != 1.0:
        im = ImageEnhance.Contrast(im).enhance(contrast)
    if style == "Crayon":
        edges = im.filter(ImageFilter.FIND_EDGES)
        im = ImageOps.invert(edges)                       # contours sombres sur fond blanc
    if invert:
        im = ImageOps.invert(im)
    if style in ("Trait", "Crayon", "Tampon", "Contour"):
        im = im.point(lambda v: 0 if v < threshold else 255)
    elif style == "Tramé":
        im = im.convert("1").convert("L")                 # Floyd-Steinberg
    if style == "Tampon":
        im = ImageOps.mirror(ImageOps.invert(im))
    return im

# ---------------------------------------------------------------- serie (plusieurs images, meme gabarit)
ALIGNS = ("centré", "gauche", "droite")

def ink_box(img: Image.Image, level: int = 128):
    """Cadre de l'ENCRE (points plus sombres que level) d'une image, en pixels ; None si vide."""
    return img.convert("L").point(lambda v: 255 if v < level else 0).getbbox()

def series_layout(sizes_px, height_mm: float, align: str = "centré", ink=None):
    """Serie d'images gravees au MEME endroit (gabarit) : chaque image est mise a height_mm de haut
    (meme echelle si elles ont la meme hauteur en pixels, cas des dessins d'une meme planche).
    Pour l'alignement a gauche ou a droite, chaque image est completee de BLANC (du cote oppose)
    jusqu'a la largeur de la plus grande : toutes ont alors la meme largeur, donc la meme position
    sous le laser (qui centre toujours), et le dessin commence (ou finit) au meme endroit.
    ink = [cadre de l'encre de chaque image, en pixels] (facultatif) : on calcule alors ou l'encre
    tombe SOUS LE LASER (mm, origine = centre de la zone, y vers le bas), quel dessin monte ou
    descend le plus (« plus haute » : jambage du p, du y...) et l'ENVELOPPE de toute la serie,
    le rectangle que n'importe quelle image de la serie peut toucher.
    Renvoie {"items": [{w_mm, h_mm, pad_left, pad_right, ink_mm}], "max_mm", "min_i", "max_i",
    "tall_i", "envelope"}."""
    items = []
    for w, h in sizes_px:
        k = height_mm / h                       # mm par pixel de cette image
        items.append({"w_mm": w * k, "h_mm": height_mm, "k": k, "w": w, "h": h})
    W = max(i["w_mm"] for i in items)
    for it in items:
        extra = round((W - it["w_mm"]) / it["k"])   # pixels de blanc a ajouter
        it["pad_left"] = extra if align == "droite" else 0
        it["pad_right"] = extra if align == "gauche" else 0
    ws = [i["w_mm"] for i in items]
    res = {"items": items, "max_mm": W, "min_i": ws.index(min(ws)), "max_i": ws.index(max(ws)),
           "tall_i": None, "envelope": None}
    if ink:
        env = None
        for it, b in zip(items, ink):
            if not b:
                it["ink_mm"] = None; continue
            k, pw = it["k"], it["w"] + it["pad_left"] + it["pad_right"]
            x0, y0, x1, y1 = b
            box = ((x0 + it["pad_left"] - pw / 2) * k, (y0 - it["h"] / 2) * k,
                   (x1 + it["pad_left"] - pw / 2) * k, (y1 - it["h"] / 2) * k)
            it["ink_mm"] = box
            env = box if env is None else (min(env[0], box[0]), min(env[1], box[1]),
                                           max(env[2], box[2]), max(env[3], box[3]))
        hs = [(it["ink_mm"][3] - it["ink_mm"][1]) if it.get("ink_mm") else -1 for it in items]
        res["tall_i"] = hs.index(max(hs)); res["envelope"] = env
    return res

def envelope_preview_paths(env):
    """Rectangle de l'enveloppe (mm, origine au centre) en traces + le cadre qui le place sous le
    laser : (paths en points, frame) pour contour_preview_job."""
    k = POINTS_PER_MM
    fw = int(2 * max(abs(env[0]), abs(env[2])) * k) + 2
    fh = int(2 * max(abs(env[1]), abs(env[3])) * k) + 2
    x0, y0 = round(env[0] * k + fw / 2), round(env[1] * k + fh / 2)
    x1, y1 = round(env[2] * k + fw / 2), round(env[3] * k + fh / 2)
    return [[(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]], (fw, fh)

def pad_image(img: Image.Image, left: int, right: int) -> Image.Image:
    """Complete l'image de blanc a gauche et a droite (alignement d'une serie)."""
    if not left and not right:
        return img
    out = Image.new("L", (img.size[0] + left + right, img.size[1]), 255)
    out.paste(img, (left, 0))
    return out

# ---------------------------------------------------------------- estimation
DEFAULT_RATE_PX_S = 122.0   # mesure le 22/12 : 67 500 points, 1 passe, 100 % = 554 s

def estimate_seconds(w: int, h: int, passes: int, rate=DEFAULT_RATE_PX_S) -> float:
    return w * h * passes / rate

def fmt_duration(s: float) -> str:
    s = int(round(s))
    if s < 60:
        return f"{s} s"
    m, s = divmod(s, 60)
    if m < 60:
        return f"{m} min {s:02d} s"
    h, m = divmod(m, 60)
    return f"{h} h {m:02d} min"
