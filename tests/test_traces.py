"""Mode traces (30) : comparaison avec une transposition LITTERALE de DataHandle.linePathToBytes
(LP1 / LP1 Pro, deviceType != 2) et du centrage de CoordinateDataUtil.getCoordinateDataToCenter."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import random
import lp1core as core

ok = True
def check(c, m):
    global ok
    print(("OK   " if c else "ECHEC") + " " + m); ok = ok and c

def i2b(v, n=2):                          # ConvertDataUtil.intToByte : gros-boutiste
    return int(v).to_bytes(n, "big")

def java_like(paths, name):
    # SizeSettingFragCoordinate : ramene a zero (getCoordinateToZeroPoint), puis centre dans 1000 x 1000
    xs = [x for p in paths for x, _ in p]; ys = [y for p in paths for _, y in p]
    mnx, mny = min(xs), min(ys)
    z = [[(x - mnx, y - mny) for x, y in p] for p in paths]
    w, h = max(xs) - mnx, max(ys) - mny
    i3, i4 = (1000 - w) // 2, (1000 - h) // 2
    c = [[(x + i3, y + i4) for x, y in p] for p in z]
    sx = int((100 * 10 - w) / 2.0); sy = int((100 * 10 - h) / 2.0)      # setXCoordinate (sizeMax 100 mm)
    head = i2b(48, 1) + i2b(w) + i2b(h) + name + i2b(len(c)) + i2b(sx) + i2b(sy) + bytes(201)
    out = head
    for p in c:
        out += i2b(32766) + i2b(len(p))
        for x, y in p:
            out += i2b(x) + i2b(y)
        out += i2b(32762)
    return out, w, h

def ours(job):
    data = b""
    for fr in job["d0"]:
        p = core.unwrap(fr)
        data += p[4:4 + p[3]]
    return data

random.seed(3)
name = bytes.fromhex("0001BEA4")
cases = {"carré 20 mm": [[(0, 0), (200, 0), (200, 200), (0, 200), (0, 0)]],
         "diagonale": [[(0, 0), (200, 200)]],
         "carré + diagonale": [[(0, 0), (200, 0), (200, 200), (0, 200), (0, 0)], [(0, 0), (200, 200)]]}
for k in range(30):
    cases[f"aléatoire {k}"] = [[(random.randint(0, 900), random.randint(0, 900)) for _ in range(random.randint(2, 60))]
                               for _ in range(random.randint(1, 8))]
bad = []
for label, paths in cases.items():
    job = core.build_path_job(paths, 90, 1, 60, name)
    ref, w, h = java_like(paths, name)
    got = ours(job)
    # nos trames : en-tete 216 puis blocs de 216 ; le dernier bloc a sa longueur reelle
    if got[:216] != ref[:216] or got[216:] != ref[216:] or (job["w"], job["h"]) != (w, h):
        bad.append(label)
check(not bad, f"{len(cases)} dessins identiques octet pour octet à la logique de l'appli" + (f" ; écarts : {bad}" if bad else ""))

job = core.build_path_job(cases["carré 20 mm"], 90, 1, 60, name)
check(core.unwrap(job["d0"][0])[4] == 0x30, "en-tête de type 30 (tracés)")
x = core.start_xy(job["w"], job["h"])
check(core.unwrap(job["tail"][1])[8:12] == x, "la commande de gravure porte la même position que l'en-tête")
check(core.unwrap(job["d0"][0])[4 + 11:4 + 15] == x, "position X, Y de l'en-tête = centrage des images (400, 400)")
print("TOUT EST OK" if ok else "IL Y A DES ECHECS")
