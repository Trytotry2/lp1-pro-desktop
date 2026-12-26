"""Test de la grille de test de materiau, sans laser (faux laser instantane).
Ne touche jamais aux vrais reglages (dossier temporaire)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import asyncio, os, tempfile, time
from types import SimpleNamespace
import app as A
import lp1core as core

_tmp = tempfile.mkdtemp(prefix="lp1-test-")
A.CONFIG = os.path.join(_tmp, "config.json"); A.PRESETS = os.path.join(_tmp, "p.json")
A.MATERIALS_FILE = os.path.join(_tmp, "m.json")
A.messagebox.askyesno = lambda *a, **k: True                  # confirmations acceptees
asked = {}
import tkinter.simpledialog as SD
SD.askstring = lambda *a, **k: "Papier épais test"
ok = True
def check(c, m):
    global ok
    print(("OK   " if c else "ECHEC") + " " + m); ok = ok and c

win = A.App(); win.update()
win.connected = True
sent_jobs = []
async def fake_engrave(job, start=True):
    sent_jobs.append(job); await asyncio.sleep(0.01); return True
async def fake_wait(timeout=0):
    await asyncio.sleep(0.01); return True
win.dev.engrave = fake_engrave; win.dev.wait_done = fake_wait

win.open_grid(); win.update()
d = win.grid_dlg
check(d is not None and len(d.grid_data["cells"]) == 16, "grille 4 x 4 par défaut")
print("     " + d.lbl_info.cget("text").replace("\n", " "))
d.v_rows.set(3); d.v_cols.set(2); d.rebuild(); win.update()
check(len(d.grid_data["cells"]) == 6 and d.grid_data["powers"] == [40, 70, 100] and d.grid_data["depths"] == [20, 80],
      "grille 3 x 2 : puissances 40/70/100, profondeurs 20/80")
win.var_power.set(100); win.var_depth.set(95)          # reglage principal, ne doit PAS servir
d.v_lab_power.set(55); d.v_lab_depth.set(35); d.rebuild()
d.on_go()
for _ in range(800):                    # 3 s de repos entre deux gravures : ~20 s pour 7 gravures
    win.update(); time.sleep(0.05)
    if not d.running:
        break
check(not d.running and len(d.done_cells) == 6, f"6 cases gravées l'une après l'autre ({len(d.done_cells)})")
check(len(sent_jobs) == 7, f"7 gravures envoyées (étiquettes + 6 cases) : {len(sent_jobs)}")
xy = {core.start_xy(j["w"], j["h"]) for j in sent_jobs}
check(len(xy) == 1, "toutes les gravures à la même position (même taille d'image)")
check(len({j["name"] for j in sent_jobs}) == len(sent_jobs),
      "chaque gravure a son propre nom de fichier (sinon le laser regrave le premier)")
check([(j["power"], j["depth"]) for j in sent_jobs[1:]] == [(40, 20), (40, 80), (70, 20), (70, 80), (100, 20), (100, 80)],
      "réglage de chaque case = sa ligne / sa colonne")
check((sent_jobs[0]["power"], sent_jobs[0]["depth"]) == (55, 35),
      "étiquettes gravées avec LEUR réglage (55 / 35), pas celui de la fenêtre principale")
check((win.cfg.get("grid_label_power"), win.cfg.get("grid_label_depth")) == (55, 35),
      "réglage des étiquettes retenu pour la prochaine fois")
check(A.load_cfg().get("grid_label_power") == 55, "réglage des étiquettes enregistré dans le fichier de réglages (dossier de test)")

# clic sur la case (ligne 2, colonne 1) -> puissance 70, profondeur 80
d.draw(); win.update()
ox, oy, k = d._map
c = d.grid_data["cells"][3]; x0, y0, x1, y1 = c["box"]
d.on_click(SimpleNamespace(x=ox + (x0 + x1) / 2 * k, y=oy + (y0 + y1) / 2 * k))
check(d.selected == 3 and (c["power"], c["depth"]) == (70, 80), "clic sur la case 70 % / 80 %")
d.apply()
check((win.var_power.get(), win.var_depth.get()) == (70, 80), "réglage appliqué à la fenêtre principale")
d.save()
m = A.materials_effective().get("Papier épais test")
check(m and (m["power"], m["depth"], m["origin"]) == (70, 80, "perso"), "enregistré comme matériau personnel")
check(win.var_material.get() == "Papier épais test", "matériau sélectionné dans la fenêtre principale")

# ARRET pendant la grille : le laser arrete ne signale jamais la fin ; la fenetre doit se liberer
from lp1device import LP1Device
async def fake_write(fr, delay=0): pass
async def engrave_no_end(job, start=True):
    win.dev.done_at_start = getattr(win.dev, "done_count", 0); win.dev.stop_requested = False
    return True
win.dev._write = fake_write; win.dev.engrave = engrave_no_end
win.dev.wait_done = LP1Device.wait_done.__get__(win.dev)          # la VRAIE attente
d.on_go()
for _ in range(20):
    win.update(); time.sleep(0.05)
check(d.running, "grille en cours, le laser ne signale pas la fin")
d.on_stop(); t0 = time.time()
while d.running and time.time() - t0 < 5:
    win.update(); time.sleep(0.05)
check(not d.running and "arrêtée" in d.lbl_run.cget("text"),
      f"Arrêter libère la fenêtre ({time.time() - t0:.1f} s) : « {d.lbl_run.cget('text')} »")
d.close(); win.destroy()
print("TOUT EST OK" if ok else "IL Y A DES ECHECS")
