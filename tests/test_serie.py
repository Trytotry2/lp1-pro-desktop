"""Serie d'images (meme endroit, meme echelle, alignement) avec un faux laser.
Ne touche jamais aux vrais reglages (dossier temporaire)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import os, tempfile, time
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

def pump(win, s=0.3):
    t0 = time.time()
    while time.time() - t0 < s:
        win.update(); time.sleep(0.02)

# 3 dessins de la meme planche : meme hauteur en pixels (1000), largeurs 3000 / 5000 / 4000 ;
# le « moyen » a un JAMBAGE qui descend (comme un p ou un y) : encre de 200 a 950
files = []
for name, w, y1 in (("court", 3000, 800), ("long", 5000, 800), ("moyen", 4000, 950)):
    im = Image.new("L", (w, 1000), 255)
    ImageDraw.Draw(im).rectangle((100, 200, w - 100, 800), fill=0)
    ImageDraw.Draw(im).rectangle((1000, 200, 1100, y1), fill=0)
    p = os.path.join(_tmp, f"{name}.png"); im.save(p); files.append(p)

# encre sous le laser et enveloppe (calcul pur)
L = core.series_layout([(3000, 1000), (5000, 1000), (4000, 1000)], 10, "centré",
                       ink=[(100, 200, 2900, 801), (100, 200, 4900, 801), (100, 200, 3900, 951)])
check(L["tall_i"] == 2, "la plus HAUTE repérée : celle au jambage (la moyenne)")
e = L["envelope"]
check(abs(e[1] - (-3.0)) < 0.05 and abs(e[3] - 4.51) < 0.05 and abs(e[0] - (-24.0)) < 0.05,
      f"enveloppe : de {e[1]:.2f} à {e[3]:.2f} mm en hauteur (jambage compris), {e[0]:.1f} mm à gauche")
paths, fr = core.envelope_preview_paths(e)
job = core.build_path_job(paths, 1, 1, 1, frame=fr)
check(abs(job["xy"][0] - (500 + e[0] * 10)) <= 1 and abs(job["xy"][1] - (500 + e[1] * 10)) <= 1,
      "le cadrage de l'enveloppe tombe exactement à sa place sous le laser")

# calcul pur
L = core.series_layout([(3000, 1000), (5000, 1000), (4000, 1000)], 10, "gauche")
check([round(i["w_mm"], 1) for i in L["items"]] == [30.0, 50.0, 40.0] and (L["min_i"], L["max_i"]) == (0, 1),
      "même échelle : 30 / 50 / 40 mm à 10 mm de haut ; plus petite et plus grande repérées")
check([(i["pad_left"], i["pad_right"]) for i in L["items"]] == [(0, 2000), (0, 0), (0, 1000)],
      "aligné à gauche : blanc ajouté à DROITE jusqu'à la plus grande")
R = core.series_layout([(3000, 1000), (5000, 1000)], 10, "droite")
check([(i["pad_left"], i["pad_right"]) for i in R["items"]] == [(2000, 0), (0, 0)], "aligné à droite : blanc à GAUCHE")
C = core.series_layout([(3000, 1000), (5000, 1000)], 10, "centré")
check(all(i["pad_left"] == i["pad_right"] == 0 for i in C["items"]), "centré : aucun ajout")

win = A.App(); win.update(); win.connected = True
previews = []
async def fake_pp(job, power=2, interval=3.0):
    previews.append(job); return True
async def fake_stop():
    return None
win.dev.start_path_preview = fake_pp; win.dev.stop_preview = fake_stop
win.var_style.set("Trait")
win.open_series(); pump(win)
d = win.series_dlg
d.v_h.set("10"); d.v_align.set("gauche"); d.set_files(files); pump(win)
rows = [d.tv.item(r, "values") for r in d.tv.get_children()]
check(len(rows) == 3 and "plus courte" in " ".join(rows[0]) and "plus longue" in " ".join(rows[1]),
      f"liste : {[(r[0], r[1], r[3], r[4]) for r in rows]}")
check(str(d.btn_next.cget("state")) == "disabled", "chargement bloqué tant que les 2 cadrages ne sont pas validés")

# cadrer la plus petite puis la plus grande : meme largeur preparee -> meme cadre
d.frame_one("min"); pump(win, 0.5)
w_min = win.rendered.size; job_min = previews[-1]
d.frame_one("max"); pump(win, 0.5)
w_max = win.rendered.size; job_max = previews[-1]
check(w_min == w_max == (500, 100), f"aligné à gauche : la petite est préparée à la largeur de la grande ({w_min}, {w_max})")
check(job_min["xy"][0] == job_max["xy"][0], "le dessin commence au MÊME endroit (bord gauche) pour la petite et la grande")
check(not win.var_trim.get() and win.var_mm.get() == "10", "fenêtre principale : 10 mm de haut, sans rognage")

check(str(d.btn_next.cget("state")) == "disabled", "2 contrôles sur 3 : toujours bloqué")
d.v_ok_min.set(True); d.v_ok_max.set(True); d.update_buttons()
check(str(d.btn_next.cget("state")) == "disabled", "la plus HAUTE pas encore validée : toujours bloqué")
d.frame_one("tall"); pump(win, 0.4)
d.v_ok_tall.set(True); d.update_buttons()
check(str(d.btn_next.cget("state")) == "normal", "les 2 cadrages validés : chargement possible")
d.load_next(); pump(win)
check(win.series_current == 0, "« suivante non gravée » = la première")
win.engraving = True; win.t_engrave = time.time(); win.job_px = 0
win._handle("done", {}); pump(win)
check(0 in d.done and "gravée" in d.tv.item("0", "values")[4], "fin de gravure : image cochée « gravée »")
d.load_next(); pump(win)
check(win.series_current == 1, "suivante : la deuxième")

# changer la hauteur : les controles sont a refaire
d.v_h.set("8"); d.recompute(); pump(win)
check(not d.v_ok_min.get() and str(d.btn_next.cget("state")) == "disabled", "hauteur changée : cadrages à revalider")
d.v_h.set("250"); d.recompute()
check(d.layout is None and "invalide" in d.lbl.cget("text").lower(), "hauteur impossible : refusée")

# enregistrer la serie, tout changer, la rouvrir : tout revient
A.messagebox.askyesno = lambda *a, **k: False
d.v_h.set("10"); d.v_align.set("droite"); d.recompute()
d.v_ok_min.set(True); d.v_ok_max.set(True); d.v_ok_tall.set(True)
win.var_material.set(A.CUSTOM); win.var_power.set(100); win.var_depth.set(80); win.var_passes.set(1)
ser = os.path.join(_tmp, "couteaux.lp1serie")
A.filedialog.asksaveasfilename = lambda **k: ser
d.on_save_as()                                      # comme le bouton « Enregistrer la série... »
check(os.path.exists(ser) and "Enregistrée" in d.lbl_path.cget("text"), "série enregistrée dans un fichier")
win.engraving = True; win.series_current = 2; win._handle("done", {}); pump(win)   # « moyen » gravee
d.close(); pump(win)
win.var_power.set(30); win.var_depth.set(20); win.var_passes.set(4); win.var_style.set("Tramé")
win.open_series(); pump(win)
d = win.series_dlg
check(d.btn_resume.winfo_manager() == "pack" and "couteaux.lp1serie" in d.btn_resume.cget("text"),
      f"bouton « {d.btn_resume.cget('text')} » proposé à la réouverture")
d.open_file(ser); pump(win)
check(len(d.files) == 3 and d.v_h.get() == "10" and d.v_align.get() == "droite", "liste, hauteur, alignement revenus")
check(d.done == {0, 2}, f"gravures déjà faites revenues : {sorted(d.done)}")
check((win.var_power.get(), win.var_depth.get(), win.var_passes.get(), win.var_style.get()) == (100, 80, 1, "Trait"),
      "réglages de gravure revenus (100 / 80, 1 passe, Trait)")
check(d.v_ok_min.get() and d.v_ok_max.get() and d.v_ok_tall.get(), "contrôles de cadrage revenus")
d.load_next(); pump(win)
check(win.series_current == 1, "« suivante non gravée » reprend là où on s'était arrêté")
d.close(); win.destroy()
print("TOUT EST OK" if ok else "IL Y A DES ECHECS")
