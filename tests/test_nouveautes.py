"""Test sans laser : rognage des marges, zone a la souris, zone « deja gravee », fichier de zone,
pause / reprise (envois Bluetooth remplaces par un faux qui enregistre les trames).
Ne touche jamais aux vrais reglages (dossier temporaire)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import asyncio, os, sys, tempfile
from types import SimpleNamespace
from PIL import Image, ImageDraw
import app as A
import lp1core as core

_tmp = tempfile.mkdtemp(prefix="lp1-test-")
A.CONFIG = os.path.join(_tmp, "config.json"); A.PRESETS = os.path.join(_tmp, "p.json")
A.MATERIALS_FILE = os.path.join(_tmp, "m.json")
ok = True
def check(c, m):
    global ok
    print(("OK   " if c else "ECHEC") + " " + m); ok = ok and c

# image 1000x1000 avec un dessin de 400x200 au milieu, entoure de blanc
src = Image.new("L", (1000, 1000), 255); ImageDraw.Draw(src).rectangle([300, 400, 699, 599], fill=0)
p = os.path.join(_tmp, "marges.png"); src.save(p)

win = A.App(); win.withdraw(); win.update()
win.src = core.load_image(p); win.var_side.set("w"); win.var_mm.set("40")
win.var_trim.set(True); win._refresh(); win.update()
check(win.rendered.size == (400, 200), f"rognage : 40 mm de large = le dessin seul -> {win.rendered.size}")
win.var_trim.set(False); win._refresh(); win.update()
check(win.rendered.size == (400, 400), f"sans rognage : image entiere -> {win.rendered.size}")
win.var_trim.set(True); win._refresh(); win.update()

# zone a la souris : on simule un glisser sur l'apercu
win.deiconify(); win.update(); win._draw(); win.update()
ox, oy, k = win._disp
E = lambda x, y: SimpleNamespace(x=ox + x * k, y=oy + y * k)
win._zone_press(E(50, 20)); win._zone_drag(E(150, 120)); win._zone_release(E(150, 120)); win.update()
z = tuple(round(v) for v in win.zone)
check(z == (50, 20, 150, 120), f"zone tracée à la souris (en points) : {z}")
check(win.btn_zone_clear.instate(["!disabled"]), "bouton Effacer actif")
img = core.only_zone(win.rendered, win.zone)
check(img.size == win.rendered.size, "fichier de zone : même taille, donc même position")
check(img.crop((50, 20, 150, 120)).histogram()[0] == 100 * 100 and img.histogram()[0] == 100 * 100,
      "fichier de zone : noir uniquement dans la zone")
job = core.build_job(img, 100, 1, 0x40, 90)
check(core.unwrap(job["tail"][1])[8:12] == core.start_xy(400, 200), "même X/Y que la gravure complète")

# zone « partie deja gravee »
win.last_pct = 40; win.zone_from_progress()
check(tuple(round(v) for v in win.zone) == (0, 0, 400, 82), f"partie déjà gravée à 40 % : {win.zone}")
win.zone_clear(); check(win.zone is None, "effacer la zone")

# pause / reprise avec un faux envoi
sent = []
async def fake_write(fr, delay=0.0):
    sent.append(fr)
win.dev._write = fake_write
win.connected = True; win.engraving = True
win.job = core.build_job(win.rendered, 100, 1, 0x40, 70)
win.on_pause(); win.update(); asyncio.run_coroutine_threadsafe(asyncio.sleep(0.2), win.runner.loop).result()
check(sent and core.unwrap(sent[-1])[:2] == b"\x01\x04", "pause : commande 01 04 envoyée")
check(win.btn_pause.cget("text") == "Reprendre", "bouton devient « Reprendre »")
win.on_pause(); win.update(); asyncio.run_coroutine_threadsafe(asyncio.sleep(0.2), win.runner.loop).result()
r = core.unwrap(sent[-1])
check(r[:2] == b"\x01\x02" and r[3] == core.depth_to_speed(70), "reprise : 01 02 avec les réglages d'origine (70 % -> vitesse 30)")
check(win.btn_pause.cget("text") == "Pause", "bouton redevient « Pause »")
win.destroy()
print("TOUT EST OK" if ok else "IL Y A DES ECHECS")
