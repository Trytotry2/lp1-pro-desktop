"""Protocol core tests, no laser needed. Real frames captured from an LP1 Pro (firmware 200)
and from the official app are used as references.
Tests du coeur du protocole, sans laser, sur des trames reelles."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from PIL import Image
import lp1core as core

ok = True
def check(cond, msg):
    global ok
    print(("OK   " if cond else "FAIL ") + " " + msg); ok = ok and cond

# frames sent by the official app (captured)
check(core.preview_frame(75, 100).hex().upper() == "AABB110202004B006401CE01C2600402000002AB", "frame preview = app capture")
check(core.print_frames(bytes.fromhex("0009F499"), 75, 100, 100, 2, 70, 200)[0][3:-2].hex().upper()
      == "0101641E0009F49901CE01C21A0201000003", "print command = app capture")
check(core.Q_STATE.hex().upper() == "AABB080000060000000006", "status request = capture")
# replies from the laser
v = core.parse_version(core.unwrap(bytes.fromhex("AABB0A0000C801239CC6030251")))
check(v["firmware"] == 200 and v["model"] == "LP1 Pro", "version reply -> LP1 Pro, firmware 200")
s = core.parse_status(core.unwrap(bytes.fromhex("AABB0F00010130641E00000009F499160260")))
check((s["mode"], s["pct"], s["power"], s["speed"], s["temp"]) == (1, 48, 100, 30, 22), "status while engraving")
check(core.parse_settings(core.unwrap(bytes.fromhex("AABB0A00000000000100020003")))["safe"] == 1, "machine settings reply")
# rules
check([core.depth_to_speed(d, 200) for d in (70, 100, 1, 50)] == [30, 1, 100, 50], "depth -> speed rule")
check(core.model_from_firmware(120) == "LP1" and core.model_from_firmware(2010) == "LP1 Pro", "model ranges")
for _ in range(50):
    n = core.new_file_name()
    if "AABB" in n.hex().upper() or len(n) != 4:
        check(False, "file name"); break
else:
    check(True, "file names: 4 bytes, never containing AABB")
# files
img = Image.new("L", (300, 20), 255)
for x in range(10, 290):
    img.putpixel((x, 5), 0)
job = core.build_job(img, 80, 1, 0x40, 70)
frames = job["head"] + job["d0"] + job["tail"]
check(all(core.unwrap(f) is not None for f in frames), "every frame has a valid checksum")
check(core.unwrap(job["head"][1])[2:4] == core.u16(len(job["d0"])), "open-file announces the real frame count")
check(all(len(core.unwrap(f)) == 4 + core.CHUNK for f in job["d0"]), "file frames padded to 216 bytes like the app")
check(core.unwrap(job["d0"][0])[4] == 0x40 and int.from_bytes(core.unwrap(job["d0"][0])[13:17], "big") == 1,
      "mode-40 header with segment count")
g = core.build_job(Image.new("L", (20, 10), 128), 50, 1, 0x10)
check(core.unwrap(g["d0"][1])[3] == 200, "grey mode: 200 bytes of pixels in the single data frame")
print("ALL OK" if ok else "FAILURES")
sys.exit(0 if ok else 1)
