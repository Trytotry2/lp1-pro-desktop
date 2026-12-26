"""Compare notre encodeur mode 40 a une transposition LITTERALE de la boucle Java de l'appli
officielle (com.hingin.coredata.code.DataHandle.bitmapToPath), sur des images de test.
Aucune donnee personnelle : images generees. Usage : python test_segments_appli.py
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import random, struct
from PIL import Image
import lp1core as core

def java_bitmap_to_path(img, depth=128):
    """Transposition ligne a ligne de bitmapToPath (y compris ses cas limites)."""
    w, h = img.size; px = img.load()
    out = bytearray()
    i3 = 0; z2 = True; z3 = True
    ptx = 0
    def b2(v):
        return struct.pack(">H", v & 0xFFFF)
    while z2:
        y_bytes = b2(i3)
        if z3:
            i4 = 0; state = "FAFA"
            for i2 in range(w):
                z4 = z3
                if px[i2, i3] < depth:
                    if state == "FAFA":
                        ptx = i2; out += b2(i2) + y_bytes; state = "FFFF"; i4 = 0
                    if state == "FFFF":
                        i4 += 1
                    if i2 == w - 1:
                        if ptx + i4 > w:
                            i4 -= 1
                        z3 = False
                        out += b2(i4); i4 = 0; state = "FAFA"
                    else:
                        z3 = False
                else:
                    if state == "FFFF":
                        out += b2(i4); state = "FAFA"; z3 = z4; i4 = 0
                    else:
                        z3 = z4
        else:
            state = "FAFA"; i6 = 0
            for i5 in range(w - 1, -1, -1):
                z5 = z3
                if px[i5, i3] < depth:
                    if state == "FAFA":
                        ptx = i5; out += b2(i5 + 1) + y_bytes; state = "FFFF"; i6 = 0
                    if state == "FFFF":
                        i6 += 1
                    if i5 == 0:
                        if ptx - i6 < -1:
                            i6 = ptx
                        out += b2(i6); i6 = 0; state = "FAFA"
                    z3 = True
                elif state == "FFFF":
                    out += b2(i6); state = "FAFA"; z3 = z5; i6 = 0
                else:
                    z3 = z5
        i3 += 1
        if i3 >= h:
            z2 = False
    return bytes(out)

def img_from(rows):
    h = len(rows); w = len(rows[0])
    im = Image.new("L", (w, h), 255); p = im.load()
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            if c == "#":
                p[x, y] = 0
    return im

cases = {
    "lignes vides au milieu": ["..##....", "........", "........", ".###..#.", "........", "#......#", "##....##"],
    "segments colles aux bords": ["########", "#......#", "##....##", "........", "#.#.#.#."],
    "image vide": ["......", "......"],
    "une seule ligne": ["..###..##."],
}
ok = True
for name, rows in cases.items():
    im = img_from(rows)
    a, b = core.encode_segments(im), java_bitmap_to_path(im)
    print(f"{'OK   ' if a == b else 'ECHEC'} {name} ({len(a)//6} segments)")
    ok &= a == b
random.seed(1)
for k in range(300):
    w, h = random.randint(1, 40), random.randint(1, 30)
    im = Image.new("L", (w, h), 255); p = im.load()
    dens = random.random()
    for y in range(h):
        if random.random() < 0.3:
            continue                       # lignes vides
        for x in range(w):
            if random.random() < dens:
                p[x, y] = 0
    a, b = core.encode_segments(im), java_bitmap_to_path(im)
    if a != b:
        print(f"ECHEC image aleatoire {k} ({w}x{h})"); ok = False; break
else:
    print("OK    300 images aleatoires (lignes vides, bords, densites variees)")
print("TOUT EST CONFORME A L'APPLI" if ok else "DIFFERENCES AVEC L'APPLI")
