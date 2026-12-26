# LP1 Pro desktop engraver: documentation

Desktop app (Windows; Linux / macOS in principle), command-line tool and Python library to drive a
**LaserPecker LP1 / LP1 Pro** (first generation) over Bluetooth LE, without the official mobile app.

Two audiences:
- **users** who want to understand and use the tool (parts 1 to 4);
- **developers** who want to extend it or reuse what we learned about the laser (parts 5 to 10).

> **Unofficial project**, not affiliated with LaserPecker / Hingin. Use at your own risk.

Confidence level of each piece of information:
- **[verified]**: tried on a real LP1 Pro (firmware 200);
- **[app]**: read in the official app's code, consistent with our captures, not yet sent as-is to the laser;
- **[experimental]**: read in the app's code, never tried;
- **[tested without laser]**: a feature of this app checked by the automated tests (fake laser), not
  yet used in real conditions.

## Built with AI, in one evening (then a few days of real use)

To be transparent: the **first version** was made **in one evening and one night** (22–23 December
2026) by an LP1 Pro owner who could no longer use the machine, **with the help of an AI** (Claude, by
Anthropic, used as a development assistant). It was then extended **over the next three days** through
real use (a batch of engraved knife handles): every new feature (test grid, polylines, calibration,
miss correction, batches) came from a need or a defect seen on the machine.

Who did what:
- **the AI** analysed the crash, read the official app's decompiled code, decoded the Bluetooth
  captures, proposed and wrote the code and this documentation;
- **the human** led the project, provided the hardware, ran every test on the real laser, observed and
  reported the results ("the frame is traced", "it's tiny", "unreadable"), decided the features and
  ergonomics, and approved every engraving before it started.

A few hours passed between the first question ("my app crashes, what can I do?") and a working GUI.
Several mistakes were made along the way (part 9) and fixed thanks to real tests: the combination of
the AI (fast analysis and writing) and the human (tests on the machine, judging the result) worked.

What it means for you:
- the code has been **tested on a single LP1 Pro** (firmware 200), on Windows;
- it may contain bugs our tests did not reveal;
- any observation on your own machine is valuable.

## Feedback very welcome

**All criticism and improvement ideas are welcome**: bugs, failed engravings, other firmwares or
models, feature ideas, translations, documentation fixes. Please open an issue or a pull request.
A Bluetooth capture of the official app in a still-unknown mode (G-code…) would be especially useful
(method in part 8).

---

## 1. Why this app exists

- The old LaserPecker Android app (Community 4.36) **crashes** on recent phones (Android 17): a debug
  line converts an image to JSON, recurses forever and kills the app.
- The new **LaserPecker Design Space** app only accepts the LP1 Pro from **firmware 2.7.0**, and a
  machine still on 2.0.0 cannot be updated with the current apps.
- Result: a perfectly working laser that cannot be used. This app makes it usable again, from a PC.
- **Update (23 Dec 2026)**: on request, LaserPecker support provides a **4.40** build of the old app
  (same official signature). It **fixes this crash** (only simple fields are serialised, all errors
  caught) and removes a leftover debug web server. It contains **no firmware**, so it cannot bring the
  machine to 2.7.0; the Bluetooth protocol is unchanged. Support otherwise suggests buying an LP1 Plus
  laser head.

## 2. Installation

Requirements: Python 3.10+, Bluetooth Low Energy.

```text
python -m venv .venv
.venv\Scripts\python.exe -m pip install bleak pillow sv-ttk     (Windows)
.venv/bin/pip install bleak pillow sv-ttk                       (Linux / macOS)
```

`sv-ttk` (modern Windows 11-style theme) is optional: without it the GUI uses the basic Tk theme.

GUI: `lancer-le-graveur.bat` (Windows) or `lancer-le-graveur.sh` (Linux / macOS, **untested**; Linux
needs BlueZ and often the `python3-tk` package). As a package: `pip install .` provides `lp1` and
`lp1-gui`.

