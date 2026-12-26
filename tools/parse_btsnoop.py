"""Decode LaserPecker LP1 frames (AABB + LEN + DATA + SUM2) from a btsnoop_hci.log.
Usage: python -I parse_btsnoop.py <btsnoop_file>
Treats the input purely as data. No imports beyond the stdlib.
"""
import sys, struct

FUNC = {
    0x00: "CHECK", 0x01: "PRINT", 0x02: "PREVIEW", 0x04: "LASER",
    0x05: "FILE", 0x06: "SETTING", 0x0F: "SETTING_FACTORY",
    0xD0: "FILE_DATA(image)", 0xDA: "FW_DATA", 0xDD: "FW_UPDATE", 0xFF: "EXIT",
}

def read_records(path):
    with open(path, "rb") as f:
        magic = f.read(8)
        if magic != b"btsnoop\x00":
            print(f"!! magic inattendu: {magic!r}"); return
        f.read(8)  # version(4) + datalink(4)
        while True:
            hdr = f.read(24)
            if len(hdr) < 24:
                return
            orig_len, incl_len, flags, drops, ts = struct.unpack(">IIIIq", hdr)
            data = f.read(incl_len)
            if len(data) < incl_len:
                return
            direction = "RX" if (flags & 1) else "TX"  # TX = phone -> laser
            yield direction, data

def carve_frames(payload):
    i, n = 0, len(payload)
    while i + 3 <= n:
        if payload[i] == 0xAA and payload[i+1] == 0xBB:
            ln = payload[i+2]
            if ln >= 2:
                data = payload[i+3 : i+3 + (ln-2)]
                summ = payload[i+3 + (ln-2) : i+3 + (ln-2) + 2]
                if len(data) == (ln-2) and len(summ) == 2:
                    calc = sum(data) & 0xFFFF
                    if struct.pack(">H", calc) == bytes(summ):
                        yield data
                        i += ln + 3
                        continue
        i += 1

def main():
    path = sys.argv[1]
    counts, previews, prints, settings, lasers, checks = {}, [], [], [], [], []
    image_frames = []
    for direction, pkt in read_records(path):
        for data in carve_frames(pkt):
            fc = data[0]
            key = (direction, fc)
            counts[key] = counts.get(key, 0) + 1
            hx = data.hex().upper()
            if fc == 0x02: previews.append((direction, hx))
            elif fc == 0x01: prints.append((direction, hx))
            elif fc == 0x06: settings.append((direction, hx))
            elif fc == 0x04: lasers.append((direction, hx))
            elif fc == 0x00: checks.append((direction, hx))
            elif fc == 0xD0: image_frames.append((direction, data))

    print("=== Trames par type (direction, code) ===")
    for (d, fc), c in sorted(counts.items(), key=lambda x: (-x[1])):
        print(f"  {d}  {fc:02X} {FUNC.get(fc,'?'):18} x{c}")

    def dump(name, lst, limit=8):
        print(f"\n=== {name} ({len(lst)}) ===")
        for d, hx in lst[:limit]:
            print(f"  {d}  {hx}")
        if len(lst) > limit:
            print(f"  ... (+{len(lst)-limit})")

    dump("CHECK 00", checks)
    dump("PREVIEW 02 (cadrage)", previews)
    dump("LASER 04 (cadre)", lasers)
    dump("SETTING 06 (reglages)", settings)
    dump("PRINT 01 (gravure)", prints)

    tx_img = [d for dr, d in image_frames if dr == "TX"]
    total = sum(len(d) for d in tx_img)
    print(f"\n=== FILE_DATA D0 (image) : {len(tx_img)} trames TX, {total} octets de data au total ===")
    for d in tx_img[:3]:
        print(f"  1re  {d.hex().upper()[:120]}")
    if tx_img:
        body = b"".join(tx_img)
        # repartition grossiere des octets de charge utile (apres l'entete de chaque trame)
        from collections import Counter
        cnt = Counter(body)
        top = cnt.most_common(6)
        print("  octets les plus frequents dans les data D0:", [(f'{b:02X}', n) for b, n in top])

if __name__ == "__main__":
    main()
