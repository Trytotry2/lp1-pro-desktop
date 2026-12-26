"""Contours (image -> traces) : verifications exactes, sans laser.
Sans simplification, la somme des aires signees des contours (tour exterieur positif, trous negatifs)
doit egaler EXACTEMENT le nombre de points noirs : rien d'oublie, rien d'invente."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import random, time
from PIL import Image, ImageDraw, ImageFont
import lp1core as core

ok = True
def check(c, m):
    global ok
    print(("OK   " if c else "ECHEC") + " " + m); ok = ok and c

def area(p):                                  # aire signee (repere y vers le bas)
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(p, p[1:])) / 2

def black(img):
    return img.histogram()[0] if img.mode == "L" else sum(1 for v in img.getdata() if v < 128)

def bw(img):
    return img.point(lambda v: 0 if v < 128 else 255)

# 1. carre plein 10 x 10 -> un contour, 4 coins
im = Image.new("L", (30, 30), 255); ImageDraw.Draw(im).rectangle((5, 5, 14, 14), fill=0)
c = core.trace_contours(im, tolerance=0)
check(len(c) == 1 and len(c[0]) == 5 and c[0][0] == c[0][-1], f"carré plein : 1 contour de 4 coins ({c})")
check(sorted(set(c[0])) == [(5, 5), (5, 15), (15, 5), (15, 15)], "coins exacts sur les bords des pixels")

# 2. anneau -> 2 contours (tour + trou), aires = points noirs
im = Image.new("L", (40, 40), 255); d = ImageDraw.Draw(im)
d.rectangle((5, 5, 34, 34), fill=0); d.rectangle((12, 12, 27, 27), fill=255)
c = core.trace_contours(im, tolerance=0)
check(len(c) == 2 and abs(sum(area(p) for p in c)) == black(im), f"anneau : 2 contours, aire = {black(im)} points")

# 3. deux pixels qui se touchent par un coin -> 2 contours separes
im = Image.new("L", (10, 10), 255); im.putpixel((3, 3), 0); im.putpixel((4, 4), 0)
c = core.trace_contours(im, tolerance=0, min_len=0)
check(len(c) == 2, f"pixels en diagonale : 2 contours séparés ({len(c)})")

# 4. images au hasard : aire exacte, contours fermes, dans le cadre
random.seed(7); bad = 0
for k in range(60):
    w, h = random.randint(5, 60), random.randint(5, 60)
    im = Image.new("L", (w, h), 255)
    for _ in range(random.randint(0, w * h // 2)):
        im.putpixel((random.randrange(w), random.randrange(h)), 0)
    c = core.trace_contours(im, tolerance=0, min_len=0)
    good = abs(sum(area(p) for p in c)) == black(im) and all(p[0] == p[-1] for p in c) \
        and all(0 <= x <= w and 0 <= y <= h for p in c for x, y in p)
    bad += not good
check(bad == 0, f"60 images aléatoires : aire exacte, contours fermés, dans le cadre ({bad} écart)")

# 5. texte reel a la taille de gravure + simplification
im = Image.new("L", (500, 160), 255)
ImageDraw.Draw(im).text((10, 10), "Bonjour 8", fill=0, font=ImageFont.truetype("arialbd.ttf", 120))
im = bw(im)
t0 = time.time(); c0 = core.trace_contours(im, tolerance=0, min_len=0); c1 = core.trace_contours(im)
dt = time.time() - t0
n0, n1 = sum(len(p) for p in c0), sum(len(p) for p in c1)
check(abs(sum(area(p) for p in c0)) == black(im), "texte « Bonjour 8 » : aire exacte sans simplification")
check(n1 < n0 / 2, f"simplification : {n0} -> {n1} points")
a1 = abs(sum(area(p) for p in c1))
check(abs(a1 - black(im)) / black(im) < 0.03, f"simplifié : aire à {100 * abs(a1 - black(im)) / black(im):.2f} % près")
print(f"     {len(c1)} contours (« o », « a », « 8 » ont leurs trous), {dt:.2f} s pour les 2 calculs")

# 6. grande image 1000 x 1000 (cas extreme) : temps raisonnable
im = Image.new("L", (1000, 1000), 255)
ImageDraw.Draw(im).ellipse((50, 50, 950, 950), fill=0)
t0 = time.time(); c = core.trace_contours(im); dt = time.time() - t0
check(len(c) == 1 and dt < 8, f"disque de 90 mm : 1 contour de {len(c[0])} points en {dt:.1f} s")

# 7. fichier de traces + apercu continu
job = core.build_path_job(c1, 90, 1, 60)
pv, dur = core.contour_preview_job(c1)
check(job["mode"] == 0x30 and (pv["w"], pv["h"]) == (job["w"], job["h"]) and pv["name"] != job["name"],
      f"fichier gravé ({len(job['d0'])} trames) et fichier d'aperçu ({len(pv['d0'])} trames, "
      f"{dur:.0f} s par passage) : même cadre, noms différents")

# 8. placement dans un cadre (case d'une grille) : la case reste a SA place
frame = (330, 300)                          # grille de 33 x 30 mm
cell = [[(100, 60), (160, 60), (160, 120), (100, 120), (100, 60)]]
j = core.build_path_job(cell, 90, 1, 60, frame=frame)
ox, oy = (1000 - 330) // 2, (1000 - 300) // 2
body = b"".join(core.unwrap(f)[4:4 + core.unwrap(f)[3]] for f in j["d0"][1:])
first = (int.from_bytes(body[4:6], "big"), int.from_bytes(body[6:8], "big"))
check(first == (ox + 100, oy + 60), f"point de départ absolu = origine du cadre + position dans la grille {first}")
check(j["xy"] == (ox + 100, oy + 60) and (j["w"], j["h"]) == (60, 60), "en-tête : X, Y = coin de la case, L, H = 6 mm")
check(core.unwrap(j["tail"][1])[8:12] == core.u16(ox + 100) + core.u16(oy + 60), "commande de gravure à la même position")
check(core.path_preview_frame(j["name"], 60, 60, 2, j["xy"])[9:13] == core.u16(ox + 100) + core.u16(oy + 60),
      "aperçu du tracé à la même position")
check(core.unwrap(core.pause_frame(j, 90, 60))[8:12] == core.u16(ox + 100) + core.u16(oy + 60), "pause / reprise à la même position")
# sans cadre : identique a la regle de l'appli (centre)
j2 = core.build_path_job(cell, 90, 1, 60)
check(j2["xy"] == ((1000 - 60) // 2, (1000 - 60) // 2), "sans cadre : centré comme dans l'appli")

# 9. repasse sur un PETIT contour (point du « i », ~6 mm de tour) : plusieurs tours si besoin
dot = [[(0, 0), (15, 0), (15, 15), (0, 15), (0, 0)]]                  # 6 mm de tour
o = core.overlap_paths(dot, 10)
check(abs(core.path_length_mm(o) - 16.0) < 0.05, f"point de 6 mm + repasse 10 mm = 16 mm tracés ({core.path_length_mm(o):.1f})")
big = [[(0, 0), (300, 0), (300, 300), (0, 300), (0, 0)]]
check(abs(core.path_length_mm(core.overlap_paths(big, 10)) - 130.0) < 0.05, "grand contour : 120 + 10 mm, inchangé")
check(core.overlap_paths([[(0, 0), (100, 100)]], 10) == [[(0, 0), (100, 100)]], "tracé ouvert : inchangé")
print("TOUT EST OK" if ok else "IL Y A DES ECHECS")