Settings are stored next to the app if a `config.json` is there (portable mode), otherwise in
`%APPDATA%\lp1-pro-desktop` (Windows), `~/.config/lp1-pro-desktop` (Linux) or
`~/Library/Application Support/lp1-pro-desktop` (macOS): `config.json` (last settings, laser address,
measured speeds), `mes-reglages.json` (saved setting sets), `materiaux.json` (your material changes,
start overlap included), `calibrations.json` and `corrections.json` (calibration and miss-correction
history, used for setting advice), `journal.log` (the app's log, stays on your PC). Saved batches
(`*.lp1serie`) go wherever you choose.

## 3. Using the GUI (currently in French)

![Main window, dark theme](img/ecran-sombre.png)

The GUI opens in a **dark theme**; the button at the top right switches to a **light theme** (and back)
live, and the choice is remembered. The header shows the laser state (connection, temperature). Text
stays sharp on a Windows display scaled to 125 %, 150 %…

1. **Choisir le laser…** (choose laser): Bluetooth discovery, the laser is found in 1–2 s and the last
   one is reconnected automatically. Compatibility is checked (LP1 service + protocol reply), then the
   **model and firmware** read from the machine are shown, with a warning for untested models. The
   laser accepts **only one connection**: close the official app on your phone first.
2. **Choisir une image…** and a **style**: Trait (line art), Tramé (dither, best for photos), Crayon
   (pencil / edges), Tampon (stamp: inverted and mirrored), Gris (grey, poorly readable on this laser),
   **Contour**: the laser **follows the edges** of black shapes in one continuous line (polyline mode)
   instead of scanning row by row [verified]. Threshold, brightness, contrast, invert, each with a
   reset button.
3. **Size**: width **or** height in mm, the other follows; 100 mm max per side, auto-fit beyond.
   **"Rogner les marges blanches"** (trim white margins): the size applies to the drawing itself.
4. **Laser settings**: material (official presets for your model, editable), power, depth, passes, and
   for the Contour style an optional **start overlap** (the laser often misses the first millimetres of
   a path, see 6.9). Every setting has a help bubble ("?").
5. **Continuous framing** (Cadrage): the light dot loops **without pauses** until stopped. It follows
   either the drawing's **rectangle** or its **outline** (letters, symbols: handy to position the
   workpiece). **Centring**: a **horizontal or vertical line**, drawn in blue on the preview and
   draggable with the mouse (e.g. through the middle of the letters), traced back and forth by the
   laser to centre the workpiece [tested without laser]. Rectangle and outline: [verified]. (On LP1 /
   LP1 Pro the dot intensity is not adjustable.)
6. **GRAVER** (engrave): summary, transfer bar (acknowledged frames), progress bar (percentage
   reported by the laser, elapsed and remaining time), temperature. **ARRÊT** stops at any time.
   Laser emergency stops (shock, overheating, object in the area…) are explained.
   **Pause / Reprendre**: the laser resumes with the original settings; changing power or depth
   during the pause has no effect [verified]. To go over a part again: "Regraver une zone".
