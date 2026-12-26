"""Pilotage asynchrone du LP1 Pro (bleak). Les evenements remontent par un callback :
on_event(type, donnees) avec type parmi :
  'log', 'connected', 'disconnected', 'status', 'preview', 'transfer', 'started',
  'progress', 'done', 'error'
"""
import asyncio, time
from bleak import BleakClient, BleakScanner
import lp1core as core

class LP1Device:
    def __init__(self, on_event):
        self.on_event = on_event
        self.client = None
        self.splitter = core.FrameSplitter()
        self.acks = {}
        self.ack_event = asyncio.Event()
        self.print_started = False
        self.working = False
        self.idle_after = 0
        self.last_pct = 0
        self.poll_task = None
        self.preview_task = None
        self.busy = False            # transfert en cours : pas de polling concurrent

    def ev(self, kind, data=None):
        try:
            self.on_event(kind, data)
        except Exception:
            pass

    # ---------- recherche ----------
    @staticmethod
    async def scan_stream(on_found, timeout=8.0, stop_on_laser=True):
        """Recherche au fil de l'eau : on_found(appareil) des qu'un appareil est capte.
        S'arrete des qu'un LaserPecker est vu (sauf stop_on_laser=False) ou au bout de timeout."""
        seen = {}
        laser_seen = asyncio.Event()
        def cb(d, adv):
            name = d.name or adv.local_name or ""
            uuids = [u.lower() for u in (adv.service_uuids or [])]
            likely = name.startswith(core.NAME_PREFIX) or core.SERVICE_UUID in uuids
            shown = name or ("LaserPecker (nom pas encore reçu)" if likely else "(sans nom)")
            item = {"name": shown, "address": d.address, "rssi": adv.rssi, "likely": likely}
            old = seen.get(d.address)
            if old is None or (name and old["name"] != name):            # nouveau, ou son nom arrive
                seen[d.address] = item
                on_found(item)
            if likely:
                laser_seen.set()
        scanner = BleakScanner(detection_callback=cb)
        t0 = time.time()
        await scanner.start()
        try:
            if stop_on_laser:
                try:
                    await asyncio.wait_for(laser_seen.wait(), timeout=timeout)
                except asyncio.TimeoutError:
                    pass
            else:
                await asyncio.sleep(timeout)
        finally:
            await scanner.stop()
        return time.time() - t0

    @staticmethod
    async def scan(timeout=8.0):
        """Liste les appareils Bluetooth LE a portee : nom, adresse, signal, indice LaserPecker."""
        found = await BleakScanner.discover(timeout=timeout, return_adv=True)
        out = []
        for addr, (d, adv) in found.items():
            name = d.name or adv.local_name or ""
            uuids = [u.lower() for u in (adv.service_uuids or [])]
            likely = name.startswith(core.NAME_PREFIX) or core.SERVICE_UUID in uuids
            out.append({"name": name or "(sans nom)", "address": addr, "rssi": adv.rssi, "likely": likely})
        out.sort(key=lambda x: (not x["likely"], -(x["rssi"] or -999)))
        return out

    # ---------- connexion + verification ----------
    async def connect(self, address):
        self.client = BleakClient(address, timeout=20.0, disconnected_callback=lambda c: self.ev("disconnected"))
        self.ev("log", f"Connexion à {address}...")
        await self.client.connect()
        # 1) le service et les deux voies du protocole LP1 doivent exister
        chars = {c.uuid.lower(): c.properties for s in self.client.services for c in s.characteristics}
        w = chars.get(core.WRITE_UUID); n = chars.get(core.NOTIFY_UUID)
        if not w or not n or "notify" not in n:
            await self.client.disconnect()
            raise RuntimeError("Cet appareil n'a pas le service Bluetooth du LaserPecker LP1 : non compatible.")
        await self.client.start_notify(core.NOTIFY_UUID, self._on_notify)
        self.ev("log", "Service LP1 présent. Attente de 3 s exigée par le laser...")
        await asyncio.sleep(3.5)
        # 2) il doit repondre a une requete de version au format du protocole
        self.version = None
        self.version_event = asyncio.Event()
        await self._write(core.Q_VERSION)
        try:
            await asyncio.wait_for(self.version_event.wait(), timeout=3.0)
        except asyncio.TimeoutError:
            await self.client.disconnect()
            raise RuntimeError("L'appareil ne répond pas au protocole LaserPecker LP1 : non compatible.")
        info = core.parse_version(bytes.fromhex(self.version)) or {}
        model = core.set_model(info.get("firmware"))
        self.ev("connected", {"address": address, "version": self.version, "firmware": info.get("firmware"),
                              "model": model, "hardware": info.get("hardware")})
        self.poll_task = asyncio.create_task(self._poll())
        return True

    async def disconnect(self):
        for t in (self.poll_task, self.preview_task):
            if t:
                t.cancel()
        self.poll_task = self.preview_task = None
        if self.client and self.client.is_connected:
            await self.client.disconnect()

    async def _write(self, fr: bytes, delay=0.0):
        await self.client.write_gatt_char(core.WRITE_UUID, fr, response=False)
        if delay:
            await asyncio.sleep(delay)

    # ---------- reception ----------
    def _on_notify(self, _c, data: bytearray):
        for fr in self.splitter.feed(bytes(data)):
            p = core.unwrap(fr)
            if not p:
                continue
            if p[0] == 0xD0:
                self.acks[(p[1] << 8) | p[2]] = True
                self.ack_event.set()
            elif p[0] == 0x01:
                if len(p) > 4 and p[4] == 0x01:
                    self.print_started = True
            elif p[0] == 0x02:
                self.ev("preview", p.hex().upper())
            elif p[0] == 0x00 and p[-1] == 0x03 and getattr(self, "version_event", None) \
                    and not self.version_event.is_set():
                self.version = p.hex().upper()     # reponse a la requete de version
                self.version_event.set()
            elif p[0] == 0x00 and p[-1] == 0x01 and len(p) != 13:
                self.ev("files", core.parse_file_list(p))          # [EXPERIMENTAL]
            elif p[0] == 0x00 and p[-1] == 0x02 and len(p) == 8:
                self.ev("settings", core.parse_settings(p))
            elif p[0] == 0x00 and (st := core.parse_status(p)) is not None:
                if st["error"] and st["error"] != getattr(self, "last_error", 0):
                    if st["error"] in core.SILENT_ERRORS:             # ignore par l'appli officielle
                        self.ev("log", f"Le laser signale le code {st['error']} (sans conséquence connue)")
                    else:
                        self.ev("laser_error", st)                    # arret d'urgence, etc.
                self.last_error = st["error"]
                if st["mode"] == 1:                                   # gravure en cours
                    self.working = True; self.idle_after = 0
                    self.last_pct = st["pct"]
                    self.ev("progress", st)
                else:
                    if self.working and st["mode"] == 6 and not getattr(self, "paused", False):
                        self.idle_after += 1
                        if self.idle_after >= 2:
                            self.working = False
                            self.done_count = getattr(self, "done_count", 0) + 1
                            self.ev("done", st)
                    self.ev("status", st)
            else:
                self.ev("log", f"RX {fr.hex().upper()}")

    async def _poll(self):
        while True:
            try:
                if not self.busy and self.client and self.client.is_connected:
                    await self._write(core.Q_STATE)
            except Exception as e:
                self.ev("log", f"polling : {e}")
            await asyncio.sleep(2.0)

    # ---------- cadrage ----------
    async def start_preview(self, w, h, power=core.PREVIEW_POWER_DEFAULT):
        await self.stop_preview()
        fr = core.preview_frame(w, h, power)
        async def loop():
            while True:
                await self._write(fr)
                await asyncio.sleep(3.0)    # le laser trace le cadre une fois par commande
        self.preview_task = asyncio.create_task(loop())
        self.ev("log", f"Cadrage en boucle {w}x{h} points, point lumineux {power}/10")

    async def start_path_preview(self, job, power=core.PREVIEW_POWER_DEFAULT, interval=3.0):
        """[EXPERIMENTAL] Cadrage au contour : envoie le fichier SANS le graver, puis demande au
        laser d'en suivre le trace (commande 02 01 + nom), renvoyee toutes les `interval` s
        (0 = une seule fois). [VERIFIE le 23/12] sur un fichier de traces : le point suit la forme."""
        await self.stop_preview()
        self._pv_gen = getattr(self, "_pv_gen", 0) + 1; gen = self._pv_gen
        stale = lambda: gen != self._pv_gen        # une demande plus recente (ou un arret) est arrivee
        up = core.build_upload_only(job)
        async with self._lock():                   # UN envoi a la fois [VERIFIE le 24/12 : des envois
            if stale():                            # simultanes se remettaient a zero l'un l'autre]
                return None
            self.ev("log", "Cadrage continu : envoi du fichier d'aperçu (jamais gravé)...")
            ok = await self._engrave(up, start=False, abort=stale)
        if stale():
            return None                            # remplacee : pas un echec
        if not ok:
            return False
        fr = core.path_preview_frame(job["name"], job["w"], job["h"], power, job.get("xy"))
        async def loop():
            while True:
                await self._write(fr)
                await asyncio.sleep(interval if interval > 0 else 3600)
        self.preview_task = asyncio.create_task(loop())
        self.ev("log", f"Cadrage au contour lancé : {fr.hex().upper()}")
        return True

    async def list_files(self):
        """[EXPERIMENTAL] Demande la liste des fichiers gardes en memoire par le laser."""
        await self._write(core.Q_FILES)

    def _lock(self):
        if getattr(self, "_op_lock", None) is None:
            self._op_lock = asyncio.Lock()
        return self._op_lock

    async def stop_preview(self):
        self._pv_gen = getattr(self, "_pv_gen", 0) + 1     # annule un apercu encore en cours d'envoi
        if self.preview_task:
            self.preview_task.cancel()
            self.preview_task = None
            await self._write(core.EXIT_STOP, 0.3)
            await self._write(core.EXIT_PREVIEW, 0.3)
            self.ev("log", "Cadrage arrêté")

    # ---------- gravure ----------
    async def engrave(self, job, start=True):
        """Envoie le fichier puis les commandes de fin (job['tail']). start=False : ne pas attendre
        de confirmation de demarrage (envoi seul, pour le cadrage au contour). Un envoi a la fois."""
        if start:
            await self.stop_preview()
        async with self._lock():
            return await self._engrave(job, start)

    async def _engrave(self, job, start=True, abort=None):
        """Corps de l'envoi (verrou deja pris). abort() vrai = abandon silencieux (apercu remplace)."""
        say_err = (lambda m: self.ev("error", m)) if start else (lambda m: self.ev("log", "Aperçu : " + m))
        self.busy = True
        self.print_started = False; self.working = False; self.idle_after = 0; self.paused = False
        self.done_at_start = getattr(self, "done_count", 0)
        self.stop_requested = False
        try:
            # Ouverture du fichier + en-tete (trame 0). Si le laser n'accuse pas l'en-tete (pas
            # encore pret, juste apres une autre gravure par exemple), on referme le fichier,
            # on attend et on recommence, 3 essais en tout.
            for attempt in range(3):
                if abort and abort():
                    return False
                for fr in job["head"]:
                    await self._write(fr, 0.4)
                if await self._send_d0(job["d0"][0], 0):
                    break
                self.ev("log", f"En-tête non accusé (essai {attempt + 1}/3), nouvel essai dans 3 s")
                await self._write(core.EXIT_FILE, 0.2); await self._write(core.EXIT_RESET, 0.2)
                await asyncio.sleep(3.0)
            else:
                say_err("Le laser n'accuse pas la trame 0 (en-tête du fichier), même après "
                        "3 essais : envoi annulé. Le laser est-il au repos ?")
                return False
            total = len(job["d0"]); t0 = time.time()
            for i, fr in enumerate(job["d0"]):
                if self.stop_requested or (abort and abort()):   # ARRET, ou apercu remplace
                    return False
                if i == 0:
                    self.ev("transfer", {"done": 1, "total": total, "remaining": 0}); continue
                if not await self._send_d0(fr, i):
                    say_err(f"Le laser n'accuse pas la trame {i} : envoi annulé.")
                    await self._write(core.EXIT_FILE, 0.2); await self._write(core.EXIT_RESET, 0.2)
                    return False
                done = i + 1
                el = time.time() - t0
                self.ev("transfer", {"done": done, "total": total,
                                     "remaining": el / done * (total - done)})
            for fr in job["tail"]:
                await self._write(fr, 0.4)
            await asyncio.sleep(0.5)
            if not start:
                return True
            if self.print_started:
                self.ev("started", None)
            else:
                self.ev("error", "Fichier envoyé mais le laser n'a pas confirmé le démarrage.")
            return self.print_started
        finally:
            self.busy = False

    async def _send_d0(self, fr, idx, tries=5):
        for _ in range(tries):
            self.acks.pop(idx, None)
            self.ack_event.clear()
            await self._write(fr)
            end = time.time() + 2.0
            while time.time() < end:
                try:
                    await asyncio.wait_for(self.ack_event.wait(), timeout=max(0.05, end - time.time()))
                except asyncio.TimeoutError:
                    break
                self.ack_event.clear()
                if idx in self.acks:
                    return True
        return False

    async def pause(self, job):
        """Met la gravure en pause (commande de l'appli : etat 04)."""
        self.paused = True
        await self._write(core.pause_frame(job, job["power"], job["depth"]), 0.3)
        self.ev("log", f"Pause demandée (fichier {job['name'].hex().upper()})")

    async def resume(self, job, power=None, depth=None):
        """Reprend la gravure (etat 02). La commande porte puissance et profondeur, mais le LP1 Pro
        les ignore et garde les reglages du depart [VERIFIE le 23/12 : 70 % -> 14 % sans effet]."""
        p = job["power"] if power is None else power
        d = job["depth"] if depth is None else depth
        await self._write(core.resume_frame(job, p, d), 0.3)
        self.paused = False; self.idle_after = 0
        self.ev("log", f"Reprise demandée : puissance {p} %, profondeur {d} %")

    async def wait_done(self, timeout=3600.0):
        """Attend que le laser revienne au repos apres une gravure lancee par engrave().
        Compteur arme au lancement (engrave) : meme une gravure tres courte, finie avant l'appel,
        est comptee. Renvoie True si terminee, False si le delai est depasse ou si ARRET a ete
        demande (le laser arrete ne signale jamais la fin : sans ce test, on attendait 30 min)."""
        start = getattr(self, "done_at_start", getattr(self, "done_count", 0))
        end = time.time() + timeout
        while time.time() < end:
            if getattr(self, "done_count", 0) > start:
                return True
            if getattr(self, "stop_requested", False):
                return False
            await asyncio.sleep(0.5)
        return False

    async def stop_all(self):
        self.stop_requested = True
        if self.preview_task:
            self.preview_task.cancel(); self.preview_task = None
        for fr in (core.EXIT_STOP, core.EXIT_FILE, core.EXIT_RESET):
            await self._write(fr, 0.2)
        self.working = False; self.paused = False
        self.ev("log", "ARRÊT envoyé")
