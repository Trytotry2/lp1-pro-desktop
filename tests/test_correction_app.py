"""Fenetre « Correction des rates » avec un faux laser : pinceau, apercu, passes, verdicts,
historique et conseil. Ne touche jamais aux vrais reglages (dossier temporaire)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import json, os, tempfile, time
from types import SimpleNamespace
from PIL import Image, ImageDraw, ImageFont
import app as A
import lp1core as core

_tmp = tempfile.mkdtemp(prefix="lp1-test-")
A.CONFIG = os.path.join(_tmp, "config.json"); A.PRESETS = os.path.join(_tmp, "p.json")
A.MATERIALS_FILE = os.path.join(_tmp, "m.json"); A.CORR_FILE = os.path.join(_tmp, "corr.json")
A.messagebox.askyesno = lambda *a, **k: True

ok = True
def check(c, m):
    global ok
    print(("OK   " if c else "ECHEC") + " " + m); ok = ok and c

def pump(win, s=0.3):
    t0 = time.time()
    while time.time() - t0 < s:
        win.update(); time.sleep(0.02)

win = A.App(); win.update(); win.connected = True
sent, previews = [], []
async def fake_engrave(job, start=True):
    sent.append(job); return True
async def fake_wait(timeout=0):
    return True
async def fake_pp(job, power=2, interval=3.0):
    previews.append(job); return True
async def fake_stop():
    return None
win.dev.engrave = fake_engrave; win.dev.wait_done = fake_wait
win.dev.start_path_preview = fake_pp; win.dev.stop_preview = fake_stop

src = Image.new("L", (900, 260), 255)
ImageDraw.Draw(src).text((20, 20), "Bonjour", fill=0, font=ImageFont.truetype("arialbd.ttf", 180))
win.src = src; win.var_side.set("w"); win.var_mm.set("40"); win.var_style.set("Contour")
win.var_power.set(90); win.var_depth.set(70); win.var_material.set(A.CUSTOM)
win._refresh(); pump(win)
check(str(win.btn_correct.cget("state")) == "normal", "bouton « Correction des ratés » actif en Contour")
win.open_correction(); pump(win, 0.5)
d = win.corr_dlg
check(d is not None and (d.base["power"], d.base["depth"]) == (90, 70), "fenêtre ouverte, réglage d'origine 90 / 70")

# peindre un morceau du premier contour (le R)
ox, oy, k = d._map
p = d.paths[0]
for x, y in p[2:4]:
    d.paint(SimpleNamespace(x=ox + x * k, y=oy + y * k), True)
pump(win)
check(len(d.pieces) >= 1, f"morceau(x) repéré(s) sous le pinceau : {d.lbl_pieces.cget('text')}")
orange = [i for i in d.cv.find_all() if d.cv.type(i) == "line" and d.cv.itemcget(i, "fill") == "#ef6c00"]
check(len(orange) == len(d.pieces), "morceaux surlignés en orange")

# apercu = fichier d'apercu des seuls morceaux, dans le cadre de l'image
d.on_preview(); pump(win)
w, h = win.rendered.size; fx, fy = (1000 - w) // 2, (1000 - h) // 2
pv = previews[-1]
check(pv["mode"] == 0x30 and fx <= pv["xy"][0] <= fx + w and fy <= pv["xy"][1] <= fy + h,
      "aperçu des morceaux, à leur place dans l'image")
d.on_preview(); pump(win)

# passe 1 : pas du tout -> un cran de plus (profondeur +5)
d.v_extra.set(10)
d.on_go(); pump(win, 0.6)
j = sent[-1]
L = core.path_length_mm(d.pieces)
check(j["mode"] == 0x30 and (j["power"], j["depth"]) == (90, 70), "passe 1 gravée à 90 / 70")
Lj = core.path_length_mm(d.burn)
check(L + 10 - 0.5 <= Lj <= core.path_length_mm(d.paths[:1]) + 10 + 0.5,
      f"gravé : élan de 10 mm + morceau une fois ({L:.1f} -> {Lj:.1f} mm)")
check(d.awaiting and str(d.btn_no.cget("state")) == "normal", "passe terminée : verdict demandé")
d.verdict("rien"); pump(win)
check((d.v_power.get(), d.v_depth.get()) == (90, 75), "« Pas du tout » : un cran de plus proposé (90 / 75)")
check(len(d.pieces) >= 1, "les morceaux restent à corriger")

# passe 2 : corrige
d.on_go(); pump(win, 0.6)
check((sent[-1]["power"], sent[-1]["depth"]) == (90, 75), "passe 2 gravée à 90 / 75")
d.verdict("corrige"); pump(win)
check(not d.pieces and not d.strokes, "« Corrigé » : pinceau vidé")
check("95" not in d.lbl_advice.cget("text") and "75" in d.lbl_advice.cget("text"),
      f"conseil : {d.lbl_advice.cget('text')}")
check(str(d.btn_advice.cget("state")) == "normal", "conseil applicable")
d.apply_advice(); pump(win)
check((win.var_power.get(), win.var_depth.get()) == (90, 75), "conseil appliqué à la fenêtre principale")
d.close(); pump(win)
hist = json.load(open(A.CORR_FILE, encoding="utf-8"))
check(len(hist) == 1 and [p["result"] for p in hist[0]["passes"]] == ["rien", "corrige"]
      and hist[0]["missed_mm"] > 0, "session gardée dans l'historique (2 passes, longueur ratée)")
check(not win.grid_running, "fenêtre principale débloquée")
win.destroy()
print("TOUT EST OK" if ok else "IL Y A DES ECHECS")
