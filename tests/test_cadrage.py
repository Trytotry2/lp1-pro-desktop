"""Cadrage continu : choix rectangle / contour, pour tous les styles (faux laser).
Ne touche jamais aux vrais reglages (dossier temporaire)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import os, tempfile, time
from PIL import Image, ImageDraw, ImageFont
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

win = A.App(); win.update(); win.connected = True
got = []
async def fake_pp(job, power=2, interval=3.0):
    got.append((job, interval)); return True
async def fake_stop():
    return None
win.dev.start_path_preview = fake_pp; win.dev.stop_preview = fake_stop

src = Image.new("L", (900, 260), 255)
ImageDraw.Draw(src).text((20, 20), "Bonjour", fill=0, font=ImageFont.truetype("arialbd.ttf", 180))
win.src = src; win.var_side.set("h"); win.var_mm.set("9.2"); win.var_style.set("Trait")
win._refresh(); pump(win)
w, h = win.rendered.size

def frame(mode):
    win.var_frame_mode.set(mode)
    win.on_preview(); pump(win, 0.2)
    job, interval = got[-1]
    log = win.log.get("end-2l", "end-1c")
    win.on_preview(); pump(win, 0.2)
    return job, interval, log

job, iv, log = frame("Contour")
check("forme du dessin" in log and iv > 1, f"Trait + contour : le point suit les lettres en continu ({iv:.1f} s)")
job_r, iv_r, log_r = frame("Rectangle")
check("cadre" in log_r and (job_r["w"], job_r["h"]) == (w, h), "Trait + rectangle : le cadre de l'image, en continu")
check(job["xy"][0] >= job_r["xy"][0] and job["xy"][1] >= job_r["xy"][1], "le contour tombe dans le cadre")
check(win.cfg.get("frame_mode") == "Rectangle", "choix retenu")

# photo tramee : toujours le cadre, meme en mode contour
photo = Image.effect_noise((300, 300), 80)
win.src = photo; win.var_style.set("Tramé"); win._refresh(); pump(win)
job_p, _, log_p = frame("Contour")
check("cadre" in log_p, "photo tramée : le cadre (trop de petits contours)")

# changer de choix PENDANT le cadrage : relance avec le nouveau choix
win.src = src; win.var_style.set("Trait"); win._refresh(); pump(win)
win.var_frame_mode.set("Rectangle"); win.on_preview(); pump(win, 0.2)
n = len(got)
win.var_frame_mode.set("Contour"); win._frame_mode_changed(); pump(win, 0.2)
check(len(got) == n + 1 and win.previewing and "forme du dessin" in win.log.get("end-2l", "end-1c"),
      "changement pendant le cadrage : relancé aussitôt en contour")
win.on_preview(); pump(win, 0.2)

# trait de centrage horizontal : au milieu par defaut, deplace a la souris, suivi par le laser
win.var_frame_mode.set("TraitH"); win._frame_mode_changed(); pump(win, 0.2)
blue = [i for i in win.canvas.find_all() if win.canvas.type(i) == "line" and win.canvas.itemcget(i, "fill") == "#00b0ff"]
check(len(blue) == 1, "trait de centrage dessiné sur l'aperçu")
job, iv, log = frame("TraitH")
ox, oy = (1000 - w) // 2, (1000 - h) // 2
check(abs(job["xy"][1] - (oy + h / 2)) <= 1 and job["w"] == w and "horizontal" in log,
      f"laser : trait horizontal au milieu de l'image, sur toute la largeur ({log.split('le point suit ')[-1][:60]})")
win.on_preview(); pump(win, 0.2)                      # cadrage en cours pendant le deplacement
dx, dy, k2 = win._disp
target = int(h * 0.3)
ev = type("E", (), {"x": dx + w * k2 / 2, "y": dy + target * k2})()
win._zone_press(ev); win._zone_drag(ev); win._zone_release(ev); pump(win, 0.3)
job2 = got[-1][0]
check(abs(win._guide_pos("y") - target) <= 1 and abs(job2["xy"][1] - (oy + target)) <= 1,
      f"trait déplacé à la souris ({win._guide_pos('y') / 10:.1f} mm du haut) : le laser suit aussitôt")
check(not getattr(win, "zone", None), "déplacer le trait ne trace pas de zone à regraver")
win.on_preview(); pump(win, 0.2)
win.var_frame_mode.set("TraitV"); win._frame_mode_changed()
job3, _, log3 = frame("TraitV")
check(abs(job3["xy"][0] - (ox + w / 2)) <= 1 and "vertical" in log3, "trait vertical au milieu de la largeur (à 1 point près)")
win.var_frame_mode.set("Rectangle"); win._frame_mode_changed(); pump(win, 0.1)
check(not [i for i in win.canvas.find_all() if win.canvas.type(i) == "line"
           and win.canvas.itemcget(i, "fill") == "#00b0ff"], "retour au rectangle : le trait bleu disparaît")

# le laser REFUSE le fichier d'apercu (encore occupe) : le bouton ne doit pas mentir
async def refused(job, power=2, interval=3.0):
    return False
win.dev.start_path_preview = refused
win.on_preview(); pump(win, 0.5)
check(not win.previewing and win.btn_preview.cget("text") == "Cadrage : démarrer"
      and "non démarré" in win.log.get("end-2l", "end-1c"),
      "aperçu refusé par le laser : bouton revenu à « démarrer » + message")
win.destroy()
print("TOUT EST OK" if ok else "IL Y A DES ECHECS")
