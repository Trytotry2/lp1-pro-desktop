"""Library example / exemple d'utilisation comme bibliotheque.
Finds the laser, frames the area for 10 s, then engraves an image 40 mm wide.
Trouve le laser, cadre 10 s, puis grave une image de 40 mm de large.
Usage : python examples/exemple_bibliotheque.py image.png
"""
import asyncio, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import lp1core as core
from lp1device import LP1Device

async def main(path):
    lasers = []
    await LP1Device.scan_stream(lasers.append)                   # stops as soon as a laser is seen
    addr = next((d["address"] for d in lasers if d["likely"]), None)
    if not addr:
        print("No LaserPecker found / aucun LaserPecker trouvé"); return
    dev = LP1Device(lambda kind, data: print(kind, data))       # progress, done, laser_error, log...
    await dev.connect(addr)                                      # checks compatibility, reads the model
    src = core.load_image(path)
    w, h, w_mm, h_mm = core.size_px(src, "w", 40)                # 40 mm wide, height follows
    img = core.render(src, w, h, style="Trait", threshold=128)
    await dev.start_preview(w, h); await asyncio.sleep(10); await dev.stop_preview()
    if input("Engrave now? / Graver maintenant ? (y/N) ").lower() in ("y", "o"):
        job = core.build_job(img, power=80, passes=1, mode=0x40, depth=70)
        if await dev.engrave(job):
            await dev.wait_done()
    await dev.disconnect()

if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
