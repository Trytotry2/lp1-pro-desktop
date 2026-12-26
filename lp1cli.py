"""lp1 : pilote le LaserPecker LP1 / LP1 Pro en ligne de commande (projet non officiel).

Exemples :
  lp1 recherche                                  # trouve les lasers a portee
  lp1 etat                                       # modele, firmware, etat, temperature
  lp1 cadrage logo.png --largeur 40 --duree 20   # trace le cadre pendant 20 s
  lp1 graver logo.png --largeur 40 --style trait --puissance 80 --profondeur 70
  lp1 graver photo.jpg --hauteur 50 --style trame --materiau Bois
  lp1 graver logo.png --largeur 40 --simulation  # prepare tout sans rien envoyer
  lp1 arret                                      # arrete le cadrage ou la gravure

Commandes anglaises equivalentes : scan, status, frame, engrave, stop.
"""
import argparse, asyncio, os, sys, time
import lp1core as core
from lp1device import LP1Device

STYLE_KEYS = {"gris": "Gris", "gray": "Gris", "trait": "Trait", "line": "Trait", "trame": "Tramé",
              "tramé": "Tramé", "dither": "Tramé", "crayon": "Crayon", "pencil": "Crayon",
              "tampon": "Tampon", "stamp": "Tampon"}

def out(msg):
    print(msg, flush=True)

def on_event(kind, data):
    if kind in ("log", "error"):
        out(("ERREUR : " if kind == "error" else "  ") + str(data))
    elif kind == "transfer":
        if data["done"] % 25 == 0 or data["done"] == data["total"]:
            out(f"  envoi {data['done']}/{data['total']} trames, reste ~{core.fmt_duration(data['remaining'])}")
    elif kind == "progress":
        out(f"  gravure {data['pct']} %   {data.get('temp', '?')} °C")
    elif kind == "laser_error":
        out("LASER : " + (data["error_text"] or f"erreur {data['error']}"))
    elif kind == "started":
        out("  le laser a démarré la gravure")
    elif kind == "done":
        out("  gravure terminée")

async def find_address(timeout=8.0):
    found = []
    await LP1Device.scan_stream(found.append, timeout=timeout)
    lp = [d for d in found if d["likely"]]
    return lp[0]["address"] if lp else None

async def connect(args):
    addr = args.adresse or await find_address()
    if not addr:
        out("Aucun LaserPecker trouvé (allumé ? connecté à un autre appareil ?)"); return None
    dev = LP1Device(on_event)
    await dev.connect(addr)
    return dev

def prepare_image(args):
    if not args.largeur and not args.hauteur:
        sys.exit("Indique --largeur ou --hauteur (en mm).")
    src = core.load_image(args.image)
    side, mm = ("w", args.largeur) if args.largeur else ("h", args.hauteur)
    w, h, w_mm, h_mm = core.size_px(src, side, mm)
    if w_mm > core.MAX_MM or h_mm > core.MAX_MM:
        k = core.MAX_MM / max(w_mm, h_mm)
        w, h, w_mm, h_mm = core.size_px(src, side, int(mm * k * 10) / 10)
        out(f"Taille réduite à {w_mm:.1f} x {h_mm:.1f} mm (100 mm maximum par côté).")
    style = STYLE_KEYS.get((getattr(args, "style", None) or "trait").lower())
    if not style:
        sys.exit(f"Style inconnu. Choix : {', '.join(sorted(set(STYLE_KEYS)))}")
    img = core.render(src, w, h, args.luminosite, args.contraste, args.inverser, style, args.seuil)
    return img, style, w_mm, h_mm

async def cmd_scan(args):
    out("Recherche (8 s)...")
    seen = []
    await LP1Device.scan_stream(seen.append, timeout=8.0, stop_on_laser=False)
    for d in sorted(seen, key=lambda d: (not d["likely"], -(d["rssi"] or -999))):
        out(f"  {'*' if d['likely'] else ' '} {d['address']}  {d['rssi']:>4} dBm  {d['name']}")

async def cmd_status(args):
    dev = await connect(args)
    if not dev:
        return 1
    states = []
    dev.on_event = lambda k, d: states.append(d) if k == "status" else on_event(k, d)
    await dev._write(core.Q_SETTINGS); await asyncio.sleep(2.5)
    if states:
        s = states[-1]
        out(f"Laser : {core.model_from_firmware(core.FIRMWARE)}, firmware {core.FIRMWARE}")
        out(f"État : {s['mode_text']}, température {s.get('temp', '?')} °C"
            + (f", ERREUR : {s['error_text']}" if s["error"] else ""))
    await dev.disconnect()

async def cmd_frame(args):
    img, style, w_mm, h_mm = prepare_image(args)
    dev = await connect(args)
    if not dev:
        return 1
    out(f"Cadrage {w_mm:.1f} x {h_mm:.1f} mm pendant {args.duree} s (Ctrl+C pour arrêter plus tôt)")
    await dev.start_preview(*img.size, power=args.point)
    try:
        await asyncio.sleep(args.duree)
    finally:
        await dev.stop_preview(); await dev.disconnect()

