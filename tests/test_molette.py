"""La molette / le pave tactile ne change jamais une valeur ; garde-fou de serie.
Cas reel du 23/12 : en faisant defiler la colonne au pave tactile, « Passes » est passe a 3.
Ne touche jamais aux vrais reglages (dossier temporaire)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import os, tempfile, time
from PIL import Image, ImageDraw
import app as A

_tmp = tempfile.mkdtemp(prefix="lp1-test-")
A.CONFIG = os.path.join(_tmp, "config.json"); A.PRESETS = os.path.join(_tmp, "p.json")
A.MATERIALS_FILE = os.path.join(_tmp, "m.json")

ok = True
def check(c, m):
    global ok
    print(("OK   " if c else "ECHEC") + " " + m); ok = ok and c

def pump(win, s=0.3):
    t0 = time.time()
    while time.time() - t0 < s:
        win.update(); time.sleep(0.02)

def find(parent, kind, var):
    for w in parent.winfo_children():
        if isinstance(w, kind) and str(w.cget("textvariable")) == str(var):
            return w
        r = find(w, kind, var)
        if r is not None:
            return r

win = A.App(); win.geometry("1200x700"); pump(win, 0.5)
sp = find(win, A.ttk.Spinbox, win.var_passes)
cb = find(win, A.ttk.Combobox, win.var_material)
check(sp is not None and cb is not None, "champs « Passes » et « Matériau » trouvés")
win.var_passes.set(1); win.var_material.set("Bois"); win.on_material(); pump(win)
for w in (sp, cb):
    w.focus_force(); pump(win, 0.1)
    for _ in range(6):
        w.event_generate("<MouseWheel>", delta=-120); w.event_generate("<MouseWheel>", delta=120)
        w.event_generate("<MouseWheel>", delta=-120)
    pump(win, 0.2)
check(win.var_passes.get() == 1, f"molette sur « Passes » sélectionné : reste à 1 ({win.var_passes.get()})")
check(win.var_material.get() == "Bois", f"molette sur « Matériau » sélectionné : reste « Bois » ({win.var_material.get()})")

# garde-fou de serie
asked = []
A.messagebox.askyesno = lambda title, msg, **k: (asked.append(msg), False)[1]
im = Image.new("L", (400, 100), 255); ImageDraw.Draw(im).rectangle((20, 20, 380, 80), fill=0)
p = os.path.join(_tmp, "a.png"); im.save(p)
win.connected = True; win.var_style.set("Trait")
win.open_series(); pump(win)
d = win.series_dlg; d.set_files([p, p]); pump(win)
d._load(0); pump(win)
d.ref_settings = win.series_settings()            # comme apres la 1re gravure de la serie
d._load(1); pump(win)
win.var_passes.set(3)
started = []
win.dev.engrave = lambda job, start=True: started.append(job)
win.on_engrave(); pump(win)
check(asked and "ATTENTION" in asked[0] and "Passes : 1 pour la série, 3 maintenant" in asked[0],
      "série : passes changées -> avertissement avec la différence")
check(not started, "refus de l'avertissement : rien n'est gravé")
win.var_passes.set(1); asked.clear()
win.on_engrave(); pump(win)
check(asked and "ATTENTION" not in asked[0], "mêmes réglages : seulement la confirmation habituelle")
d.close(); win.destroy()
print("TOUT EST OK" if ok else "IL Y A DES ECHECS")
