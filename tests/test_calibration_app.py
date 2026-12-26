"""Fenetre de calibration, avec une grille reelle du 23/12 rejouee (faux clics).
Ne touche jamais aux vrais reglages (dossier temporaire)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import json, os, tempfile, time
from types import SimpleNamespace
import app as A
import lp1core as core

_tmp = tempfile.mkdtemp(prefix="lp1-test-")
A.CONFIG = os.path.join(_tmp, "config.json"); A.PRESETS = os.path.join(_tmp, "p.json")
A.MATERIALS_FILE = os.path.join(_tmp, "m.json"); A.CALIB_FILE = os.path.join(_tmp, "calib.json")
import tkinter.simpledialog as SD
SD.askstring = lambda *a, **k: "Papier épais contour"

ok = True
def check(c, m):
    global ok
    print(("OK   " if c else "ECHEC") + " " + m); ok = ok and c

def pump(win, s=0.3):
    t0 = time.time()
    while time.time() - t0 < s:
        win.update(); time.sleep(0.02)

win = A.App(); win.update(); win.connected = True
win.var_material.set("Bois")
win.open_grid(); pump(win)
g = win.grid_dlg
g.v_rows.set(3); g.v_cols.set(3); g.v_p_lo.set(90); g.v_p_hi.set(100); g.v_d_lo.set(60); g.v_d_hi.set(80)
g.v_cell.set(8); g.v_kind.set("Tracés"); g.rebuild(); pump(win)
check(str(g.btn_calib.cget("state")) == "normal", "bouton « Calibrer » disponible")
g.open_calibration(); pump(win, 0.5)
c = g.calib_dlg
check(c is not None and len(c.v_verdict) == 9, "fenêtre de calibration : 9 verdicts")
arrows = [i for i in c.cv.find_all() if c.cv.type(i) == "line"]
check(len(arrows) == 9, "une flèche de départ par case")

# pinceau : 6 mm depuis le depart des cases 1 et 4 (colonne 60), 3 mm sur les autres sauf 7
ox, oy, k = c._map
c.v_brush.set(1.5)
def paint_start(idx, mm):
    x0, y0 = c.data["cells"][idx]["box"][:2]
    for t in range(0, int(mm * 10) + 1, 3):
        c.paint(SimpleNamespace(x=ox + (x0 + t) * k, y=oy + y0 * k), True)
for idx in (0, 3):
    paint_start(idx, 6)
for idx in (1, 2, 4, 5, 7, 8):
    paint_start(idx, 3)
check(c.v_verdict[0].get() == "partiel", "case peinte : passe d'elle-même en « partiel »")
for idx in (2, 5, 8):
    c.v_verdict[idx].set("trop")
c.v_verdict[6].set("rien")
c.v_used.set(0)
c.analyze(); pump(win)
r = c.result
print("     " + "\n     ".join(r["notes"]))
check((r["power"], r["depth"]) == (90, 70), f"conseil = case 2 (90 / 70) : {r['power']} / {r['depth']}")
check(r["random"] == [6], "case 7 : raté au hasard")
check(r["overlap"] and r["overlap"] >= 5, f"repasse conseillée : {r['overlap']} mm")
cells = c.cells_input()
check(5 <= cells[0]["start_mm"] <= 7.5 and cells[0]["other_mm"] < 2, f"case 1 : début raté mesuré {cells[0]['start_mm']} mm")
hist = json.load(open(A.CALIB_FILE, encoding="utf-8"))
check(len(hist) == 1 and hist[0]["type"] == "tracés" and len(hist[0]["cells"]) == 9, "calibration gardée dans l'historique")

c.apply(); pump(win)
check((win.var_power.get(), win.var_depth.get(), win._overlap()) == (90, 70, r["overlap"]),
      "appliquée : puissance, profondeur ET repasse dans la fenêtre principale")
win.var_overlap.set(0)
c.save(); pump(win)
check(win.var_material.get() == "Papier épais contour" and win._overlap() == r["overlap"],
      "enregistrée comme matériau, repasse comprise (réappliquée en le choisissant)")
check(str(c.btn_regrid.cget("state")) == "disabled", "pas de grille resserrée proposée (une case a réussi)")

# effacer au clic droit
n = len(c.strokes)
x0, y0 = c.data["cells"][0]["box"][:2]
c.paint(SimpleNamespace(x=ox + x0 * k, y=oy + y0 * k), False)
check(len(c.strokes) < n, "clic droit : efface le pinceau")
c.destroy(); g.close(); win.destroy()
print("TOUT EST OK" if ok else "IL Y A DES ECHECS")