async def cmd_engrave(args):
    img, style, w_mm, h_mm = prepare_image(args)
    power, depth = args.puissance, args.profondeur
    if args.materiau:
        mats = core.materials_for(args.modele)
        m = next((k for k in mats if k.lower().startswith(args.materiau.lower())), None)
        if not m:
            sys.exit(f"Matériau inconnu. Choix : {', '.join(mats)}")
        power, depth = mats[m]
        out(f"Matériau {m} : puissance {power} %, profondeur {depth} %")
    mode = core.STYLES[style][0]
    job = core.build_job(img, power, args.passes, mode, depth)
    pts = img.histogram()[0] if mode == 0x40 else img.size[0] * img.size[1]
    out(f"{style}, {w_mm:.1f} x {h_mm:.1f} mm ({img.size[0]} x {img.size[1]} points), puissance {power} %, "
        f"profondeur {depth} %, {args.passes} passe(s), {len(job['d0'])} trames, "
        f"durée estimée ~{core.fmt_duration(pts * args.passes / core.DEFAULT_RATE_PX_S)}"
        + (" (approximative)" if mode == 0x40 else ""))
    if args.simulation:
        path = os.path.abspath(args.simulation_fichier)
        with open(path, "w") as f:
            for fr in job["head"] + job["d0"] + job["tail"]:
                f.write(fr.hex().upper() + "\n")
        img.save(os.path.splitext(path)[0] + "_apercu.png")
        out(f"SIMULATION : rien n'a été envoyé. Trames écrites dans {path}")
        return 0
    if not args.oui and input("Graver maintenant ? (o/N) ").strip().lower() not in ("o", "oui", "y", "yes"):
        out("Annulé."); return 0
    dev = await connect(args)
    if not dev:
        return 1
    try:
        if not await dev.engrave(job):
            return 1
        t0 = time.time()
        ok = await dev.wait_done(timeout=args.delai)
        out(f"Terminé en {core.fmt_duration(time.time() - t0)}" if ok else "Délai dépassé : surveille le laser.")
    except (KeyboardInterrupt, asyncio.CancelledError):
        out("Arrêt demandé"); await dev.stop_all()
    finally:
        await dev.disconnect()

async def cmd_stop(args):
    dev = await connect(args)
    if dev:
        await dev.stop_all(); await asyncio.sleep(0.5); await dev.disconnect()

def main(argv=None):
    p = argparse.ArgumentParser(prog="lp1", description="Pilote non officiel du LaserPecker LP1 / LP1 Pro.",
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    p.add_argument("--adresse", "--address", help="adresse Bluetooth du laser (sinon : recherche automatique)")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("recherche", aliases=["scan"], help="liste les appareils Bluetooth à portée")
    sub.add_parser("etat", aliases=["status"], help="modèle, firmware, état, température")
    sub.add_parser("arret", aliases=["stop"], help="arrête le cadrage ou la gravure")

    def image_opts(sp):
        sp.add_argument("image")
        g = sp.add_mutually_exclusive_group()
        g.add_argument("--largeur", "--width", type=float, help="largeur en mm (la hauteur suit)")
        g.add_argument("--hauteur", "--height", type=float, help="hauteur en mm (la largeur suit)")
        sp.add_argument("--style", default="trait", help="trait, trame, crayon, tampon, gris")
        sp.add_argument("--seuil", "--threshold", type=int, default=128)
        sp.add_argument("--luminosite", "--brightness", type=float, default=1.0)
        sp.add_argument("--contraste", "--contrast", type=float, default=1.0)
        sp.add_argument("--inverser", "--invert", action="store_true")

    sp = sub.add_parser("cadrage", aliases=["frame"], help="trace le contour de la zone en boucle")
    image_opts(sp)
    sp.add_argument("--duree", "--duration", type=float, default=20.0, help="secondes (défaut 20)")
    sp.add_argument("--point", type=int, default=core.PREVIEW_POWER_DEFAULT, help="intensité du point, 1 à 10")

    sp = sub.add_parser("graver", aliases=["engrave"], help="envoie l'image et la grave")
    image_opts(sp)
    sp.add_argument("--puissance", "--power", type=int, default=100)
    sp.add_argument("--profondeur", "--depth", type=int, default=70)
    sp.add_argument("--passes", type=int, default=1)
    sp.add_argument("--materiau", "--material", help="préréglage : Bois, Cuir, Liège, Papier recyclé...")
    sp.add_argument("--modele", "--model", default="LP1 Pro", help="table de matériaux (LP1, LP1 Pro, LP1 Z)")
    sp.add_argument("--oui", "--yes", action="store_true", help="ne pas demander de confirmation")
    sp.add_argument("--simulation", "--dry-run", action="store_true", help="prépare sans rien envoyer")
    sp.add_argument("--simulation-fichier", default="lp1_simulation.txt")
    sp.add_argument("--delai", type=float, default=3600.0, help="attente max de la fin (s)")

    args = p.parse_args(argv)
    fn = {"recherche": cmd_scan, "scan": cmd_scan, "etat": cmd_status, "status": cmd_status,
          "cadrage": cmd_frame, "frame": cmd_frame, "graver": cmd_engrave, "engrave": cmd_engrave,
          "arret": cmd_stop, "stop": cmd_stop}[args.cmd]
    try:
        return asyncio.run(fn(args)) or 0
    except KeyboardInterrupt:
        out("Interrompu."); return 130

if __name__ == "__main__":
    sys.exit(main())
