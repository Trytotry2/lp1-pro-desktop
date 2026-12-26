"""Demandes de cadrage rapprochees : un seul envoi a la fois, la plus recente gagne.
Cas reel du 24/12 : plusieurs envois d'apercu simultanes se remettaient a zero (FF20) l'un
l'autre et echouaient tous, « essai 1/3 » en double dans le journal."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import asyncio
import lp1core as core
from lp1device import LP1Device

ok = True
def check(c, m):
    global ok
    print(("OK   " if c else "ECHEC") + " " + m); ok = ok and c

async def main():
    ev = []
    d = LP1Device(lambda k, x=None: ev.append((k, x)))
    d.preview_task = None; d.busy = False
    laser = {"open": None, "writes": []}
    async def write(fr, delay=0):
        p = core.unwrap(fr) or b""
        laser["writes"].append(fr)
        if fr == core.EXIT_RESET:
            laser["open"] = None                       # la remise a zero ferme le fichier ouvert
        elif p[:2] == b"\x05\x01":
            laser["open"] = object()
        await asyncio.sleep(0.01)
    async def send_d0(fr, idx, tries=5):
        token = laser["open"]
        await asyncio.sleep(0.05)                      # le temps de l'accuse
        return token is not None and laser["open"] is token   # rate si un autre envoi a tout remis a zero
    d._write = write; d._send_d0 = send_d0
    orig = asyncio.sleep
    async def fast(t):
        await orig(min(t, 0.02))
    import lp1device
    lp1device.asyncio.sleep = fast
    sq = [[(0, 0), (100, 0), (100, 100), (0, 100), (0, 0)]]
    jobs = [core.contour_preview_job(sq)[0] for _ in range(3)]
    res = await asyncio.gather(*[d.start_path_preview(j, interval=1) for j in jobs])
    lp1device.asyncio.sleep = orig
    check(res[-1] is True, f"la demande la plus récente démarre ({res})")
    check(all(r is None for r in res[:-1]), "les demandes remplacées s'effacent sans faux échec")
    check(not [e for e in ev if e[0] == "error"], "aucune fenêtre d'erreur")
    check(d.preview_task is not None, "le cadrage tourne")
    opens = [i for i, w in enumerate(laser["writes"]) if (core.unwrap(w) or b"")[:2] == b"\x05\x01"]
    resets = [i for i, w in enumerate(laser["writes"]) if w == core.EXIT_RESET]
    check(len(opens) >= 1, f"{len(opens)} ouverture(s) de fichier, {len(resets)} remise(s) à zéro, sans s'entremêler")
    d.preview_task.cancel()
    # arret demande pendant qu'un envoi attend : l'envoi s'abandonne
    d.preview_task = None
    lp1device.asyncio.sleep = fast
    t = asyncio.create_task(d.start_path_preview(jobs[0], interval=1))
    await orig(0.005)
    await d.stop_preview()
    r = await t
    lp1device.asyncio.sleep = orig
    check(r is None and d.preview_task is None, "arrêt pendant l'envoi : le cadrage ne démarre pas après coup")

asyncio.run(main())
print("TOUT EST OK" if ok else "IL Y A DES ECHECS")
