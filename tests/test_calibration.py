"""Calibration : pinceau le long des traces + analyse des verdicts (sans laser, sans fenetre)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import lp1core as core

ok = True
def check(c, m):
    global ok
    print(("OK   " if c else "ECHEC") + " " + m); ok = ok and c

sq = [(0, 0), (80, 0), (80, 80), (0, 80), (0, 0)]          # carre de 8 mm, depart en haut a gauche

# pinceau : rien, debut, ailleurs
m = core.miss_stats(sq, [])
check(m == {"start_mm": 0.0, "other_mm": 0.0, "length_mm": 32.0}, f"sans pinceau : rien de raté {m}")
strokes = [(x, 0, 8) for x in range(0, 50, 5)]              # 5 mm peints depuis le depart, rayon 0,8 mm
m = core.miss_stats(sq, strokes)
check(5.0 <= m["start_mm"] <= 6.0, f"début raté mesuré ~5 mm : {m['start_mm']} mm")
check(m["other_mm"] <= 1.5, f"pas de manque ailleurs (à part l'arrivée sur le coin) : {m['other_mm']} mm")
m = core.miss_stats(sq, [(80, y, 8) for y in range(20, 60, 5)])   # au milieu du cote droit
check(m["start_mm"] == 0 and 3.5 <= m["other_mm"] <= 6, f"manque ailleurs ~4,8 mm, pas au départ : {m}")

# rejoue une grille reelle du 23/12 (3 x 3, puissance 90-100, profondeur 60-80)
def cell(p, d, v, start=0.0, other=0.0):
    return {"power": p, "depth": d, "verdict": v, "start_mm": start, "other_mm": other, "length_mm": 32.0}
grid = [cell(90, 60, "partiel", 6), cell(90, 70, "bien", 3), cell(90, 80, "trop", 3),
        cell(95, 60, "partiel", 6), cell(95, 70, "bien", 3), cell(95, 80, "trop", 3),
        cell(100, 60, "rien"),      cell(100, 70, "bien", 3), cell(100, 80, "trop", 3)]
r = core.analyze_calibration(grid)
for n in r["notes"]:
    print("     " + n)
check(r["random"] == [6], f"case 7 reconnue comme raté au hasard ({[i + 1 for i in r['random']]})")
check((r["power"], r["depth"]) == (90, 70), f"conseil = case 2 (90 / 70), celle choisie à l'œil : {r['power']} / {r['depth']}")
seen = max(c["start_mm"] for c in grid if c["depth"] == r["depth"])
check(r["overlap"] >= seen + 2, f"repasse conseillée ({r['overlap']:g} mm) >= début raté vu à ce réglage ({seen:g} mm) + 2")
r2 = core.analyze_calibration(grid, preferred=4)
check((r2["power"], r2["depth"]) == (95, 70), "le choix de l'utilisateur l'emporte s'il est noté « bien »")
r3 = core.analyze_calibration(grid, preferred=6)
check((r3["power"], r3["depth"]) == (90, 70) and any("pas notée" in n for n in r3["notes"]),
      "choix d'une case ratée : conseil automatique + explication")

# modele temps : le debut rate est proportionnel a la vitesse
g = [cell(90, 50, "bien", 10), cell(90, 75, "bien", 5), cell(90, 90, "bien", 2)]
r = core.analyze_calibration(g)
check(r["model"] == "temps", f"début raté proportionnel à la vitesse -> temps d'allumage ({r['model']})")
g = [cell(90, 50, "bien", 6), cell(90, 75, "bien", 6), cell(90, 90, "bien", 6)]
check(core.analyze_calibration(g)["model"] == "distance", "début raté constant -> distance fixe")

# repasse deja utilisee pendant la grille : elle s'ajoute
r = core.analyze_calibration(grid, overlap_used=4)
check(r["overlap"] == core.analyze_calibration(grid)["overlap"] + 4, "repasse déjà utilisée ajoutée au conseil")

# aucune case reussie -> nouvelle grille resserree
g = [cell(80, 50, "rien"), cell(80, 60, "partiel", 0, 12), cell(80, 70, "trop"), cell(80, 80, "trop")]
r = core.analyze_calibration(g)
check(r["power"] is None and r["new_grid"] and r["new_grid"]["d_lo"] == 60 and r["new_grid"]["d_hi"] == 70,
      f"aucune case réussie : nouvelle grille proposée {r['new_grid']}")
check(core.analyze_calibration([cell(80, 50, "trop")])["power"] is None, "tout trop fort : pas de conseil inventé")

# grille reelle telle qu'elle a ete NOTEE dans l'outil (capture du 23/12) : case 7 peinte en
# entier avec le verdict « partiel » ; debuts rates : 8 mm (cases 1, 3, 4, 5), 2 mm (6, 9), 6 mm (8)
real = [cell(90, 60, "partiel", 8), cell(90, 70, "bien"),         cell(90, 80, "trop", 8),
        cell(95, 60, "partiel", 8), cell(95, 70, "partiel", 8),   cell(95, 80, "trop", 2),
        cell(100, 60, "partiel", 32), cell(100, 70, "partiel", 6), cell(100, 80, "trop", 2)]
r = core.analyze_calibration(real, preferred=1)
for n in r["notes"]:
    print("     " + n)
check(r["quality"][6] == "rien" and r["random"] == [6], "case 7 peinte en entier = « rien », raté au hasard")
check((r["power"], r["depth"]) == (90, 70), "réglage : case 2 (90 / 70)")
check(8 <= r["overlap"] <= 12, f"repasse raisonnable (début raté max 8 mm) : {r['overlap']} mm, modèle {r['model']}")
print("TOUT EST OK" if ok else "IL Y A DES ECHECS")
