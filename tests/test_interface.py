"""Test de l'interface sans laser : construit la fenetre (masquee), charge une image,
applique un materiau, ouvre/ferme la fenetre des materiaux, verifie la reduction auto de taille.
N'ecrit aucun fichier de reglages (materiaux.json / mes-reglages.json non modifies)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import sys, os
import app as A
import lp1core as core

# le test ne doit JAMAIS toucher aux vrais fichiers de reglages : on les redirige vers un dossier temporaire
import tempfile
_tmp = tempfile.mkdtemp(prefix="lp1-test-")
A.CONFIG = os.path.join(_tmp, "config.json")
A.PRESETS = os.path.join(_tmp, "mes-reglages.json")
A.MATERIALS_FILE = os.path.join(_tmp, "materiaux.json")

ok = True
def check(cond, msg):
    global ok
    print(("OK   " if cond else "ECHEC") + " " + msg); ok = ok and cond

win = A.App(); win.withdraw(); win.update()
check(win.cb_material.cget("values")[0] == A.CUSTOM, "liste des matériaux chargée")

win.src = core.load_image(sys.argv[1]); win.var_side.set("h"); win.var_mm.set("20")
win._refresh(); win.update(); win.after(400); win.update()
win._refresh(); win.update()
check(win.rendered is not None, f"image rendue : {win.rendered.size if win.rendered else None}")
check(win.rendered.size[0] <= 1000 and win.rendered.size[1] <= 1000, "réduite sous 100 mm")
print("     case taille =", win.var_mm.get(), "mm ;", win.lbl_dims.cget("text").replace("\n", " / "))

win.var_material.set("Bois"); win.on_material()
check((win.var_power.get(), win.var_depth.get()) == (100, 80), "matériau Bois : 100 % / 80 %")
win.var_power.set(55); win.on_laser_setting()
check(win.var_material.get() == A.CUSTOM, "puissance touchée à la main : passe en Personnalisé")

win.var_thresh.set(200); win.var_bright.set(1.7); win.reset_image()
check((win.var_thresh.get(), win.var_bright.get()) == (128, 1.0), "bouton Tout remettre par défaut")

s = win.current_settings(); win.var_style.set("Crayon"); win.apply_settings(s)
check(win.var_style.get() == s["style"], "enregistrer / recharger des réglages (en mémoire)")

d = A.MaterialsDialog(win); win.update()
check(len(d.tree.get_children()) == len(core.MATERIALS), "fenêtre matériaux : 12 lignes LaserPecker")
d.close(); win.update()

print("     info :", win.lbl_info.cget("text").replace("\n", " / "))

# messages simules du laser (trames reelles du 22/12)
import lp1core as C
win._handle("connected", {"address": "00:00:00:00:00:00", "version": "0000C801239CC603",
                          "firmware": 200, "model": C.set_model(200), "hardware": "01239CC6"})
check(win.connected and "LP1 Pro, firmware 200" in win.lbl_state.cget("text"), "connexion : modèle et firmware affichés")
check(win.row_pv_power.winfo_manager() == "", "LP1 Pro : curseur « point de cadrage » caché, comme dans l'appli")
st = C.parse_status(C.unwrap(bytes.fromhex("AABB0F0006FF00641E00000009F499160333")))
win._handle("status", st)
check("au repos, 22 °C" in win.lbl_state.cget("text"), "état au repos avec température")
win.engraving = True
st = C.parse_status(C.unwrap(bytes.fromhex("AABB0F00010130641E00000009F499160260")))
win._handle("progress", st)
check(win.pb_engrave["value"] == 48 and "22 °C" in win.lbl_state.cget("text"), "gravure : 48 % et température")
win.engraving = False
check(C.depth_to_speed(70) == 0x1E, "règle profondeur -> vitesse avec le firmware lu (200)")
win.destroy()
print("TOUT EST OK" if ok else "IL Y A DES ECHECS")
