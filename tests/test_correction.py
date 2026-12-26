"""Correction des rates : morceaux sous le pinceau, allers-retours, conseil (sans laser)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import lp1core as core

ok = True
def check(c, m):
    global ok
    print(("OK   " if c else "ECHEC") + " " + m); ok = ok and c

sq = [(0, 0), (200, 0), (200, 200), (0, 200), (0, 0)]       # carre de 20 mm, depart en haut a gauche

# pinceau au milieu du cote droit (y de 80 a 120) -> un morceau ~4 mm + 1 mm de chaque cote
st = [(200, y, 10) for y in range(80, 121, 5)]
pc = core.brushed_pieces([sq], st)
L = core.path_length_mm(pc)
check(len(pc) == 1 and all(x == 200 for x, _ in pc[0]), f"un morceau, sur le côté droit : {pc}")
check(7.5 <= L <= 8.5, f"longueur = peint (~6 mm avec le rayon) + 2 x 1 mm : {L:.1f} mm")

# morceau a cheval sur le point de depart (coin haut gauche) -> un seul morceau continu
st = [(x, 0, 10) for x in range(0, 31, 5)] + [(0, y, 10) for y in range(0, 31, 5)]
pc = core.brushed_pieces([sq], st)
check(len(pc) == 1, f"à cheval sur le départ : un seul morceau ({len(pc)})")
xs = [p for p in pc[0]]
check((0, 0) in xs and xs[0][0] == 0 and xs[-1][1] == 0, f"il passe par le coin de départ : {pc[0]}")

# deux zones peintes -> deux morceaux ; rien de peint -> rien
st = [(100, 0, 10), (100, 200, 10)]
check(len(core.brushed_pieces([sq], st)) == 2, "deux zones peintes : deux morceaux")
check(core.brushed_pieces([sq], []) == [], "rien de peint : rien à corriger")
check(core.brushed_pieces([sq], [(500, 500, 10)]) == [], "pinceau à côté du tracé : rien")

# aller-retour : couvre longueur + repasse, au moins un aller-retour
piece = [(0, 0), (40, 0)]                                   # 4 mm
pp = core.pingpong(piece, 10)
check(abs(core.path_length_mm([pp]) - 14.0) < 0.05, f"4 mm + 10 mm de repasse = 14 mm en allers-retours ({core.path_length_mm([pp]):.1f})")
check(all(y == 0 and 0 <= x <= 40 for x, y in pp), "reste sur le morceau (ne déborde pas)")
pp = core.pingpong([(0, 0), (300, 0)], 5)
check(abs(core.path_length_mm([pp]) - 60.0) < 0.05, "morceau long : au moins un aller-retour complet")

# correction_paths : elan sur le deja grave, regroupement, boucle entiere
big = [(0, 0), (200, 0), (200, 200), (0, 200), (0, 0)]                 # 80 mm de tour
show, burn = core.correction_paths([big], [(200, y, 10) for y in range(80, 121, 5)], 10)
Ls, Lb = core.path_length_mm(show), core.path_length_mm(burn)
check(len(show) == 1 and len(burn) == 1, "grand contour, une zone peinte : un morceau, un tracé")
check(abs(Lb - (Ls + 10)) < 0.3, f"tracé gravé = 10 mm d'élan + le morceau UNE fois ({Ls:.1f} -> {Lb:.1f} mm)")
check(burn[0][-1] == show[0][-1] and burn[0][0] == (160, 0) and (200, 0) in burn[0],
      f"l'élan part 10 mm AVANT le morceau en suivant le contour, coin compris : {burn[0][:3]}")
# petit lobe (~ 12 mm de tour) peint en deux touches separees d'un petit trou -> un seul morceau
lobe = [(0, 0), (30, 0), (30, 30), (0, 30), (0, 0)]
show, burn = core.correction_paths([lobe], [(15, 0, 8), (30, 20, 8)], 10)
check(len(show) == 1, f"deux touches proches sur un petit lobe : UN seul morceau ({len(show)})")
check(len(burn) == 1 and abs(core.path_length_mm(burn) - (12 + 10)) < 0.3,
      f"morceau + élan couvrent la boucle : boucle entière + 10 mm d'un trait ({core.path_length_mm(burn):.1f} mm)")
# deux zones eloignees sur le grand contour : deux morceaux distincts
show, burn = core.correction_paths([big], [(100, 0, 10), (100, 200, 10)], 10)
check(len(show) == 2 and len(burn) == 2, "deux zones éloignées : deux morceaux")
# morceau a cheval sur le depart du contour
show, burn = core.correction_paths([big], [(0, 0, 15)], 10)
check(len(show) == 1, f"à cheval sur le départ : un seul morceau ({len(show)})")

# conseil
base = {"material": "Papier", "power": 90, "depth": 70, "length_mm": 300, "missed_mm": 15}
h1 = [dict(base, passes=[{"power": 90, "depth": 70, "result": "corrige"}])] * 3
t, s = core.correction_advice(h1, "Papier")
check(s is None and "MÊME réglage" in t, f"corrigé au même réglage -> ratés au hasard : {t}")
h2 = [dict(base, passes=[{"power": 90, "depth": 70, "result": "rien"}, {"power": 95, "depth": 75, "result": "corrige"}])] * 3
t, s = core.correction_advice(h2, "Papier")
check(s == {"power": 95, "depth": 75}, f"corrigé seulement plus fort -> conseil 95 / 75 : {t}")
check(core.correction_advice(h2, "Bois")[1] is None, "autre matériau : pas de conseil inventé")
print("TOUT EST OK" if ok else "IL Y A DES ECHECS")
