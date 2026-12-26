"""Essai du mode TRACES (vectoriel, mode 30) [EXPERIMENTAL] : le laser suit des lignes au lieu de
balayer une image. Fermer l'application du graveur avant (une seule connexion a la fois).

  python essai_vectoriel.py carre --simulation          # prepare sans rien envoyer
  python essai_vectoriel.py carre --cadrage 15           # trace le cadre 15 s, puis demande
  python essai_vectoriel.py diagonale --apercu 15        # suit le TRACE 15 s sans graver, puis demande
  python essai_vectoriel.py carre --apercu 60 --tours 20 # apercu continu : 20 tours d'un seul trait
  python essai_vectoriel.py carre --puissance 90 --profondeur 60
  python essai_vectoriel.py diagonale --taille 20
  python essai_vectoriel.py carre+diagonale

Formes (taille = cote en mm) :
  carre            un carre ferme (5 points, le dernier = le premier)
  diagonale        un trait du coin haut gauche au coin bas droit
  carre+diagonale  les deux, en 2 traces dans le meme fichier
  rond             un cercle (diametre = taille)
  texte            les contours d'un mot (--texte, largeur = taille)
  image            les contours des formes noires d'une image (--fichier, largeur = taille)
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import argparse, asyncio, json, os, sys, time
import lp1core as core
from lp1device import LP1Device

def shape(kind, mm, fichier=None, texte="Bonjour", depart=0.0):
    import math
    from PIL import Image, ImageDraw, ImageFont
    s = int(round(mm * core.POINTS_PER_MM))
    if kind == "rond":                         # cercle de 120 cotes (bien plus fin que le laser)
        r = s / 2; a0 = math.radians(depart)   # depart : 0 = a droite, 90 = en bas, 180 = a gauche
        return [[(round(r + r * math.cos(a0 + 2 * math.pi * i / 120)), round(r + r * math.sin(a0 + 2 * math.pi * i / 120)))
                 for i in range(121)]]
    if kind in ("texte", "image"):             # contours des formes noires, comme dans l'appli
        if kind == "texte":
            src = Image.new("L", (len(texte) * 140 + 40, 220), 255)
            ImageDraw.Draw(src).text((20, 20), texte, fill=0, font=ImageFont.truetype("arialbd.ttf", 160))
        else:
            src = core.load_image(fichier)
        src = core.trim_white(src)
        w, h, _, _ = core.size_px(src, "w", mm)
        img = core.render(src, w, h, style="Trait")
        return core.trace_contours(img)
    square = [(0, 0), (s, 0), (s, s), (0, s), (0, 0)]
    diag = [(0, 0), (s, s)]
    return {"carre": [square], "diagonale": [diag], "carre+diagonale": [square, diag]}[kind]

def out(m):
    print(m, flush=True)

def on_event(kind, data):
    if kind in ("log", "error"):
        out(("ERREUR : " if kind == "error" else "  ") + str(data))
    elif kind == "progress":
        out(f"  gravure {data['pct']} %   {data.get('temp', '?')} °C")
    elif kind == "laser_error":
        out("LASER : " + (data.get("error_text") or f"erreur {data['error']}"))
    elif kind == "started":
        out("  le laser a confirmé le démarrage")
    elif kind == "done":
        out("  gravure terminée")

def address():
    cfg = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
    try:
        with open(cfg, encoding="utf-8") as f:
            return json.load(f).get("address")
    except OSError:
        return None

async def main(a):
    if a.forme == "image" and not a.fichier:
        out("Avec la forme image, indique --fichier chemin\\vers\\image.png"); return 1
    paths = shape(a.forme, a.taille, a.fichier, a.texte, a.depart)
    if a.forme == "rond":
        out(f"Départ du cercle à {a.depart:g}° (0 = à droite, 90 = en bas, 180 = à gauche), sens horaire")
    if a.recouvrement > 0:
        paths_grav = core.overlap_paths(paths, a.recouvrement)
        out(f"Recouvrement : chaque tracé fermé repasse sur ses {a.recouvrement:g} premiers mm")
    else:
        paths_grav = paths
    job = core.build_path_job(paths_grav, a.puissance, a.passes, a.profondeur)
    out(f"Forme {a.forme}, {job['w'] / 10:.1f} x {job['h'] / 10:.1f} mm, {job['paths']} tracé(s), "
        f"puissance {a.puissance} %, profondeur {a.profondeur} %, {len(job['d0'])} trames, "
        f"fichier {job['name'].hex().upper()}")
    if a.simulation:
        for fr in job["head"] + job["d0"] + job["tail"]:
            out("  " + fr.hex().upper())
        out("SIMULATION : rien n'a été envoyé."); return 0
    addr = a.adresse or address()
    if not addr:
        out("Adresse du laser inconnue (config.json absent) : utilise --adresse."); return 1
    dev = LP1Device(on_event)
    out(f"Connexion à {addr}...")
    await dev.connect(addr)
    try:
        if a.apercu:
            pv = job
            relance = 3.0
            if a.tours > 1:      # fichier d'apercu a part, trace repete : jamais grave
                loops = core.preview_loop_paths(paths, a.tours)
                pv = core.build_path_job(loops, a.puissance, 1, a.profondeur)
                dur = core.path_length_mm(loops) / core.PREVIEW_SPEED_MM_S
                if a.relance == "auto":
                    relance = round(dur * 0.95, 1)      # juste avant la fin : pas de trou
                    quand = f"renvoyée toutes les {relance} s (durée calculée {dur:.1f} s)"
                elif float(a.relance) > 0:
                    relance = float(a.relance); quand = f"renvoyée toutes les {relance} s"
                else:
                    relance = 0; quand = f"envoyée UNE fois (durée calculée {dur:.1f} s)"
                out(f"Aperçu continu : {a.tours} tours en un seul tracé, {core.path_length_mm(loops):.0f} mm "
                    f"(fichier {pv['name'].hex().upper()}, jamais gravé), commande {quand}")
            out(f"Aperçu du tracé pendant {a.apercu} s : envoi du fichier sans gravure...")
            t0 = time.time()
            if await dev.start_path_preview(pv, interval=relance):
                out(f"  commande d'aperçu envoyée à {time.strftime('%H:%M:%S')}")
                await asyncio.sleep(a.apercu)
            await dev.stop_preview()
        if a.cadrage:
            out(f"Cadrage {job['w'] / 10:.1f} x {job['h'] / 10:.1f} mm pendant {a.cadrage} s")
            await dev.start_preview(job["w"], job["h"])
            await asyncio.sleep(a.cadrage)
            await dev.stop_preview()
        if not a.oui:
            rep = await asyncio.to_thread(input, "Graver maintenant ? (o/N) ")
            if rep.strip().lower() not in ("o", "oui"):
                out("Annulé."); return 0
        t0 = time.time()
        if not await dev.engrave(job):
            out("Le laser n'a pas démarré : le mode tracés n'est peut-être pas accepté tel quel.")
            return 1
        ok = await dev.wait_done(timeout=a.delai)
        out(f"Terminé en {core.fmt_duration(time.time() - t0)}" if ok else "Délai dépassé : surveille le laser.")
    except (KeyboardInterrupt, asyncio.CancelledError):
        out("Arrêt demandé"); await dev.stop_all()
    finally:
        await dev.disconnect()
    return 0

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("forme", choices=["carre", "diagonale", "carre+diagonale", "rond", "texte", "image"])
    p.add_argument("--taille", type=float, default=20.0, help="côté, diamètre ou largeur en mm (défaut 20)")
    p.add_argument("--texte", default="Bonjour", help="avec la forme texte : le mot à tracer")
    p.add_argument("--recouvrement", type=float, default=core.DEFAULT_OVERLAP_MM,
                   help="mm repassés au bout de chaque tracé fermé (le laser rate le début ; 0 = aucun)")
    p.add_argument("--depart", type=float, default=0.0,
                   help="avec la forme rond : angle de départ en degrés (0 droite, 90 bas, 180 gauche)")
    p.add_argument("--fichier", help="avec la forme image : l'image dont on trace les contours")
    p.add_argument("--puissance", type=int, default=90)
    p.add_argument("--profondeur", type=int, default=60)
    p.add_argument("--passes", type=int, default=1)
    p.add_argument("--cadrage", type=float, default=0, help="tracer le cadre N secondes avant")
    p.add_argument("--apercu", type=float, default=0,
                   help="suivre le TRACE (point lumineux, sans graver) N secondes avant")
    p.add_argument("--tours", type=int, default=1,
                   help="apercu continu : repeter le trace N fois dans un fichier d'apercu a part")
    p.add_argument("--relance", default="auto",
                   help="avec --tours : 'auto' (calculée d'après la longueur, défaut), N secondes, "
                        "ou 0 = une seule fois")
    p.add_argument("--oui", action="store_true", help="ne pas demander de confirmation")
    p.add_argument("--simulation", action="store_true", help="afficher les trames sans rien envoyer")
    p.add_argument("--adresse", help="adresse Bluetooth (sinon celle de config.json)")
    p.add_argument("--delai", type=float, default=600.0)
    try:
        sys.exit(asyncio.run(main(p.parse_args())))
    except KeyboardInterrupt:
        out("Interrompu.")