7. **Saved settings** (Mes réglages enregistrés): store every setting under a name.
8. **Re-engrave an area** (Regraver une zone): drag a rectangle on the preview (or "Partie déjà
   gravée" from the progress), adjust, then "Regraver la zone": same size and position, everything
   else is blanked and ignored. Do not move the workpiece between the two engravings. [verified]
9. **Material test grid** ("Grille de test…"): a grid of squares where power varies per row and
   depth per column, with the values engraved alongside. Since the laser applies one setting per job,
   each cell is a separate engraving, in its own place. Cells can be **filled** (raster) or **outlined**
   (polylines). The labels have their own setting. Then **"Calibrer"**: for each cell, a verdict (good,
   partial, nothing, too strong) and a brush over the missed parts; the app derives the recommended
   setting (with a margin), spots **random misses** and computes the **start overlap**; it suggests a
   narrower grid if no cell succeeded. [verified]
10. **Miss correction** ("Correction des ratés", Contour style): brush the parts the laser missed; the
    light dot loops over them to check; the corrective pass engraves **only** those parts, in place,
    taking a **run-up** along the already engraved line (the missed start falls on engraved line); a
    loop that is almost fully brushed is engraved again as a whole. You then say whether it worked; the
    app keeps these sessions and derives **setting advice** for next time. [verified]
11. **Batch** ("Série d'images…"): several images engraved **in the same place** (an object held in a
    jig, one name per object), all **at the same scale**, aligned **centre, left or right** (padded with
    white, which is not engraved). The app spots the **shortest**, **longest** and **tallest** (descenders
    included) and computes the **envelope** of the whole batch: frame these on the workpiece first; if the
    envelope fits, no image can overflow. Each image is then loaded for framing and engraving and ticked
    "done" [verified]. A batch can be **saved** (`.lp1serie`) and **resumed** later where you left off
    (list, done items, settings, checks, centring line) [tested without laser].

**Safeguards**: the mouse wheel or touchpad never changes a field (it scrolls the column); in a batch,
any setting differing from the images already engraved triggers a warning before engraving; one upload
to the laser at a time; every action is written to `journal.log`.

Tip: always test on a scrap of the same material. The LP1 Pro is a low-power diode laser: wood,
leather, cardboard, paper, cork yes; bare stainless steel no.

### The features in pictures

Screenshots made with sample words and a simulated laser. The GUI is in French; labels are translated
below each picture.

#### Contour style: the laser follows the edges of the letters

![Contour style](img/contour.png)

The preview shows exactly the lines the laser will follow: around each letter, and inside the "B" and
the "o"s. Nothing is filled.

#### Centring line: align the workpiece with the middle of the letters

![Centring line](img/centrage.png)

Drag the blue line with the mouse ("trait à 6.4 mm du haut" = line 6.4 mm from the top). Here it sits in
the middle of the small letters rather than the middle of the image, which the dot and tail of the "j"
shift. "Cadrage : démarrer" (start framing) moves the light dot back and forth along this line: slide the
workpiece under it.

#### Re-engrave an area: go over one part only

![Re-engrave an area](img/zone.png)

Draw the yellow frame with the mouse. "Regraver la zone" engraves only what is inside, in the same place
as the first time. Handy when a part came out too pale.

#### Miss correction: brush what the laser missed

![Miss correction](img/correction.png)

1. Looking at the workpiece, brush the missed spots (left click, **light orange halo**); right click
   erases.
2. The app keeps the pieces of path you touched, in **bright orange**: this is what will be engraved.
3. "Aperçu" (preview) runs the light dot over them, to check on the workpiece before engraving.
4. After the pass, answer "Corrigé" (fixed), "En partie" (partly) or "Pas du tout" (not at all). The app
   suggests what to do next and, over time, a better starting setting.

#### Test grid: find the setting for a new material

![Test grid](img/grille.png)

Each row has its power (P), each column its depth (D). Engrave the grid on a scrap, click the best square:
its setting is applied or saved as a material.

#### Calibration: rate the grid, the app concludes

![Calibration](img/calibration.png)

- On the right, one verdict per square: bien (good), partiel (partial), rien (nothing), trop (too strong).
- With the brush, in orange, the parts that were not engraved. The small **green arrow** shows where the
  laser starts: here it misses the start of almost every square.
- "Analyser" (analyse) frames the recommended square in yellow, marks "**hasard**" (random) the one that
  failed for no setting-related reason, and computes the start overlap.

#### Batch: several images in the same place

![Batch](img/serie.png)

The list gives the real size of each drawing and spots the shortest, longest and tallest one (here
"Épices", because of the descending "p"). Frame these three on the workpiece, or the envelope of the whole
batch, before engraving. Images already engraved turn green.

#### Materials: the settings library

![Materials](img/materiaux.png)

The official app's values, editable and resettable, plus your own materials.

## 4. Command line and Python library

### `lp1`

```text
lp1 scan                                       nearby devices
lp1 status                                     model, firmware, state, temperature
lp1 frame logo.png --width 40 --duration 20    trace the frame for 20 s
lp1 engrave logo.png --width 40 --style line --power 80 --depth 70
lp1 engrave photo.jpg --height 50 --style dither --material Bois
lp1 engrave logo.png --width 40 --dry-run      prepare everything, send nothing
lp1 stop                                       stop framing or engraving
```

French command names also work (`recherche`, `etat`, `cadrage`, `graver`, `arret`). Options:
`--address`, `--threshold`, `--brightness`, `--contrast`, `--invert`, `--passes`, `--model`, `--yes`.

### Library

```python
import asyncio
import lp1core as core
from lp1device import LP1Device

async def main():
    lasers = []
    await LP1Device.scan_stream(lasers.append)                  # stops as soon as a laser is seen
    addr = next(d["address"] for d in lasers if d["likely"])
    dev = LP1Device(lambda kind, data: print(kind, data))     # progress, done, laser_error...
    await dev.connect(addr)                                    # checks compatibility, reads the model
    src = core.load_image("logo.png")
    w, h, _, _ = core.size_px(src, "w", 40)                    # 40 mm wide
    img = core.render(src, w, h, style="Trait", threshold=128)
    await dev.start_preview(w, h); await asyncio.sleep(10); await dev.stop_preview()
    job = core.build_job(img, power=80, passes=1, mode=0x40, depth=70)
    if await dev.engrave(job):
        await dev.wait_done()
    await dev.disconnect()

asyncio.run(main())
```

`lp1core` does no I/O: it builds and decodes frames, so it can serve as a reference for another
Bluetooth library or another language.

## 5. How the app was made

1. **Crash diagnosis** (`adb logcat`): `StackOverflowError` in Gson, from a debug message containing an image.
2. **Reading the official app's code** (jadx, apktool), for interoperability with a machine we own.
   Patching the APK was tried, but the app checks its own signature at start-up: that route was
   dropped and this protection was **not** circumvented.
3. **Writing our own client** from the protocol described in the app's code (`com.hingin.bluetooth.*`,
   `com.hingin.coredata.code.DataHandle`, `PrintParameterObject`, `DeviceVersionUtil`…).
