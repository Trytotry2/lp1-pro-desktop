"""Toutes les fenetres secondaires tiennent dans l'ecran, tous leurs boutons sont accessibles et la
molette n'y change aucun champ. Cas reel du 26/12 : sur un ecran agrandi a 175 %, « Graver la
correction » et « Charger la suivante » etaient hors de la fenetre.
Ne touche jamais aux vrais reglages (dossier temporaire)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import os, tempfile, time
from PIL import Image, ImageDraw
import app as A

_tmp = tempfile.mkdtemp(prefix="lp1-test-")
A.CONFIG = os.path.join(_tmp, "config.json"); A.PRESETS = os.path.join(_tmp, "p.json")
A.MATERIALS_FILE = os.path.join(_tmp, "m.json"); A.CALIB_FILE = os.path.join(_tmp, "c.json")
A.CORR_FILE = os.path.join(_tmp, "r.json")
A.DevicePicker.scan = lambda self, full=False: None            # pas de Bluetooth dans ce test

ok = True
def check(c, m):
    global ok
    print(("OK   " if c else "ECHEC") + " " + m); ok = ok and c

def pump(s=0.25):
    t0 = time.time()
    while time.time() - t0 < s:
        win.update(); time.sleep(0.02)

def every(w):
    for ch in w.winfo_children():
        yield ch
        if not isinstance(ch, A.tk.Toplevel):
            yield from every(ch)

def panel_of(w, dlg):
    while w is not dlg:
        if hasattr(w, "scroll_canvas"):
            return w
        w = w.master
    return None

def unreachable(dlg):
    """Boutons coupes par le bord de la fenetre, une fois la colonne defilee jusqu'a eux."""
    bad = []
    for b in every(dlg):
        if not isinstance(b, (A.ttk.Button, A.tk.Button)) or not b.winfo_ismapped():
            continue
        p = panel_of(b, dlg)
        if p is not None:
            cv = p.scroll_canvas
            y = b.winfo_rooty() - p.winfo_rooty()
            cv.yview_moveto(max(0, y - 20) / max(1, p.winfo_reqheight())); win.update()
            box = cv
        else:
            box = dlg
        if (b.winfo_rooty() + b.winfo_height() > box.winfo_rooty() + box.winfo_height() + 1
                or b.winfo_rootx() + b.winfo_width() > dlg.winfo_rootx() + dlg.winfo_width() + 1):
            bad.append(b.cget("text"))
    return bad

win = A.App(); win.state("normal"); pump()
im = Image.new("L", (600, 200), 255); ImageDraw.Draw(im).rectangle((60, 50, 540, 150), fill=0)
win.src = im; win.var_style.set("Contour"); win.var_side.set("w"); win.var_mm.set("40"); win._refresh(); pump()

def grid():
    win.open_grid(); return win.grid_dlg
def calib():
    g = grid(); g.v_kind.set("Tracés"); g.rebuild(); g.open_calibration(); return g.calib_dlg
def corr():
    win.open_correction(); return win.corr_dlg
def serie():
    win.open_series(); return win.series_dlg
def close(d):
    if isinstance(d, A.CalibrationDialog):
        g = d.grid; d.destroy(); g.close()
    elif hasattr(d, "close"):
        d.close()
    else:
        d.on_close()
    pump(0.1)

names = (("grille", grid), ("calibration", calib), ("correction", corr), ("série", serie),
         ("matériaux", lambda: A.MaterialsDialog(win)), ("choix du laser", lambda: A.DevicePicker(win)))
real_area = A.monitor_workarea
for label, area in (("cet écran", None), ("petit écran 1366 x 700", (0, 0, 1366, 700))):
    A.monitor_workarea = real_area if area is None else (lambda *a, **k: area)
    L, T, R, B = A.monitor_workarea(50, 50, win)
    for name, make in names:
        d = make(); pump()
        bad = unreachable(d)
        check(d.winfo_width() <= R - L and d.winfo_height() <= B - T and not bad,
              f"{label} : « {name} » {d.winfo_width()} x {d.winfo_height()}, tous les boutons accessibles"
              + (f" ; COUPÉS : {bad}" if bad else ""))
        close(d)
A.monitor_workarea = real_area

# molette sur les champs des fenetres secondaires
for name, make in names[:3] + (names[4],):
    d = make(); pump(0.1)
    fields = [w for w in every(d) if isinstance(w, (A.ttk.Spinbox, A.ttk.Combobox))]
    before = [w.get() for w in fields]
    for w in fields:
        w.event_generate("<MouseWheel>", delta=-120); w.event_generate("<MouseWheel>", delta=-120)
    pump(0.1)
    check(fields and [w.get() for w in fields] == before, f"« {name} » : molette sans effet sur {len(fields)} champs")
    close(d)

# lignes colorees lisibles dans les deux themes (texte / fond bien contrastes)
def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
def contrast(a, b):
    a, b = sorted((lum(a), lum(b)), reverse=True)
    return (a + 0.05) / (b + 0.05)
for t, p in A.THEMES.items():
    worst = min(contrast(p[f], p[r]) for f in ("fg", "ok") for r in ("row_a", "row_b"))
    check(worst >= 4.5, f"thème {t} : lignes colorées des listes lisibles (contraste {worst:.1f}, minimum 4,5)")
win.destroy()
print("TOUT EST OK" if ok else "IL Y A DES ECHECS")
