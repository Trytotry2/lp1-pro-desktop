"""Analyse les trames image D0 du LP1 pour valider l'hypothese (X, Y, longueur).
Usage: python -I parse_d0.py <btsnoop_file>
"""
import sys, struct
from collections import Counter

def records(path):
    with open(path, "rb") as f:
        if f.read(8) != b"btsnoop\x00":
            print("magic?"); return
        f.read(8)
        while True:
            h = f.read(24)
            if len(h) < 24:
                return
            _o, incl, flags, _d, _t = struct.unpack(">IIIIq", h)
            pkt = f.read(incl)
            if len(pkt) < incl:
                return
            yield ("RX" if flags & 1 else "TX"), pkt

def carve(pkt):
    i, n = 0, len(pkt)
    while i + 3 <= n:
        if pkt[i] == 0xAA and pkt[i+1] == 0xBB:
            ln = pkt[i+2]
            if ln >= 2:
                data = pkt[i+3:i+3+(ln-2)]
                s = pkt[i+3+(ln-2):i+5+(ln-2)]
                if len(data) == ln-2 and len(s) == 2 and struct.pack(">H", sum(data) & 0xFFFF) == bytes(s):
                    yield data
                    i += ln + 3
                    continue
        i += 1

# recupere les trames D0 TX dans l'ordre
d0 = []
for direction, pkt in records(sys.argv[1]):
    if direction != "TX":
        continue
    for data in carve(pkt):
        if data and data[0] == 0xD0:
            idx = (data[1] << 8) | data[2]
            d0.append((idx, data))

# decoupe en sessions quand l'index repart a 0
sessions, cur = [], []
for idx, data in d0:
    if idx == 0 and cur:
        sessions.append(cur); cur = []
    cur.append((idx, data))
if cur:
    sessions.append(cur)

print(f"{len(d0)} trames D0 TX, {len(sessions)} session(s) d'image")
sess = sessions[-1]
print(f"\n=== Derniere session : {len(sess)} trames ===")
idx0, meta = sess[0]
print(f"Trame meta (index {idx0}): {meta.hex().upper()}")

# concatene les charges utiles des trames de donnees (index >= 1), en sautant
# l'octet 3 (= longueur interne du chunk, observe = 0xD8)
blob = bytearray()
for idx, data in sess:
    if idx == 0:
        continue
    chunk = data[4:]  # saute D0(1) + index(2) + lenInterne(1)
    blob += chunk

words = [ (blob[i] << 8) | blob[i+1] for i in range(0, len(blob) - 1, 2) ]
print(f"\nDonnees segments : {len(blob)} octets = {len(words)} mots 16 bits")
ntri = len(words) // 3
tri = [ (words[3*k], words[3*k+1], words[3*k+2]) for k in range(ntri) ]
print(f"{ntri} triplets. 12 premiers (col1, col2, col3) :")
for t in tri[:12]:
    print("   ", t)

col2 = [t[1] for t in tri]
mono = all(col2[i] <= col2[i+1] for i in range(len(col2)-1))
print(f"\ncol2 (hypothese Y) : min={min(col2)} max={max(col2)} monotone_croissante={mono}")
col1 = [t[0] for t in tri]; col3 = [t[2] for t in tri]
print(f"col1 (hypothese X) : min={min(col1)} max={max(col1)}")
print(f"col3 (hypothese longueur) : min={min(col3)} max={max(col3)}  top={Counter(col3).most_common(5)}")
# verif X + longueur <= largeur plausible
over = [t for t in tri if t[0] + t[2] > 700]
print(f"triplets avec X+long > 700 (incoherents si X,long) : {len(over)}")