4. **Capturing real traffic** on an older tablet where the app works (Bluetooth HCI snoop log).
5. **Cross-checking**: app code, captures and tests (round trip on a capture, and comparison with a
   literal port of the app's Java loops).
6. **Tests on the laser**, safest first: status, framing, then engraving.

No LaserPecker code is redistributed: everything was rewritten from the observed protocol.

## 6. The LP1 Bluetooth protocol

### 6.1 Transport [verified]

| Item | Value |
|---|---|
| Bluetooth name | `LaserPecker-XXXXXX` |
| Service | `00001000-0000-1000-8000-00805f9b34fb` |
| Command write | `00001001-…` (write without response) |
| Notifications | `00001002-…` |
| Others | `00001003` (unused), `0x180A` (device info), `f000ffd0` (unused) |

One connection at a time; wait **3 s** after connecting; Windows sometimes merges two replies in one
notification (split the stream into frames).

### 6.2 Frame format [verified]

```text
AA BB | LEN (1 byte) | DATA | SUM (2 bytes, big-endian)
LEN = number of DATA bytes + 2 ; SUM = 16-bit sum of the DATA bytes
```

First data byte = function code: `00` query, `01` engrave, `02` framing, `04` focus, `05` file, `06`
machine settings, `0F` factory settings, `D0` file data, `DA`/`DD` firmware update, `FF` exit / stop.

### 6.3 Queries (code 00)

Form `00 [type] [extra] 00 00 00`; the reply ends with the type.

| Type | Purpose | Reply |
|---|---|---|
| `00` (extra `06`) | **status** [verified] | `00 mode state progress power speed error ? name(4) temperature` |
| `01` | **list of stored files** [experimental] | `00 n names(4 bytes each) ? 01` |
| `02` (extra `0C`) | **machine settings** [verified; field names: app] | `00 free buzzer view vectorView safe 02` |
| `03` (extra `0B`) | **version** [verified] | `00 firmware(2) hardware(4) 03` |
| `04` | account / safety code [app] | unused |

Status [verified]: mode `06` idle, `01` engraving, `07` sleeping; progress in %; temperature in °C
(last byte). Error codes [app]: 2 emergency stop, out of bounds (redo automatic focus); 3 laser too
hot; 4 machine bumped or shaken; 5 an object entered the engraving area; 6 machine fault (app text not
found); 10 data error (re-centre the image or lower the precision). Code 1 is **ignored by the app**
(no message); seen at the end of a test grid [verified], meaning unknown: logged, no alert.

### 6.4 Model and firmware [verified for LP1 Pro, rest: app]

The firmware number also encodes the model (`DeviceVersionUtil`): 100–149 LP1, 150–199 LP1 Z,
**200–249 LP1 Pro**, 250–299 LP1 Z Pro, 300–399 LP2 (different protocol), 550–599 LP3, 650–699 LP4,
700–799 C1 / C2 (four-digit numbers such as 1000–1049 map to the same models).

### 6.5 Size and position [verified]

**1000 × 1000 grid centred on (500, 500)**, **10 points per mm**, 100 mm max.
`X = int(500 − width / 2)`, `Y = int(500 − height / 2)`. The X/Y fields of the engrave command set
the engraved size.

### 6.6 Framing

| Command | Purpose |
|---|---|
| `02 02 W(2) H(2) X(2) Y(2) 60 04 P 00 00` | rectangle [verified with P = 2]; P = dot intensity 1–10, **no effect on LP1 / LP1 Pro** [verified; the app hides this setting for these models] |
| `02 01 name(4) X(2) Y(2) 60 04 P 00 00` | "path preview" of an uploaded file (not engraved): on a **polyline file** (mode 30) the dot **follows the real shape** [verified]. The byte after Y must be **`60`** as in the app; with `00` only an image rectangle was traced |
| `02 06 …` | motorised stand accessory [app] |

One command = **one pass**, then the dot stops. End: `FF 15 …` then `FF 06 …`.

**Continuous framing** [verified]: the app uploads a **separate preview file, never engraved**, whose
path is **repeated** (a closed shape loops several times, an open line becomes a back-and-forth), then
re-sends `02 01` just before each pass ends. The preview dot moves at about **34 mm/s** whatever the
shape (measured twice). The preview file is short (about 6 s): when framing stops, the laser **finishes
the current file** and refuses a new upload meanwhile. Rectangle, outline and centring line all use
this mechanism.

### 6.7 Engraving [verified]

```text
01 01 P V name(4) X(2) Y(2) 1A passes 01 00 00 03      then
01 01 P V name(4) X(2) Y(2) 1B passes 01 00 00
```

P = power %, V = speed (6.8), `01` = laser type, `00 00` = object diameter (rotary), `03` = precision
(resolution, exact role unknown). Reply to the second command: `01 01 P V 01 00` = started; `… 00 00` = refused.

Pause and resume [app] (`printOrderHex`): `01 04 P V name X Y 1B passes 01 00 00` (pause),
`01 02 P V name X Y 1B passes 01 00 00` (resume). Resume carries P and V, but the LP1 Pro **ignores
them** and keeps the original settings [verified: depth 70 % → 14 % with no visible effect].

### 6.8 Depth and speed [verified]

`speed = 100 − depth`; 0 becomes 1; on firmware < 300, 99 becomes 100.

### 6.9 Files [verified unless noted]

```text
FF 20 …            reset
05 01 N(2) 20 00   open, N = total number of D0 frames (header included)
D0 0000 D8 …       frame 0 = header (216 bytes, zero-padded)
D0 i(2) L …        data frames: L useful bytes, zero-padded to 216
FF 19 …            end of file
01 … 1A / 01 … 1B  engrave
```

Three essential rules: announce the **real frame count**; give each file a **new name** (the laser
keeps its files; the app takes 6 digits of the millisecond clock and rejects names containing `AABB`);
send frames **one at a time**, each after the `D0 i L 00 00` acknowledgement of the previous one (the
`01`/`02` that follows is the checksum, not a status).

| Mode (first header byte) | Header | Data |
|---|---|---|
| `10` greyscale [verified] | `10 W H name` | 1 byte per point, rows top to bottom, light = 255 |
| `40` black & white [verified] | `40 W H name segmentCount(4)` | segments `X Y length` (2 bytes each), see below |
| `20` G-code [experimental] | `20 00000000 name` | G-code text; the app adapts it (scale, origin) first, not reproduced |
| `30` polylines [verified] | `30 W H name pathCount(2) X(2) Y(2)` then zeros up to 216 bytes | per path: `7FFE`, point count (2), `x y` points (2 + 2), `7FFA` |

**Mode 40 serpentine** (`DataHandle.bitmapToPath`): forward = segments left to right, X = first black
point; backward = right to left, X = last black point **+ 1**; direction only flips **after a row that
contains black** (an empty row emits nothing and keeps the direction). Our encoder matches a literal
port of the app's Java loop (`tests/test_segments_appli.py`), then confirmed by a real engraving [verified].

**Mode 30, polylines** (`DataHandle.linePathToBytes`) [verified: square, diagonal, circle, lettering]:
points are in tenths of a millimetre and **absolute** in the 1000 × 1000 grid (on LP1 / LP1 Pro the app
centres the drawing itself); `X, Y` = top-left of the points, `W, H` = their extent; the engrave command
is the same as in mode 40, with the same X, Y. Off-centre paths (cells of a grid) are accepted.
Observed on the LP1 Pro:
- the laser **misses the start of each path**, by 2 to 8 mm depending on the run, whatever the setting
  (even at an energy that cuts through paper) and whatever the starting point; exact cause (power-up
  time or distance) unknown. Workaround: extend each closed path over its start ("overlap"), as many
  loops as needed for a small path;
- near a material's marking threshold, parts are missed **at random**, sometimes almost a whole path:
  hence the test grid, the calibration and the miss correction;
- a repeated back-and-forth in place to fix a miss **burns** the material (several passes per point):
  the correction takes a run-up along the engraved line instead;
- engraving speed: about **0.15 mm/s per speed unit** (about 5 mm/s at depth 65), measured on one job,
  refined by the app afterwards.

**Reply to the file open command** [verified, meaning inferred]: `05 01 00 …` when the laser accepts,
`05 01 01 …` when it refuses (e.g. while finishing a preview).

### 6.10 Materials (power %, depth %) [app]

| Material | LP1 Pro | LP1 | LP1 Z / Z Pro (1K) |
|---|---|---|---|
| Recycled paper | 100 / 70 | 100 / 50 | 100 / 50 |
| Corrugated paper / cardboard | 100 / 70 | 100 / 70 | 100 / 50 |
| Leather | 70 / 90 | 100 / 20 | 70 / 70 |
| Bamboo | 100 / 70 | 100 / 80 | 100 / 80 |
| Wood | 100 / 80 | 100 / 70 | 100 / 80 |
| Cork | 20 / 1 | 5 / 1 | 40 / 60 |
| Plastic | 30 / 30 | 20 / 5 | 50 / 60 |
| Cloth | 100 / 70 | 100 / 70 | 90 / 70 |
| Felt | 100 / 1 | 100 / 10 | 80 / 20 |
| Opaque acrylic | 60 / 5 | 50 / 5 | 80 / 80 |
| Photosensitive stamp | 5 / 75 | 5 / 5 | 50 / 10 |
| Fruit peel | 100 / 100 | 100 / 100 | 100 / 90 |

### 6.11 Timing [verified]

Greyscale: about **122 points per second** per pass. Transfer: about 15 frames per second.
Black & white: depends on the number of black points, about **30 black points per second** (a name of
47 × 7 mm: 2 to 3 minutes on wood). Polylines: length ÷ speed (6.9). The app measures each kind of job
and refines its estimates.

## 7. Code layout

```text
lp1core.py              pure protocol: frames, queries, reply decoding, files (modes 10, 40, 30, 20),
                        image outlines, continuous preview, calibration, miss correction, batches,
                        models, materials, image, estimates; self-checks at import
lp1device.py            Bluetooth (bleak, asyncio): discovery, connect + checks, status, framing,
                        acknowledged upload (one at a time), wait for completion, stop
lp1cli.py               the "lp1" command
app.py                  Tkinter GUI (Bluetooth runs in a separate thread); grid, calibration,
                        miss correction and batch windows
tests/                  all runnable without a laser (fake laser), e.g. test_traces (mode 30 against
                        the app's logic), test_contours (exact area), test_serie, test_apercu_concurrent
tools/                  parse_btsnoop.py (frames from an HCI log), parse_d0.py (image frames),
                        essai_vectoriel.py (polyline trials from the command line)
examples/               exemple_bibliotheque.py, mire.png (test chart)
```

## 8. Extending

**New style**: `STYLES` and `render()` in `lp1core.py`; any black & white result goes through mode 40.
**New command**: build the data, `wrap()`, `LP1Device._write()`, handle the reply in `_on_notify()`.

**Decoding an unknown format** (G-code…):
1. on a phone/tablet where the official app works: developer options, "Bluetooth HCI snoop log", then
   **turn Bluetooth off and on** (on Samsung, `dumpsys bluetooth_manager` must show
   `sSnoopLogSettingAtEnable = FULL`);
2. do the operation in the app;
3. `adb bugreport capture`, extract `btsnoop_hci.log` from the zip;
4. `python tools/parse_btsnoop.py btsnoop_hci.log`;
5. confirm in the app's code and write a test **before** sending anything to the laser.

Method: always safest first (status, framing, small engraving on scrap).

## 9. Pitfalls we hit

| Symptom | Real cause |
|---|---|
| Official app crashes on Android 17 | debug message serialising an image (infinite recursion) |
| Empty Bluetooth log on Samsung | setting enabled but Bluetooth not restarted |
| Laser not found by discovery | already connected elsewhere (tablet, other program) |
| Engraving always the same small size | X/Y fields copied from another image |
| Laser engraves an old image | file name reused |
| Test grid: only the labels get engraved again, never the squares | the 6-digit name only changes every 1/10 s, so the 10 files built at once shared one name (fixed: a name already given is refused) |
| File received but no start | frames sent without waiting for acknowledgements |
| "Error 02" in acknowledgements | it was the high byte of the checksum |
| Wrong temperature shown | reading a file-name byte instead of the last byte |
| Frame traced only once | one command = one trace, it must be repeated |
| Round-trip test passed but encoder wrong | circular test (same assumption for decode and encode); only the comparison with the app's code revealed the error (serpentine rule, X + 1) |
| Window or help bubbles off-screen | Windows display scaling: reason in the screen's work area |
| Path preview = rectangle only | byte `00` instead of `60` in the `02 01` command |
| Weaker marking on one side of the area, always the same | **dirty optics** (dried marks on the window); once cleaned, engraving became even |
| Inconsistent test grid on paper | paper right at its marking threshold: any variation (flatness, optics) tips it over |
| Stopping the grid left the window stuck | a stopped laser never reports "done": stopping must end the wait |
| "Error code 1" at the end of a job | code ignored by the official app: logged, no alert |
| Correction burning the material | repeated back-and-forth in place: several passes per point |
| Dot of an "i" never engraved | path shorter than the missed start, overlap limited to one loop |
| Pass count changed without noticing | on Windows, touchpad scrolling changes the **last clicked field** |
| Framing refused three times in a row | several preview uploads at once: each reset the laser (`FF 20`) in the middle of the other |
| Batch drawings at different scales | trimming margins: descenders (p, y) change the drawing height; engrave a batch untrimmed, at one scale |

## 10. Unknowns and to-do

- **File list** (`00 01`): to be tried.
- **Pause / resume**: pause verified; changed settings on resume are ignored (LP1 Pro).
- **G-code** (mode 20): the app's adaptation must be reproduced; a capture would help.
- **Missed path start**: power-up time or distance? Starting "in place" might remove it; to try on scrap.
- **Off-centre raster image** (X, Y away from the centre): accepted for polylines, not yet tried in
  mode 40; would allow fine shifting of the drawing from the software.
- **Polyline fill** (hatching joined in a zigzag per letter): faster than mode 40? To be measured.
- "Precision" byte (`03`) and LP1 Z 1.3K / 2K resolutions.
- Writing machine settings (`06 01 …`: buzzer, safety…): format read, deliberately not exposed until tested.
- Linux and macOS: never tested; other models and firmwares: never tested.

## Safety

- Suitable laser safety glasses, ventilated room, never leave an engraving unattended.
- The old Android app writes the LaserPecker **account login and password in clear text** in the
  phone's system log: if you used it, change that password.

## History

- **22 Dec 2026**: crash diagnosis, protocol decoding, app v1 (discovery and reconnection, styles,
  looping framing, engraving with progress, editable materials, saved settings, help bubbles).
- **23 Dec 2026 (night)**: full decompilation of the app; complete decoding of status (mode, errors,
  temperature), version and model; error codes; LP1 and LP1 Z materials; framing dot intensity;
  black & white encoder fix (exact serpentine rule); last frame padded like the app; app-style file
  names; experimental shape-following framing, file list and G-code; `lp1` command; library;
  installable package; Linux / macOS launcher.
- **23 Dec 2026 (day)**: black & white encoder confirmed on the laser; pause, re-engrave an area; material
  test grid; **polyline mode** verified (square, diagonal, circle, lettering); path preview fixed (byte
  `60`) and **continuous framing**; **Contour** style; outlined grid; **calibration**; **miss
  correction**; missed path start and dirty optics found.
- **23–24 Dec 2026**: first real batch (wooden knife handles): **batch** window (same scale, alignment,
  shortest / longest / tallest, envelope), rectangle or outline framing, batch settings safeguard, mouse
  wheel disabled on fields, log file, one preview upload at a time.
- **25 Dec 2026**: **saved and resumable** batches; horizontal or vertical **centring line**, draggable
  with the mouse.
- **26 Dec 2026**: modernised GUI (Windows 11-style dark / light theme, status header, highlighted
  action buttons, sharp text on scaled displays). Later the same day: windows fitted to the screen size (on
  a scaled display some buttons were outside the window), readable lists in the dark theme, mouse wheel
  disabled on fields in secondary windows too, features in pictures.
