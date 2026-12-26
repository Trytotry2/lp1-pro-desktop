"""Theme clair / sombre : application, recoloration en direct, choix retenu.
Ne touche jamais aux vrais reglages (dossier temporaire)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import json, os, tempfile, time
import app as A

_tmp = tempfile.mkdtemp(prefix="lp1-test-")
A.CONFIG = os.path.join(_tmp, "config.json"); A.PRESETS = os.path.join(_tmp, "p.json")
A.MATERIALS_FILE = os.path.join(_tmp, "m.json")
json.dump({"theme": "dark"}, open(A.CONFIG, "w"))

ok = True
def check(c, m):
    global ok
    print(("OK   " if c else "ECHEC") + " " + m); ok = ok and c

def pump(win, s=0.2):
    t0 = time.time()
    while time.time() - t0 < s:
        win.update(); time.sleep(0.02)

win = A.App(); pump(win)
check(A.C["name"] == "dark" and win.btn_theme.cget("text") == "Thème clair", "démarrage en thème sombre")
check(str(win.lbl_state.cget("foreground")).lower() == A.THEMES["dark"]["err"], "« Non connecté » en rouge du thème sombre")
check(str(win.log.cget("bg")).lower() == A.THEMES["dark"]["log_bg"], "journal aux couleurs du thème sombre")
check(win.btn_engrave.cget("style") == "Go.Accent.TButton", "GRAVER en bouton d'accent")
check(str(win.btn_stop.cget("bg")).lower() == A.THEMES["dark"]["danger"], "ARRÊT en rouge")
win._toggle_theme(); pump(win)
check(A.C["name"] == "light" and win.btn_theme.cget("text") == "Thème sombre", "passage en thème clair")
check(str(win.lbl_state.cget("foreground")).lower() == A.THEMES["light"]["err"], "« Non connecté » recoloré pour le thème clair")
check(str(win.log.cget("bg")).lower() == A.THEMES["light"]["log_bg"], "journal recoloré")
check(str(win.canvas.cget("bg")).lower() == A.THEMES["light"]["canvas"], "fond de l'aperçu recoloré")
check(str(win.lbl_style.cget("foreground")).lower() == A.THEMES["light"]["muted"], "textes secondaires recolorés")
check(json.load(open(A.CONFIG)).get("theme") == "light", "choix du thème retenu")
for t in A.THEMES.values():                           # couleurs recolorables toutes distinctes
    keys = ("muted", "ok", "err", "warn", "link", "canvas", "bg", "danger", "log_bg", "log_fg")
    vals = [t[k].lower() for k in keys]
    check(len(set(vals)) == len(vals), "palette sans doublon (sinon la recoloration confond deux rôles)")
win._toggle_theme(); pump(win)
check(A.C["name"] == "dark" and str(win.lbl_state.cget("foreground")).lower() == A.THEMES["dark"]["err"],
      "retour au thème sombre")
win.destroy()
print("TOUT EST OK" if ok else "IL Y A DES ECHECS")
