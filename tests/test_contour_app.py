"""Style Contour dans l'application + grille de test en contours, avec un faux laser.
Ne touche jamais aux vrais reglages (dossier temporaire)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import asyncio, os, tempfile, time
from PIL import Image, ImageDraw, ImageFont
import app as A
import lp1core as core

_tmp = tempfile.mkdtemp(prefix="lp1-test-")
A.CONFIG = os.path.join(_tmp, "config.json"); A.PRESETS = os.path.join(_tmp, "p.json")
A.MATERIALS_FILE = os.path.join(_tmp, "m.json")
A.messagebox.askyesno = lambda *a, **k: True
A.messagebox.showinfo = lambda *a, **k: None

ok = True
def check(c, m):
    global ok
    print(("OK   " if c else "ECHEC") + " " + m); ok = ok and c

def pump(win, s=0.6):
    t0 = time.time()
    while time.time() - t0 < s:
        win.update(); time.sleep(0.02)

win = A.App(); win.update(); win.connected = True
sent, previews = [], []
async def fake_engrave(job, start=True):
    sent.append(job); return True
async def fake_wait(timeout=0):
    return True
async def fake_path_preview(job, power=2, interval=3.0):
    previews.append((job, interval)); return True
async def fake_stop_preview():
    return None
win.dev.engrave = fake_engrave; win.dev.wait_done = fake_wait
win.dev.start_path_preview = fake_path_preview; win.dev.stop_preview = fake_stop_preview

# image : le mot « Bonjour », largeur 40 mm, style Contour
src = Image.new("L", (900, 260), 255)
ImageDraw.Draw(src).text((20, 20), "Bonjour", fill=0, font=ImageFont.truetype("arialbd.ttf", 180))
win.src = src; win.var_side.set("w"); win.var_mm.set("40"); win.var_style.set("Contour")
win.var_power.set(95); win.var_depth.set(70); win.var_overlap.set(10)
win._refresh(); pump(win, 0.3)
check(win.paths and len(win.paths) >= 9, f"contours extraits : {len(win.paths or [])} tracés (lettres, points et trous des lettres)")
lines = [i for i in win.canvas.find_all() if win.canvas.type(i) == "line"]
check(len(lines) == len(win.paths), f"aperçu : {len(lines)} lignes dessinées, une par tracé")
info = win.lbl_info.cget("text")
check("Contour" in info and "approximative" in info, f"estimation affichée (approximative avant mesure) : « {info.splitlines()[-1]} »")
check(str(win.btn_zone_engrave.cget("state")) == "disabled", "« Regraver une zone » désactivé en Contour")

# cadrage = apercu continu du trace, a la position de l'image
win.on_preview(); pump(win, 0.3)
pv, interval = previews[-1]
w, h = win.rendered.size
check(pv["mode"] == 0x30 and interval > 1, f"cadrage = aperçu continu du tracé (relance toutes les {interval:.1f} s)")
ox, oy = (1000 - w) // 2, (1000 - h) // 2
check(pv["xy"][0] >= ox and pv["xy"][1] >= oy and pv["xy"][0] + pv["w"] <= ox + w + 1,
      "aperçu placé dans le cadre de l'image")
win.on_preview(); pump(win, 0.2)

# gravure : traces + repasse, meme cadre que l'apercu
win.on_engrave(); pump(win, 0.3)
j = sent[-1]
L0 = core.path_length_mm(win.paths); L1 = core.path_length_mm(core.overlap_paths(win.paths, 10))
check(j["mode"] == 0x30 and (j["power"], j["depth"]) == (95, 70), "gravure en tracés, puissance 95 / profondeur 70")
check(j["xy"] == pv["xy"] and (j["w"], j["h"]) == (pv["w"], pv["h"]), "gravure exactement là où était l'aperçu")
check(L1 > L0 + 5, f"repasse du début incluse : {L0:.0f} -> {L1:.0f} mm")
check(win.cfg.get("overlap") == 10.0, "réglage de la repasse enregistré")
win.engraving = False

# retour au style Trait : comportement d'avant
win.var_style.set("Trait"); win._refresh(); pump(win, 0.2)
check(win.paths is None and not [i for i in win.canvas.find_all() if win.canvas.type(i) == "line"],
      "style Trait : plus de tracés, aperçu image normal")

# grille de test en contours
win.open_grid(); pump(win, 0.3)
d = win.grid_dlg
d.v_rows.set(2); d.v_cols.set(3); d.v_labels.set(False); d.v_kind.set("Tracés"); d.rebuild(); pump(win, 0.2)
rects = [i for i in d.cv.find_all() if d.cv.type(i) == "rectangle"]
check(len(rects) >= 6, "aperçu de la grille : cases en contour")
sent.clear()
d.on_go()
t0 = time.time()
while d.running and time.time() - t0 < 40:
    win.update(); time.sleep(0.05)
check(len(sent) == 6 and all(s["mode"] == 0x30 for s in sent), f"6 cases gravées en tracés ({len(sent)})")
gw, gh = d.grid_data["size"]; gx, gy = (1000 - gw) // 2, (1000 - gh) // 2
good = all(s["xy"] == (gx + c["box"][0], gy + c["box"][1]) for s, c in zip(sent, d.grid_data["cells"]))
check(good, "chaque case tracée à SA place dans la grille")
check([(s["power"], s["depth"]) for s in sent] == [(c["power"], c["depth"]) for c in d.grid_data["cells"]],
      "réglage de chaque case = sa ligne / sa colonne")
check(win.cfg.get("grid_kind") == "Tracés", "type de grille retenu")
d.close(); win.destroy()
print("TOUT EST OK" if ok else "IL Y A DES ECHECS")
