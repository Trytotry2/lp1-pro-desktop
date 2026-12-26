"""Graveur LaserPecker LP1 Pro : interface Windows (Tkinter).
Lancement : .venv\\Scripts\\pythonw.exe app.py   (ou python.exe pour voir les erreurs)
"""
import asyncio, json, os, queue, sys, threading, time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import ImageTk
import lp1core as core
from lp1device import LP1Device
try:
    import sv_ttk                      # theme moderne facon Windows 11 (facultatif)
except ImportError:
    sv_ttk = None

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- theme
# Couleurs de l'interface selon le theme. C est rempli au chargement puis mis a jour en place :
# les widgets lisent C["..."] a leur creation ; un changement de theme les recolore (App._retheme).
THEMES = {
    "dark": {"bg": "#1c1c1c", "card": "#2b2b2b", "fg": "#f2f2f2", "muted": "#a6a6a6", "ok": "#6ccb5f",
             "err": "#ff99a4", "warn": "#fce100", "link": "#60cdff", "canvas": "#141414",
             "danger": "#c42b1c", "danger_hover": "#a32317", "tip_bg": "#2f2f2f", "tip_fg": "#f2f2f2",
             "log_bg": "#232323", "log_fg": "#d6d6d6", "row_a": "#1d3b4f", "row_b": "#4a391b"},
    "light": {"bg": "#fafafa", "card": "#ffffff", "fg": "#1a1a1a", "muted": "#5f5f5f", "ok": "#0f7b0f",
              "err": "#b42318", "warn": "#9d5d00", "link": "#005fb8", "canvas": "#d9d9d9",
              # "err" distinct de "danger" : sinon la recoloration clair <-> sombre les confond
              "danger": "#c42b1c", "danger_hover": "#a32317", "tip_bg": "#ffffff", "tip_fg": "#1a1a1a",
              "log_bg": "#f3f3f3", "log_fg": "#1a1a1a", "row_a": "#e3f2fd", "row_b": "#fff3e0"},
}
C = dict(THEMES["dark"])
C["name"] = "dark"

def apply_theme(root, name):
    """Applique le theme (sv-ttk si installe) et les styles de l'application."""
    name = name if name in THEMES else "dark"
    C.update(THEMES[name]); C["name"] = name
    if sv_ttk is not None:
        sv_ttk.set_theme(name, root)
        # le theme fixe ses polices en PIXELS : trop petites sur un ecran agrandi ; on les passe en
        # points (Tk les adapte a l'ecran), comme le reste de l'interface
        from tkinter import font as tkfont
        for fname, size, weight in (("SunValleyCaptionFont", 9, "normal"), ("SunValleyBodyFont", 10, "normal"),
                                    ("SunValleyBodyStrongFont", 10, "bold"), ("SunValleyBodyLargeFont", 12, "normal"),
                                    ("SunValleySubtitleFont", 13, "bold"), ("SunValleyTitleFont", 18, "bold"),
                                    ("SunValleyTitleLargeFont", 24, "bold"), ("SunValleyDisplayFont", 30, "bold")):
            try:
                tkfont.nametofont(fname, root).configure(family="Segoe UI", size=size, weight=weight)
            except tk.TclError:
                pass
    st = ttk.Style(root)
    base = ("Segoe UI", 10)
    st.configure(".", font=base)
    st.configure("Title.TLabel", font=("Segoe UI Semibold", 17))
    st.configure("Sub.TLabel", font=("Segoe UI", 9), foreground=C["muted"])
    st.configure("Big.TLabel", font=("Segoe UI Semibold", 12))
    st.configure("TLabelframe.Label", font=("Segoe UI Semibold", 11))
    st.configure("Go.Accent.TButton", font=("Segoe UI Semibold", 12), padding=(12, 9))
    st.configure("Accent.TButton", font=("Segoe UI Semibold", 10))
    st.configure("Treeview", rowheight=int(26 * ui_scale(root)))      # en pixels : sinon texte coupe
    root.configure(background=C["bg"])
    return name

def danger_button(parent, text, command, big=False):
    """Bouton d'arret : rouge plat, bien visible (les boutons ttk du theme ne prennent pas de couleur)."""
    return tk.Button(parent, text=text, command=command, bg=C["danger"], fg="white",
                     activebackground=C["danger_hover"], activeforeground="white", relief="flat", bd=0,
                     highlightthickness=0, cursor="hand2", pady=8 if big else 5,
                     font=("Segoe UI Semibold", 12 if big else 10), disabledforeground="#e8b4ae")

def ui_scale(w):
    """Agrandissement de l'ecran (1.0 = 100 %, 1.75 = 175 %)."""
    return max(1.0, w.winfo_fpixels("1i") / 96.0)

def scale_widgets(w, k):
    """Adapte a l'ecran ce que Tk compte en PIXELS : largeur des textes et colonnes des listes (les
    polices, en points, grandissent toutes seules)."""
    if k > 1.0:
        try:
            wl = int(float(str(w.cget("wraplength")) or 0))
            if wl > 0:
                w.configure(wraplength=int(wl * k))
        except (tk.TclError, ValueError):
            pass
        if isinstance(w, ttk.Treeview):
            for c in w["columns"]:
                w.column(c, width=int(w.column(c, "width") * k))
    for ch in w.winfo_children():
        if not isinstance(ch, tk.Toplevel):
            scale_widgets(ch, k)

def scroll_panel(top):
    """Colonne de reglages d'une fenetre, a droite de l'apercu : defile si l'ecran est trop petit
    (sinon les boutons du bas sont inaccessibles). La barre n'apparait que si elle sert."""
    holder = ttk.Frame(top, padding=(10, 0, 0, 0)); holder.grid(row=0, column=1, sticky="ns")
    holder.rowconfigure(0, weight=1)
    cv = tk.Canvas(holder, highlightthickness=0, bd=0, bg=C["bg"])
    cv.grid(row=0, column=0, sticky="ns")
    sb = ttk.Scrollbar(holder, orient="vertical", command=cv.yview)
    cv.configure(yscrollcommand=sb.set)
    inner = ttk.Frame(cv, padding=(0, 0, 6, 0)); cv.create_window((0, 0), window=inner, anchor="nw")
    def fit(_e=None):
        w, h = inner.winfo_reqwidth(), inner.winfo_reqheight()
        cv.configure(scrollregion=(0, 0, w, h), width=w, height=h)
        if h > cv.winfo_height() + 1:
            sb.grid(row=0, column=1, sticky="ns")
        else:
            sb.grid_remove(); cv.yview_moveto(0)
    inner.bind("<Configure>", fit); cv.bind("<Configure>", fit)
    def wheel(e):
        if inner.winfo_reqheight() > cv.winfo_height():
            cv.yview_scroll(int(-e.delta / 120), "units")
        return "break"
    inner.scroll_wheel = wheel; inner.scroll_canvas = cv
    return inner

def finish_dialog(dlg, want_w, want_h, side=None):
    """A appeler a la fin de la construction d'une fenetre : tailles adaptees a l'ecran agrandi,
    fenetre assez grande pour son contenu sans depasser l'ecran, molette sans effet sur les champs."""
    k = ui_scale(dlg)
    scale_widgets(dlg, k)
    def guard(w, wheel):
        for ch in w.winfo_children():
            if ch is side:
                guard(ch, side.scroll_wheel)
                continue
            if wheel is not None:
                ch.bind("<MouseWheel>", wheel)
            elif isinstance(ch, (ttk.Spinbox, ttk.Combobox)):
                ch.bind("<MouseWheel>", lambda e: "break")
            guard(ch, wheel)
    guard(dlg, None)
    dlg.update_idletasks()
    l, t, r, b = monitor_workarea(dlg.master.winfo_rootx() + 50, dlg.master.winfo_rooty() + 50, dlg)
    room_w, room_h = r - l - 40, b - t - int(60 * k)          # bordures et barre de titre
    w = min(max(dlg.winfo_reqwidth(), int(want_w * k)), room_w)
    h = min(max(dlg.winfo_reqheight(), int(want_h * k)), room_h)
    dlg.geometry(f"{w}x{h}+{l + (r - l - w) // 2}+{t + max(8, (room_h - h) // 2)}")
    dlg.minsize(min(w, int(want_w * k * 0.7)), min(h, int(want_h * k * 0.6)))

def data_dir():
    """Ou ranger les reglages. Mode « portable » : si config.json existe a cote de l'application
    (installation par copie du dossier), on reste la. Sinon : dossier utilisateur du systeme."""
    if os.path.exists(os.path.join(HERE, "config.json")):
        return HERE
    if os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    d = os.path.join(base, "lp1-pro-desktop")
    os.makedirs(d, exist_ok=True)
    return d

DATA = data_dir()
CONFIG = os.path.join(DATA, "config.json")
PRESETS = os.path.join(DATA, "mes-reglages.json")
CUSTOM = "Personnalisé"
DEFAULTS = {"threshold": 128, "brightness": 1.0, "contrast": 1.0, "invert": False}

MATERIALS_FILE = os.path.join(DATA, "materiaux.json")
CALIB_FILE = os.path.join(DATA, "calibrations.json")    # historique des calibrations (grilles notees)
CORR_FILE = os.path.join(DATA, "corrections.json")      # historique des corrections des rates

def load_materials_user():
    """{'overrides': {nom: {...}}, 'custom': {nom: {...}}} ; valeurs = power, depth, passes."""
    try:
        with open(MATERIALS_FILE, encoding="utf-8") as f:
            d = json.load(f)
        return {"overrides": d.get("overrides", {}), "custom": d.get("custom", {})}
    except Exception:
        return {"overrides": {}, "custom": {}}

def save_materials_user(d):
    with open(MATERIALS_FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)

def materials_effective():
    """Liste ordonnee : nom -> {'power', 'depth', 'passes', 'origin'}.
    origin = 'LaserPecker' (valeur d'origine), 'modifié' (surcharge) ou 'perso' (ajout)."""
    user = load_materials_user()
    out = {}
    for name, (p, d) in core.MATERIALS.items():
        if name in user["overrides"]:
            o = user["overrides"][name]
            out[name] = {"power": o["power"], "depth": o["depth"], "passes": o.get("passes", 1), "origin": "modifié"}
        else:
            out[name] = {"power": p, "depth": d, "passes": 1, "origin": "LaserPecker"}
    for name, o in user["custom"].items():
        out[name] = {"power": o["power"], "depth": o["depth"], "passes": o.get("passes", 1), "origin": "perso",
                     "overlap": o.get("overlap")}             # repasse du debut (calibration), facultative
    return out

def load_presets():
    try:
        with open(PRESETS, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_presets(p):
    with open(PRESETS, "w", encoding="utf-8") as f:
        json.dump(p, f, indent=2, ensure_ascii=False)

def load_cfg():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_cfg(cfg):
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

HINTS = {
    "style": "Façon de transformer l'image avant gravure.\n"
             "Trait : noir ou blanc, idéal pour texte, logos, dessins.\n"
             "Tramé : photo en points plus ou moins serrés, le meilleur choix pour une photo.\n"
             "Crayon : seulement les contours.\n"
             "Tampon : trait inversé et en miroir, pour fabriquer un tampon encreur.\n"
             "Gris : nuances de gris, peu lisible sur ce laser.\n"
             "Contour : le laser suit le BORD des formes noires d'un trait continu, au lieu de\n"
             "balayer l'image ligne par ligne (texte, logos). Le cadrage suit alors la forme.",
    "series": "Plusieurs images à graver au MÊME endroit (ex. un prénom par couteau, posé dans un gabarit) :\n"
              "toutes à la même échelle, alignées au centre, à gauche ou à droite. L'appli repère la plus\n"
              "petite et la plus grande : tu cadres les deux sur la pièce, et si elles tombent bien,\n"
              "toutes les autres aussi. Chaque image se charge ensuite ici pour le cadrage et la gravure.",
    "guide": "Pour centrer la pièce : le laser trace en aller-retour un simple TRAIT, horizontal ou vertical.\n"
             "Le trait (bleu) est au milieu de l'image ; fais-le glisser à la souris sur l'aperçu, par exemple au\n"
             "milieu des lettres sans tenir compte des pictos. Cale la pièce sur ce trait, puis repasse en\n"
             "cadrage rectangle ou contour pour vérifier l'ensemble avant de graver.",
    "frame_mode": "Pendant le cadrage, le point lumineux tourne en continu :\n"
                  "rectangle : le cadre qui entoure le dessin ;\n"
                  "contour : la forme même du dessin (lettres, symboles), pratique pour caler la pièce.\n"
                  "Pour une photo (Tramé, Gris) ou un dessin très détaillé, le contour devient le rectangle.",
    "correction": "Après une gravure en style Contour : peins au pinceau les morceaux que le laser a ratés,\n"
                  "regarde le point lumineux repasser dessus, puis grave seulement ces morceaux, à la même\n"
                  "place (NE DÉPLACE PAS la pièce). Tu dis ensuite si c'est corrigé ; l'appli garde ces\n"
                  "infos et te conseille un réglage pour les prochaines gravures.",
    "overlap": "Style Contour uniquement, facultatif (0 par défaut). Le laser rate parfois les premiers\n"
               "millimètres d'un tracé : avec une valeur, chaque contour fermé repasse sur son début\n"
               "sur cette longueur. Le début repassé ressort alors un peu plus foncé.",
    "threshold": "Pour les styles noir et blanc (Trait, Crayon, Tampon).\n"
                 "Niveau de gris à partir duquel un point est gravé.\n"
                 "Plus haut : davantage de zones gravées, image plus noire et plus épaisse.\n"
                 "Plus bas : seules les parties les plus sombres sont gravées, traits plus fins.",
    "brightness": "Éclaircit ou assombrit l'image AVANT sa conversion.\n"
                  "Plus haut : image plus claire, donc moins de zones gravées.\n"
                  "Plus bas : image plus sombre, donc davantage de zones gravées.",
    "contrast": "Accentue ou adoucit l'écart entre zones claires et sombres.\n"
                "Plus haut : détails plus tranchés, utile pour une photo terne.\n"
                "Plus bas : rendu plus doux et uniforme.",
    "invert": "Négatif : ce qui était blanc est gravé, ce qui était noir est laissé intact.\n"
              "Utile quand le support est plus foncé que la gravure, ou pour un effet en réserve.",
    "size": "Taille réelle gravée sur la pièce. Tu saisis la largeur OU la hauteur, l'autre côté suit\n"
            "pour garder les proportions. 100 mm maximum par côté ; au-delà, l'appli réduit d'elle-même.\n"
            "Plus grand = plus de détails lisibles, mais gravure plus longue.",
    "material": "Préréglages de puissance et de profondeur de l'appli officielle LaserPecker\n"
                "pour ton LP1 Pro. Point de départ conseillé ; fais un petit essai sur une chute.\n"
                "Si tu modifies ensuite la puissance ou la profondeur, le choix passe en « Personnalisé ».",
    "power": "Intensité du faisceau laser.\n"
             "Plus haut : marque plus foncée et plus profonde, mais risque de roussir autour,\n"
             "de brûler ou de percer un support fin (papier).\n"
             "Plus bas : marque plus claire et plus nette, pour les supports fragiles.",
    "depth": "Temps passé sur chaque point (le laser avance plus ou moins lentement).\n"
             "Plus haut : le laser va plus lentement, la marque est plus profonde et plus foncée,\n"
             "mais la gravure est plus longue et chauffe davantage la matière.\n"
             "Plus bas : passage rapide, marque légère. Combinée à la puissance, elle règle l'intensité.",
    "passes": "Nombre de fois que le laser regrave la même image.\n"
              "Plus de passes : marque plus profonde et plus foncée ; la durée est multipliée d'autant.\n"
              "Astuce : plusieurs passes à puissance modérée brûlent moins les bords qu'une seule passe à fond.",
    "preview": "Le laser dessine le contour de la zone à graver avec un point lumineux faible, sans graver.\n"
               "Sert à positionner la pièce. Le tracé se répète jusqu'à « Cadrage : arrêter ».",
    "preview_power": "Intensité du point lumineux pendant le cadrage (1 à 10, comme dans l'appli officielle).\n"
                     "Plus haut : point plus visible, utile en pleine lumière.\n"
                     "Garde une valeur basse : au-delà, le point peut commencer à marquer certaines matières.",
    "grid": "Grave une grille de petits carrés : la puissance varie d'une ligne à l'autre, la profondeur\n"
            "d'une colonne à l'autre, avec les valeurs écrites à côté. Tu regardes la case la plus\n"
            "réussie, tu cliques dessus, et son réglage est appliqué ou enregistré comme matériau.\n"
            "Une chute suffit pour trouver le bon réglage d'un nouveau support.",
    "trim": "Enlève le blanc autour du dessin avant de le dimensionner et de le graver.\n"
            "Le cadrage colle alors au dessin, et la taille saisie s'applique au dessin lui-même,\n"
            "pas à l'image avec ses marges. Sans effet si le dessin touche déjà les bords.",
    "pause": "Met la gravure en pause, puis la reprend (commande de l'appli officielle).\n"
             "Le laser reprend avec les réglages du départ : changer la puissance ou la profondeur\n"
             "pendant la pause n'a pas d'effet (vérifié sur LP1 Pro). Pour repasser plus fort sur une\n"
             "partie, utilise « Regraver une zone » après la gravure.",
    "zone": "Regrave seulement une partie de l'image, à la même taille et à la même position sur la\n"
            "pièce : tout le reste est blanchi, donc ignoré par le laser. Trace un rectangle sur\n"
            "l'aperçu, règle la puissance et la profondeur, puis « Regraver la zone ».\n"
            "Ne déplace surtout pas la pièce entre les deux gravures.",
    "zone_done": "Sélectionne le haut de l'image jusqu'à l'avancement atteint par la dernière gravure\n"
                 "(le laser grave de haut en bas). Pratique après un arrêt ou une pause : tu repasses\n"
                 "plus fort sur la partie déjà gravée. Ajuste ensuite le rectangle si besoin.",
    "engrave": "Envoie l'image au laser puis lance la gravure. Un récapitulatif est demandé avant.",
    "stop": "Arrête immédiatement le cadrage ou la gravure en cours.",
    "presets": "Enregistre l'ensemble des réglages (style, seuil, luminosité, contraste, taille, matériau,\n"
               "puissance, profondeur, passes) sous un nom, pour les retrouver à l'identique.\n"
               "L'image n'est pas enregistrée : tu peux appliquer les mêmes réglages à plusieurs images.",
}

def monitor_workarea(x, y, widget):
    """Zone utile (gauche, haut, droite, bas) de l'ecran qui contient le point (x, y),
    barre des taches exclue. Windows : API MonitorFromPoint ; sinon, ecran principal de Tk."""
    try:
        import ctypes
        from ctypes import wintypes
        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
        user32 = ctypes.windll.user32
        user32.MonitorFromPoint.restype = wintypes.HMONITOR
        user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        hmon = user32.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2)   # 2 = ecran le plus proche
        mi = MONITORINFO(); mi.cbSize = ctypes.sizeof(MONITORINFO)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            r = mi.rcWork
            return r.left, r.top, r.right, r.bottom
    except Exception:
        pass
    return 0, 0, widget.winfo_screenwidth(), widget.winfo_screenheight() - 40

class Tooltip:
    """Bulle d'aide qui s'affiche au survol d'un element."""
    def __init__(self, widget, text):
        self.widget, self.text, self.tip, self.job = widget, text, None, None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _e=None):
        self._hide()
        self.job = self.widget.after(400, self._show)

    def _show(self):
        self.tip = tk.Toplevel(self.widget); self.tip.wm_overrideredirect(True)
        self.tip.withdraw()                                   # on mesure avant d'afficher
        tk.Label(self.tip, text=self.text, justify="left", background=C["tip_bg"], foreground=C["tip_fg"],
                 relief="solid", borderwidth=1, font=("Segoe UI", 9), padx=10, pady=8, wraplength=380).pack()
        self.tip.update_idletasks()
        tw, th = self.tip.winfo_reqwidth(), self.tip.winfo_reqheight()
        wx, wy = self.widget.winfo_rootx(), self.widget.winfo_rooty()
        left, top, right, bottom = monitor_workarea(wx, wy, self.widget)   # ecran ou se trouve le reglage
        x = wx + 16
        y = wy + self.widget.winfo_height() + 4
        if x + tw > right - 8:                                # depasse a droite : on decale a gauche
            x = right - tw - 8
        if y + th > bottom - 8:                               # depasse en bas : on l'affiche au-dessus
            y = wy - th - 4
        x = max(left + 8, x); y = max(top + 8, y)
        self.tip.wm_geometry(f"+{x}+{y}")
        self.tip.deiconify(); self.tip.lift()

    def _hide(self, _e=None):
        if self.job:
            self.widget.after_cancel(self.job); self.job = None
        if self.tip:
            self.tip.destroy(); self.tip = None

def hint_mark(parent, key):
    """Petit « ? » cliquable qui porte la bulle d'aide."""
    lbl = ttk.Label(parent, text=" ? ", foreground=C["link"], cursor="question_arrow",
                    font=("Segoe UI", 9, "bold"))
    Tooltip(lbl, HINTS[key])
    return lbl

class AsyncRunner:
    """Boucle asyncio dans un fil a part ; l'interface y soumet des taches."""
    def __init__(self):
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()

    def submit(self, coro):
        return asyncio.run_coroutine_threadsafe(coro, self.loop)

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("LaserPecker LP1 Pro : graveur")
        l, t, r, b = monitor_workarea(10, 10, self)
        self.geometry(f"{min(1220, r - l - 20)}x{min(960, b - t - 40)}+{l + 5}+{t + 5}")
        self.minsize(900, 560)
        try:
            self.state("zoomed")            # agrandie a la taille de l'ecran (Windows, macOS)
        except tk.TclError:
            try:
                self.attributes("-zoomed", True)   # Linux (X11)
            except tk.TclError:
                pass
        self.cfg = load_cfg()
        self.theme = apply_theme(self, self.cfg.get("theme", "dark"))
        self.events = queue.Queue()
        self.runner = AsyncRunner()
        self.dev = None
        self.runner.submit(self._make_device()).result()
        self.connected = False
        self.src = None            # image source (niveaux de gris, pleine resolution)
        self.paths = None          # style Contour : traces extraits de l'image rendue
        self.rendered = None       # image a graver (1 px = 1 point)
        self.previewing = False
        self.engraving = False
        self.paused = False
        self.zone = None
        self.last_pct = 0
        self.grid_running = False
        self.grid_dlg = None
        self.t_engrave = None
        self.job = None
        self._render_after = None
        self._build()
        scale_widgets(self, ui_scale(self))
        self._guard_wheel(self._col_right)
        self._refresh()
        self.after(100, self._pump)

    # ---------------- theme clair / sombre ----------------
    def _theme_label(self):
        self.btn_theme.config(text="Thème clair" if C["name"] == "dark" else "Thème sombre")

    def _toggle_theme(self):
        old = dict(C)
        self.theme = apply_theme(self, "light" if C["name"] == "dark" else "dark")
        self.cfg["theme"] = self.theme; save_cfg(self.cfg)
        self._theme_label()
        for w in [self] + [t for t in self.winfo_children() if isinstance(t, tk.Toplevel)]:
            self._retheme(w, old)
            if hasattr(w, "color_tags"):
                w.color_tags()                 # lignes colorees des listes
        self._draw()

    def _retheme(self, w, old):
        """Recolore les elements qui portent une couleur de l'ancienne palette (textes, fonds, journal)."""
        swap = {}
        for k in ("muted", "ok", "err", "warn", "link", "canvas", "bg", "danger", "danger_hover", "log_bg", "log_fg"):
            swap[str(old[k]).lower()] = C[k]
        for opt in ("foreground", "background", "bg", "fg", "activebackground", "insertbackground"):
            try:
                v = str(w.cget(opt)).lower()
            except (tk.TclError, AttributeError):
                continue
            if v in swap:
                try:
                    w.configure(**{opt: swap[v]})
                except tk.TclError:
                    pass
        for child in w.winfo_children():
            self._retheme(child, old)

    def _guard_wheel(self, parent):
        """La molette ne doit JAMAIS changer une valeur (cases a fleches, listes) : en faisant defiler
        la colonne, le pointeur qui passait sur « Passes » l'a mis a 3 sans qu'on le voie [VERIFIE le
        23/12, serie de couteaux]. Au-dessus de ces cases, la molette fait defiler la colonne."""
        for w in parent.winfo_children():
            if isinstance(w, (ttk.Spinbox, ttk.Combobox, tk.Spinbox)):
                w.bind("<MouseWheel>", lambda e: (self._col_wheel(e), "break")[1])
            self._guard_wheel(w)

    async def _make_device(self):
        self.dev = LP1Device(lambda k, d: self.events.put((k, d)))

    # ---------------- interface ----------------
    def _build(self):
        # bandeau : titre, etat du laser, theme
        head = ttk.Frame(self, padding=(16, 12, 16, 6)); head.pack(fill="x")
        titles = ttk.Frame(head); titles.pack(side="left")
        ttk.Label(titles, text="Graveur LP1 Pro", style="Title.TLabel").pack(anchor="w")
        ttk.Label(titles, text="LaserPecker LP1 / LP1 Pro  ·  application non officielle",
                  style="Sub.TLabel", foreground=C["muted"]).pack(anchor="w")
        self.btn_theme = ttk.Button(head, text="", width=14, command=self._toggle_theme)
        self.btn_theme.pack(side="right", padx=(12, 0))
        self._theme_label()
        self.lbl_state = ttk.Label(head, text="Non connecté", foreground=C["err"],
                                   font=("Segoe UI Semibold", 11), justify="right")
        self.lbl_state.pack(side="right")
        ttk.Separator(self).pack(fill="x", padx=16)
        root = ttk.Frame(self, padding=(16, 10, 16, 14)); root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=1); root.rowconfigure(0, weight=1)

        left = ttk.Frame(root); left.grid(row=0, column=0, sticky="nsew")
        left.rowconfigure(0, weight=1); left.columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(left, bg=C["canvas"], highlightthickness=0, cursor="crosshair")
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.canvas.bind("<Configure>", lambda e: self._draw())       # redessine a chaque changement de taille
        self.canvas.bind("<ButtonPress-1>", self._zone_press)
        self.canvas.bind("<B1-Motion>", self._zone_drag)
        self.canvas.bind("<ButtonRelease-1>", self._zone_release)
        self.lbl_dims = ttk.Label(left, text="Aucune image", style="Big.TLabel")
        self.lbl_dims.grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.lbl_info = ttk.Label(left, text="", foreground=C["muted"])
        self.lbl_info.grid(row=2, column=0, sticky="w")

        # colonne des reglages : defilante, pour rester accessible sur un petit ecran
        holder = ttk.Frame(root); holder.grid(row=0, column=1, rowspan=2, sticky="ns", padx=(16, 0))
        holder.rowconfigure(0, weight=1)
        cv = tk.Canvas(holder, highlightthickness=0, width=400, bg=C["bg"])
        self._col_canvas = cv
        sb = ttk.Scrollbar(holder, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        cv.grid(row=0, column=0, sticky="ns"); sb.grid(row=0, column=1, sticky="ns")
        right = ttk.Frame(cv, padding=(0, 0, 8, 0))
        win_id = cv.create_window((0, 0), window=right, anchor="nw")
        def _fit(_e=None):
            cv.configure(scrollregion=cv.bbox("all"))
            cv.configure(width=right.winfo_reqwidth())
            cv.itemconfigure(win_id, width=right.winfo_reqwidth())
        right.bind("<Configure>", _fit)
        def _wheel(e):
            if cv.bbox("all") and cv.bbox("all")[3] > cv.winfo_height():
                cv.yview_scroll(int(-e.delta / 120), "units")
        holder.bind("<Enter>", lambda e: self.bind_all("<MouseWheel>", _wheel))
        holder.bind("<Leave>", lambda e: self.unbind_all("<MouseWheel>"))
        self._col_wheel = _wheel; self._col_right = right

        # Connexion
        f = ttk.LabelFrame(right, text="Laser", padding=10); f.pack(fill="x")
        row = ttk.Frame(f); row.pack(fill="x")
        self.btn_connect = ttk.Button(row, text="Choisir le laser...", command=self.on_connect,
                                      style="Accent.TButton")
        self.btn_connect.pack(side="left", fill="x", expand=True)
        self.btn_disconnect = ttk.Button(row, text="Se déconnecter", command=self.on_disconnect)
        self.btn_disconnect.pack(side="left", padx=(6, 0))

        # Bibliotheque de reglages
        f = ttk.LabelFrame(right, text="Mes réglages enregistrés", padding=8); f.pack(fill="x", pady=(8, 0))
        row = ttk.Frame(f); row.pack(fill="x")
        self.var_preset = tk.StringVar()
        self.cb_preset = ttk.Combobox(row, textvariable=self.var_preset, state="readonly", width=24)
        self.cb_preset.pack(side="left", fill="x", expand=True)
        self.cb_preset.bind("<<ComboboxSelected>>", lambda e: self.preset_load())
        row = ttk.Frame(f); row.pack(fill="x", pady=(4, 0))
        ttk.Button(row, text="Enregistrer les réglages actuels...", command=self.preset_save).pack(side="left")
        hint_mark(row, "presets").pack(side="left")
        ttk.Button(row, text="Supprimer", command=self.preset_delete).pack(side="right")
        self._presets_refresh()

        # Image
        f = ttk.LabelFrame(right, text="Image", padding=8); f.pack(fill="x", pady=(8, 0))
        row = ttk.Frame(f); row.pack(fill="x")
        ttk.Button(row, text="Choisir une image...", command=self.on_open).pack(side="left", fill="x", expand=True)
        b = ttk.Button(row, text="Série d'images...", command=self.open_series)
        b.pack(side="left", padx=(6, 0)); Tooltip(b, HINTS["series"])
        self.series_dlg = None; self.series_current = None
        self.lbl_file = ttk.Label(f, text="", wraplength=320); self.lbl_file.pack(anchor="w", pady=(4, 0))
        row = ttk.Frame(f); row.pack(fill="x", pady=(6, 0))
        lab = ttk.Label(row, text="Style", width=15); lab.pack(side="left")
        Tooltip(lab, HINTS["style"]); hint_mark(row, "style").pack(side="left")
        self.var_style = tk.StringVar(value=self.cfg.get("style", "Trait"))
        cb = ttk.Combobox(row, textvariable=self.var_style, values=list(core.STYLES), state="readonly", width=12)
        cb.pack(side="left"); cb.bind("<<ComboboxSelected>>", lambda e: self._schedule_render())
        self.lbl_style = ttk.Label(f, text="", foreground=C["muted"], wraplength=320)
        self.lbl_style.pack(anchor="w")
        self.var_thresh = tk.IntVar(value=self.cfg.get("threshold", DEFAULTS["threshold"]))
        self._slider(f, "Seuil (noir/blanc)", self.var_thresh, 1, 254, integer=True, default=DEFAULTS["threshold"],
                     hint="threshold")
        self.var_bright = tk.DoubleVar(value=DEFAULTS["brightness"])
        self.var_contrast = tk.DoubleVar(value=DEFAULTS["contrast"])
        self.var_invert = tk.BooleanVar(value=DEFAULTS["invert"])
        self._slider(f, "Luminosité", self.var_bright, 0.3, 2.0, default=DEFAULTS["brightness"], hint="brightness")
        self._slider(f, "Contraste", self.var_contrast, 0.3, 3.0, default=DEFAULTS["contrast"], hint="contrast")
        row = ttk.Frame(f); row.pack(fill="x", pady=(4, 0))
        chk = ttk.Checkbutton(row, text="Inverser (négatif)", variable=self.var_invert, command=self._schedule_render)
        chk.pack(side="left"); Tooltip(chk, HINTS["invert"]); hint_mark(row, "invert").pack(side="left")
        ttk.Button(row, text="Tout remettre par défaut", command=self.reset_image).pack(side="right")
        row = ttk.Frame(f); row.pack(fill="x", pady=(2, 0))
        self.var_trim = tk.BooleanVar(value=self.cfg.get("trim", True))
        chk = ttk.Checkbutton(row, text="Rogner les marges blanches", variable=self.var_trim,
                              command=self._schedule_render)
        chk.pack(side="left"); Tooltip(chk, HINTS["trim"]); hint_mark(row, "trim").pack(side="left")

        # Taille
        f = ttk.LabelFrame(right, text="Taille (proportions conservées)", padding=8); f.pack(fill="x", pady=(8, 0))
        self.var_side = tk.StringVar(value=self.cfg.get("side", "h"))
        row = ttk.Frame(f); row.pack(fill="x")
        ttk.Radiobutton(row, text="Largeur", value="w", variable=self.var_side, command=self._schedule_render).pack(side="left")
        ttk.Radiobutton(row, text="Hauteur", value="h", variable=self.var_side, command=self._schedule_render).pack(side="left", padx=8)
        self.var_mm = tk.StringVar(value=str(self.cfg.get("mm", 30)))
        e = ttk.Entry(row, textvariable=self.var_mm, width=7); e.pack(side="left")
        ttk.Label(row, text="mm (max 100)").pack(side="left", padx=4)
        hint_mark(row, "size").pack(side="left")
        self.var_mm.trace_add("write", lambda *a: self._schedule_render())

        # Reglages
        f = ttk.LabelFrame(right, text="Réglages du laser", padding=8); f.pack(fill="x", pady=(8, 0))
        row = ttk.Frame(f); row.pack(fill="x")
        lab = ttk.Label(row, text="Matériau", width=15); lab.pack(side="left")
        Tooltip(lab, HINTS["material"]); hint_mark(row, "material").pack(side="left")
        self.var_material = tk.StringVar(value=self.cfg.get("material", CUSTOM))
        self.cb_material = ttk.Combobox(row, textvariable=self.var_material, state="readonly", width=22)
        self.cb_material.pack(side="left")
        self.cb_material.bind("<<ComboboxSelected>>", lambda e: self.on_material())
        row = ttk.Frame(f); row.pack(fill="x", pady=(3, 0))
        ttk.Button(row, text="Gérer les matériaux...", command=lambda: MaterialsDialog(self)).pack(side="right")
        b = ttk.Button(row, text="Grille de test...", command=self.open_grid)
        b.pack(side="right", padx=(0, 6)); Tooltip(b, HINTS["grid"])
        self.materials_refresh()
        self.var_power = tk.IntVar(value=self.cfg.get("power", 100))
        self.var_depth = tk.IntVar(value=self.cfg.get("depth", 70))
        self._slider(f, "Puissance (%)", self.var_power, 1, 100, integer=True, on_change=self.on_laser_setting,
                     hint="power")
        self._slider(f, "Profondeur (%)", self.var_depth, 1, 100, integer=True, on_change=self.on_laser_setting,
                     hint="depth")
        row = ttk.Frame(f); row.pack(fill="x", pady=(4, 0))
        lab = ttk.Label(row, text="Passes", width=15); lab.pack(side="left")
        Tooltip(lab, HINTS["passes"]); hint_mark(row, "passes").pack(side="left")
        self.var_passes = tk.IntVar(value=self.cfg.get("passes", 1))
        ttk.Spinbox(row, from_=1, to=10, width=5, textvariable=self.var_passes,
                    command=self._refresh_info).pack(side="left")
        row = ttk.Frame(f); row.pack(fill="x", pady=(4, 0))
        lab = ttk.Label(row, text="Repasse début (mm)", width=19); lab.pack(side="left")
        Tooltip(lab, HINTS["overlap"]); hint_mark(row, "overlap").pack(side="left")
        self.var_overlap = tk.DoubleVar(value=self.cfg.get("overlap", 0.0))   # optionnelle (choix de l'utilisateur)
        ttk.Spinbox(row, from_=0, to=50, increment=1, width=5, textvariable=self.var_overlap,
                    command=self._refresh_info).pack(side="left")
        ttk.Label(row, text="(style Contour)", foreground=C["muted"]).pack(side="left", padx=4)

        # Actions
        f = ttk.LabelFrame(right, text="Cadrage et gravure", padding=8); f.pack(fill="x", pady=(8, 0))
        self.var_pv_power = tk.IntVar(value=self.cfg.get("preview_power", 2))
        self.row_pv_power = self._slider(f, "Point de cadrage", self.var_pv_power, 1, 10, integer=True, default=2,
                                         on_change=lambda: None, hint="preview_power")
        row = ttk.Frame(f); row.pack(fill="x", pady=(4, 0))
        lab = ttk.Label(row, text="Le point suit :"); lab.pack(side="left")
        Tooltip(lab, HINTS["frame_mode"])
        self.var_frame_mode = tk.StringVar(value=self.cfg.get("frame_mode", "Contour"))
        for t in ("Rectangle", "Contour"):
            ttk.Radiobutton(row, text=t.lower(), value=t, variable=self.var_frame_mode,
                            command=self._frame_mode_changed).pack(side="left", padx=(6, 0))
        row = ttk.Frame(f); row.pack(fill="x", pady=(2, 0))
        lab = ttk.Label(row, text="Centrage :"); lab.pack(side="left")
        Tooltip(lab, HINTS["guide"])
        for t, txt in (("TraitH", "trait horizontal"), ("TraitV", "trait vertical")):
            ttk.Radiobutton(row, text=txt, value=t, variable=self.var_frame_mode,
                            command=self._frame_mode_changed).pack(side="left", padx=(6, 0))
        self.guide = {"x": None, "y": None, "size": None}   # trait de centrage, en points de l'image
        self.btn_preview = ttk.Button(f, text="Cadrage : démarrer", command=self.on_preview)
        self.btn_preview.pack(fill="x", pady=(4, 0))
        row = ttk.Frame(f); row.pack(fill="x", pady=(6, 0))
        self.btn_engrave = ttk.Button(row, text="GRAVER", command=self.on_engrave, style="Go.Accent.TButton")
        self.btn_engrave.pack(side="left", fill="x", expand=True)
        self.btn_pause = ttk.Button(row, text="Pause", width=10, command=self.on_pause)
        self.btn_pause.pack(side="left", padx=(6, 0), fill="y")
        self.btn_stop = danger_button(f, "ARRÊT", self.on_stop, big=True)
        self.btn_stop.pack(fill="x", pady=(8, 0))
        Tooltip(self.btn_preview, HINTS["preview"]); Tooltip(self.btn_engrave, HINTS["engrave"])
        Tooltip(self.btn_stop, HINTS["stop"]); Tooltip(self.btn_pause, HINTS["pause"])

        # Zone a regraver
        f = ttk.LabelFrame(right, text="Regraver une zone", padding=8); f.pack(fill="x", pady=(8, 0))
        row = ttk.Frame(f); row.pack(fill="x")
        self.lbl_zone = ttk.Label(row, text="Trace un rectangle sur l'aperçu (clic + glisser).",
                                  foreground=C["muted"], wraplength=300)
        self.lbl_zone.pack(side="left"); hint_mark(row, "zone").pack(side="left")
        row = ttk.Frame(f); row.pack(fill="x", pady=(4, 0))
        self.btn_zone_done = ttk.Button(row, text="Partie déjà gravée", command=self.zone_from_progress)
        self.btn_zone_done.pack(side="left")
        self.btn_zone_clear = ttk.Button(row, text="Effacer", command=self.zone_clear)
        self.btn_zone_clear.pack(side="left", padx=6)
        self.btn_zone_engrave = ttk.Button(f, text="Regraver la zone", command=self.on_engrave_zone)
        self.btn_zone_engrave.pack(fill="x", pady=(4, 0))
        self.btn_correct = ttk.Button(f, text="Correction des ratés (Contour)...", command=self.open_correction)
        self.btn_correct.pack(fill="x", pady=(4, 0))
        Tooltip(self.btn_correct, HINTS["correction"])
        self.corr_dlg = None
        Tooltip(self.btn_zone_done, HINTS["zone_done"]); Tooltip(self.btn_zone_engrave, HINTS["zone"])

        # Progression
        f = ttk.LabelFrame(right, text="Progression", padding=8); f.pack(fill="x", pady=(8, 0))
        ttk.Label(f, text="Envoi du fichier").pack(anchor="w")
        self.pb_transfer = ttk.Progressbar(f, maximum=100); self.pb_transfer.pack(fill="x")
        self.lbl_transfer = ttk.Label(f, text=""); self.lbl_transfer.pack(anchor="w")
        ttk.Label(f, text="Gravure").pack(anchor="w", pady=(6, 0))
        self.pb_engrave = ttk.Progressbar(f, maximum=100); self.pb_engrave.pack(fill="x")
        self.lbl_engrave = ttk.Label(f, text=""); self.lbl_engrave.pack(anchor="w")

        # Journal
        f = ttk.LabelFrame(root, text="Journal", padding=6)
        f.grid(row=1, column=0, sticky="nsew", pady=(12, 0))
        self.log = tk.Text(f, height=6, font=("Cascadia Mono", 9), state="disabled", relief="flat", bd=0,
                           highlightthickness=0, padx=8, pady=6, bg=C["log_bg"], fg=C["log_fg"],
                           insertbackground=C["log_fg"])
        self.log.pack(fill="both", expand=True)

    def _slider(self, parent, label, var, lo, hi, integer=False, default=None, on_change=None, hint=None):
        row = ttk.Frame(parent); row.pack(fill="x", pady=(3, 0))
        lab = ttk.Label(row, text=label, width=15); lab.pack(side="left")
        if hint:
            Tooltip(lab, HINTS[hint]); hint_mark(row, hint).pack(side="left")
        val = ttk.Label(row, width=5)
        def upd(*_):
            v = var.get()
            val.config(text=f"{int(round(v))}" if integer else f"{v:.2f}")
        def changed(*_):
            if integer:
                var.set(round(float(var.get())))
            upd()
            (on_change or self._schedule_render)()
        s = ttk.Scale(row, from_=lo, to=hi, variable=var, command=changed)
        s.pack(side="left", fill="x", expand=True)
        val.pack(side="left")
        if default is not None:
            ttk.Button(row, text="défaut", width=6,
                       command=lambda: (var.set(default), changed())).pack(side="left", padx=(4, 0))
        var.trace_add("write", lambda *_: upd())
        upd()
        return row

    def _log(self, msg):
        line = time.strftime("%H:%M:%S ") + msg
        self.log.config(state="normal")
        self.log.insert("end", line + "\n")
        self.log.see("end"); self.log.config(state="disabled")
        try:                                   # journal aussi sur disque (diagnostic apres coup),
            lf = os.path.join(os.path.dirname(CONFIG), "journal.log")   # a cote des reglages
            if os.path.exists(lf) and os.path.getsize(lf) > 2_000_000:
                os.replace(lf, lf + ".1")
            with open(lf, "a", encoding="utf-8") as fh:
                fh.write(time.strftime("%Y-%m-%d ") + line + "\n")
        except OSError:
            pass

    # ---------------- reglages ----------------
    def reset_image(self):
        self.var_thresh.set(DEFAULTS["threshold"]); self.var_bright.set(DEFAULTS["brightness"])
        self.var_contrast.set(DEFAULTS["contrast"]); self.var_invert.set(DEFAULTS["invert"])
        self._log("Réglages de l'image remis par défaut")
        self._schedule_render()

    def materials_refresh(self):
        self.materials = materials_effective()
        self.cb_material.config(values=[CUSTOM] + list(self.materials))
        if self.var_material.get() not in self.materials:
            self.var_material.set(CUSTOM)

    def on_material(self):
        m = self.var_material.get()
        if m in self.materials:
            v = self.materials[m]
            self._setting_material = True
            self.var_power.set(v["power"]); self.var_depth.set(v["depth"]); self.var_passes.set(v["passes"])
            if v.get("overlap") is not None:
                self.var_overlap.set(v["overlap"])
            self._setting_material = False
            src = {"LaserPecker": "valeurs de l'appli LaserPecker", "modifié": "valeurs modifiées par toi",
                   "perso": "matériau personnel"}[v["origin"]]
            self._log(f"Matériau « {m} » : puissance {v['power']} %, profondeur {v['depth']} %, "
                      f"{v['passes']} passe(s)"
                      + (f", repasse du début {v['overlap']:g} mm" if v.get("overlap") is not None else "")
                      + f" ({src})")
        self._refresh_info()

    def on_laser_setting(self):
        """Puissance ou profondeur touchee a la main : si ca ne correspond plus au materiau, on passe en Personnalise."""
        m = self.var_material.get()
        if not getattr(self, "_setting_material", False) and m in self.materials:
            v = self.materials[m]
            if (v["power"], v["depth"]) != (int(self.var_power.get()), int(self.var_depth.get())):
                self.var_material.set(CUSTOM)
        self._refresh_info()

    def current_settings(self):
        return {"style": self.var_style.get(), "threshold": int(self.var_thresh.get()),
                "brightness": round(float(self.var_bright.get()), 2),
                "contrast": round(float(self.var_contrast.get()), 2), "invert": bool(self.var_invert.get()),
                "side": self.var_side.get(), "mm": self.var_mm.get(), "material": self.var_material.get(),
                "power": int(self.var_power.get()), "depth": int(self.var_depth.get()),
                "passes": max(1, int(self.var_passes.get() or 1)), "trim": bool(self.var_trim.get()),
                "overlap": self._overlap()}

    def _overlap(self):
        try:
            return max(0.0, min(50.0, float(self.var_overlap.get())))
        except (tk.TclError, ValueError):
            return 0.0

    def _is_contour(self):
        return core.STYLES[self.var_style.get()][0] == 0x30

    def apply_settings(self, s):
        self._setting_material = True
        for key, var in (("style", self.var_style), ("threshold", self.var_thresh), ("brightness", self.var_bright),
                         ("contrast", self.var_contrast), ("invert", self.var_invert), ("side", self.var_side),
                         ("mm", self.var_mm), ("power", self.var_power), ("depth", self.var_depth),
                         ("passes", self.var_passes), ("trim", self.var_trim), ("material", self.var_material),
                         ("overlap", self.var_overlap)):
            if key in s:
                var.set(s[key])
        self._setting_material = False
        self._schedule_render()

    def _presets_refresh(self, select=None):
        self.presets = load_presets()
        self.cb_preset.config(values=sorted(self.presets))
        self.var_preset.set(select or "")

    def preset_load(self):
        name = self.var_preset.get()
        if name in self.presets:
            self.apply_settings(self.presets[name])
            s = self.presets[name]
            self._log(f"Réglages « {name} » chargés : {s['style']}, {s['mm']} mm ({'largeur' if s['side'] == 'w' else 'hauteur'}), "
                      f"puissance {s['power']} %, profondeur {s['depth']} %, {s['passes']} passe(s)")

    def preset_save(self):
        from tkinter import simpledialog
        name = simpledialog.askstring("Enregistrer les réglages", "Nom de ces réglages :",
                                      initialvalue=self.var_preset.get() or "", parent=self)
        if not name or not name.strip():
            return
        name = name.strip()
        if name in self.presets and not messagebox.askyesno("Enregistrer", f"« {name} » existe déjà. Le remplacer ?"):
            return
        self.presets[name] = self.current_settings(); save_presets(self.presets)
        self._presets_refresh(select=name)
        self._log(f"Réglages enregistrés sous « {name} »")

    def preset_delete(self):
        name = self.var_preset.get()
        if name in self.presets and messagebox.askyesno("Supprimer", f"Supprimer les réglages « {name} » ?"):
            del self.presets[name]; save_presets(self.presets)
            self._presets_refresh()
            self._log(f"Réglages « {name} » supprimés")

    # ---------------- image ----------------
    def on_open(self):
        path = filedialog.askopenfilename(title="Choisir une image",
            filetypes=[("Images", "*.jpg *.jpeg *.png *.bmp *.gif *.webp *.tif *.tiff"), ("Tous", "*.*")])
        if not path:
            return
        try:
            self.src = core.load_image(path)
        except Exception as e:
            messagebox.showerror("Image", f"Impossible d'ouvrir l'image :\n{e}"); return
        self.lbl_file.config(text=os.path.basename(path) + f"  ({self.src.size[0]} x {self.src.size[1]} px)")
        self.series_current = None             # image seule : hors serie
        self._log(f"Image chargée : {path}")
        self.zone = None; self._zone_label()
        self._schedule_render()

    def _source(self):
        """Image source, rognee de ses marges blanches si l'option est cochee (calcul mis en cache)."""
        if not self.src:
            return None
        if self.var_trim.get():
            if getattr(self, "_trim_key", None) is not self.src:
                self._trimmed = core.trim_white(self.src); self._trim_key = self.src
            return self._trimmed
        return self.src

    def _geometry(self):
        try:
            mm = float(self.var_mm.get().replace(",", "."))
        except ValueError:
            return None
        if not self.src or mm <= 0:
            return None
        return core.size_px(self._source(), self.var_side.get(), mm)

    def _schedule_render(self):
        if self._render_after:
            self.after_cancel(self._render_after)
        self._render_after = self.after(200, self._refresh)

    def _refresh(self):
        self._render_after = None
        g = self._geometry()
        self.rendered = None
        if g:
            w, h, w_mm, h_mm = g
            if w_mm > core.MAX_MM + 1e-6 or h_mm > core.MAX_MM + 1e-6:
                # trop grand : on ramene a la plus grande taille qui tient, proportions gardees
                k = core.MAX_MM / max(w_mm, h_mm)
                new_mm = (w_mm if self.var_side.get() == "w" else h_mm) * k
                new_mm = int(new_mm * 10) / 10          # arrondi par defaut au 1/10 de mm
                self._log(f"{w_mm:.1f} x {h_mm:.1f} mm dépasse 100 mm : réduit à "
                          f"{w_mm * k:.1f} x {h_mm * k:.1f} mm")
                self._auto_note = (f"Réduit automatiquement : {w_mm:.1f} x {h_mm:.1f} mm dépassait "
                                   f"la limite du laser (100 mm)")
                self.var_mm.set(f"{new_mm:g}")           # relance le rendu a la bonne taille
                return
            else:
                self.rendered = core.render(self._source(), w, h, self.var_bright.get(),
                                            self.var_contrast.get(), self.var_invert.get(),
                                            self.var_style.get(), int(self.var_thresh.get()))
                self.paths = core.trace_contours(self.rendered) if self._is_contour() else None
                if self._is_contour() and not self.paths:
                    self._log("Style Contour : aucune forme noire dans l'image (essaie le seuil ou Inverser)")
                if getattr(self, "zone", None) and getattr(self, "_zone_size", None) != (w, h):
                    self.zone = None                       # la taille a change : la zone n'a plus de sens
                    self.lbl_zone.config(text="Trace un rectangle sur l'aperçu (clic + glisser).")
                note = getattr(self, "_auto_note", None); self._auto_note = None
                self.lbl_dims.config(text=f"{w_mm:.1f} x {h_mm:.1f} mm   ({w} x {h} points)"
                                     + (f"\n{note}" if note else ""),
                                     foreground=C["warn"] if note else "")
        elif self.src:
            self.lbl_dims.config(text="Taille invalide", foreground=C["err"])
        self._draw()
        self._refresh_info()

    def _draw(self):
        self.canvas.delete("all")
        if not self.rendered:
            self.canvas.create_text(20, 20, anchor="nw", fill=C["muted"], font=("Segoe UI", 12),
                text="Choisis une image pour voir le rendu prévu (niveaux de gris).")
            return
        cw = max(50, self.canvas.winfo_width() - 20); ch = max(50, self.canvas.winfo_height() - 20)
        w, h = self.rendered.size
        k = min(cw / w, ch / h)
        paths = getattr(self, "paths", None) if self._is_contour() else None
        if paths is not None:                  # style Contour : fond blanc, les traces par-dessus
            disp = core.Image.new("L", (max(1, int(w * k)), max(1, int(h * k))), 255)
        else:
            disp = self.rendered.resize((max(1, int(w * k)), max(1, int(h * k))),
                                        core.Image.NEAREST if k > 1 else core.Image.LANCZOS)
        self._tkimg = ImageTk.PhotoImage(disp)
        cx, cy = self.canvas.winfo_width() // 2, self.canvas.winfo_height() // 2
        self.canvas.create_image(cx, cy, image=self._tkimg)
        # correspondance aperçu <-> points de l'image (pour tracer la zone)
        self._disp = (cx - disp.size[0] / 2, cy - disp.size[1] / 2, disp.size[0] / w)
        if paths:
            ox, oy, k2 = self._disp
            for p in paths:
                self.canvas.create_line(*[v for x, y in p for v in (ox + x * k2, oy + y * k2)],
                                        fill="#000", width=2)
        if getattr(self, "zone", None):
            ox, oy, k2 = self._disp
            x0, y0, x1, y1 = self.zone
            self.canvas.create_rectangle(ox + x0 * k2, oy + y0 * k2, ox + x1 * k2, oy + y1 * k2,
                                         outline="#ffb300", width=2, dash=(6, 3))
        axis = self._guide_mode() if hasattr(self, "var_frame_mode") else None
        if axis:                               # trait de centrage (bleu), a deplacer a la souris
            ox, oy, k2 = self._disp
            g = self._guide_pos(axis)
            if axis == "y":
                y = oy + g * k2
                self.canvas.create_line(ox - 12, y, ox + w * k2 + 12, y, fill="#00b0ff", width=3)
                self.canvas.create_text(ox + 4, oy - 6, anchor="sw", fill="#00b0ff",   # au-dessus de l'image
                                        text=f"trait à {g / 10:.1f} mm du haut", font=("Segoe UI", 10, "bold"))
            else:
                x = ox + g * k2
                self.canvas.create_line(x, oy - 12, x, oy + h * k2 + 12, fill="#00b0ff", width=3)
                self.canvas.create_text(x, oy - 14, anchor="s", fill="#00b0ff",
                                        text=f"trait à {g / 10:.1f} mm de la gauche", font=("Segoe UI", 10, "bold"))

    # ---------------- zone a regraver ----------------
    def _to_img(self, ex, ey):
        ox, oy, k = self._disp
        w, h = self.rendered.size
        return (min(w, max(0, (ex - ox) / k)), min(h, max(0, (ey - oy) / k)))

    def _guide_move(self, e):
        axis = self._guide_mode()
        x, y = self._to_img(e.x, e.y)
        self._guide_pos(axis)                  # (remet a jour la taille de reference)
        self.guide[axis] = y if axis == "y" else x
        self._draw()

    def _zone_press(self, e):
        if not self.rendered or not hasattr(self, "_disp"):
            return
        if self._guide_mode():                 # mode trait de centrage : la souris deplace le trait
            self._guide_drag = True; self._guide_move(e); return
        self._zone_start = self._to_img(e.x, e.y)

    def _zone_drag(self, e):
        if getattr(self, "_guide_drag", False):
            self._guide_move(e); return
        if getattr(self, "_zone_start", None) is None:
            return
        x0, y0 = self._zone_start; x1, y1 = self._to_img(e.x, e.y)
        self.zone = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
        self._zone_size = self.rendered.size
        self._draw()

    def _zone_release(self, e):
        if getattr(self, "_guide_drag", False):
            self._guide_move(e); self._guide_drag = False
            axis = self._guide_mode()
            self._log(f"Trait de centrage placé à {self._guide_pos(axis) / 10:.1f} mm "
                      + ("du haut" if axis == "y" else "de la gauche"))
            if self.previewing:                # le laser suit tout de suite la nouvelle position
                self.on_preview(); self.on_preview()
            return
        self._zone_drag(e); self._zone_start = None
        if self.zone and (self.zone[2] - self.zone[0] < 3 or self.zone[3] - self.zone[1] < 3):
            self.zone = None; self._draw()                 # simple clic : pas de zone
        self._zone_label(); self._update_buttons()

    def _zone_label(self):
        if not getattr(self, "zone", None):
            self.lbl_zone.config(text="Trace un rectangle sur l'aperçu (clic + glisser).", foreground=C["muted"])
            return
        x0, y0, x1, y1 = self.zone
        k = 1 / core.POINTS_PER_MM
        self.lbl_zone.config(text=f"Zone : {(x1 - x0) * k:.1f} x {(y1 - y0) * k:.1f} mm, "
                                  f"à {x0 * k:.1f} mm du bord gauche, {y0 * k:.1f} mm du haut",
                             foreground=C["warn"])

    def zone_clear(self):
        self.zone = None; self._draw(); self._zone_label(); self._update_buttons()

    def zone_from_progress(self):
        """Haut de l'image jusqu'a l'avancement atteint (le laser grave de haut en bas)."""
        if not self.rendered:
            return
        pct = getattr(self, "last_pct", 0) or 0
        if pct <= 0:
            messagebox.showinfo("Zone", "Aucun avancement connu : lance (puis arrête ou mets en pause) "
                                        "une gravure d'abord, ou trace la zone à la main."); return
        w, h = self.rendered.size
        self.zone = (0, 0, w, min(h, h * pct / 100 + 2))   # +2 lignes de marge
        self._zone_size = self.rendered.size
        self._draw(); self._zone_label(); self._update_buttons()
        self._log(f"Zone = partie déjà gravée : {pct} % de la hauteur (à ajuster si besoin)")

    def on_engrave_zone(self):
        if not self.rendered or not getattr(self, "zone", None):
            return
        img = core.only_zone(self.rendered, self.zone)
        self._start_engrave(img, "Regraver la zone",
                            "Seule la zone encadrée sera gravée, à la même position.\n"
                            "NE DÉPLACE PAS la pièce depuis la gravure précédente.")

    def _job_stats(self, img=None):
        """(mode, nb trames, points comptes pour l'estimation, cle de vitesse, estimation fiable ?)"""
        img = img or self.rendered
        w, h = img.size
        mode = core.STYLES[self.var_style.get()][0]
        if mode == 0x30:
            # traces : duree = longueur / (K x vitesse) ; « points » = longueur / vitesse, pour que
            # la mesure en fin de gravure (points / s) donne directement K
            paths = core.overlap_paths(getattr(self, "paths", None) or [], self._overlap())
            nbytes = sum(6 + 4 * len(p) for p in paths)
            frames = 1 + (nbytes + core.CHUNK - 1) // core.CHUNK
            speed = core.depth_to_speed(int(self.var_depth.get()))
            return mode, frames, core.path_length_mm(paths) / speed, "rate_path_k", "rate_path_k" in self.cfg
        if mode == 0x40:
            segs = len(core.encode_segments(img)) // 6
            frames = 1 + (segs * 6 + core.CHUNK - 1) // core.CHUNK
            black = img.histogram()[0]
            return mode, frames, black, "rate_bin_px_s", "rate_bin_px_s" in self.cfg
        return mode, 1 + (w * h + core.CHUNK - 1) // core.CHUNK, w * h, "rate_px_s", True

    def _refresh_info(self):
        self.lbl_style.config(text=core.STYLES[self.var_style.get()][1])
        if not self.rendered:
            self.lbl_info.config(text=""); self._update_buttons(); return
        passes = max(1, int(self.var_passes.get() or 1))
        mode, frames, pts, key, sure = self._job_stats()
        rate = self._rate(key)
        est = pts * passes / rate
        approx = "" if sure else " (approximative, affinée après la 1re gravure de ce type)"
        self.lbl_info.config(text=f"{self.var_style.get()}   {self.var_material.get()}   "
                                  f"Puissance {int(self.var_power.get())} %   Profondeur {int(self.var_depth.get())} %   "
                                  f"Passes {passes}\nFichier : {frames} trames   "
                                  f"Durée estimée : {core.fmt_duration(est)}{approx}")
        self._update_buttons()

    def _rate(self, key):
        return self.cfg.get(key, core.DEFAULT_PATH_K if key == "rate_path_k" else core.DEFAULT_RATE_PX_S)

    def open_grid(self):
        if self.grid_dlg is not None and self.grid_dlg.winfo_exists():
            self.grid_dlg.lift(); return
        MaterialTestDialog(self)

    def _update_buttons(self):
        if self.grid_dlg is not None and self.grid_dlg.winfo_exists():
            self.grid_dlg.update_buttons()
        ok = self.connected and self.rendered is not None and not self.engraving and not self.grid_running
        self.btn_engrave.config(state="normal" if ok else "disabled")
        self.btn_preview.config(state="normal" if ok else "disabled")
        self.btn_connect.config(state="disabled" if self.connected else "normal")
        self.btn_disconnect.config(state="normal" if self.connected and not self.engraving else "disabled")
        self.btn_pause.config(state="normal" if self.connected and self.engraving else "disabled")
        has_zone = bool(getattr(self, "zone", None)) and not self._is_contour()   # zone : images en points
        self.btn_zone_engrave.config(state="normal" if ok and has_zone else "disabled")
        self.btn_zone_clear.config(state="normal" if has_zone else "disabled")
        self.btn_zone_done.config(state="normal" if self.rendered is not None and not self.engraving else "disabled")
        if hasattr(self, "btn_correct"):
            self.btn_correct.config(state="normal" if self._is_contour() and self.paths and not self.engraving
                                    and not self.grid_running else "disabled")

    def open_correction(self):
        if self.corr_dlg is not None and self.corr_dlg.winfo_exists():
            self.corr_dlg.lift(); return
        if self._is_contour() and self.paths:
            self.corr_dlg = CorrectionDialog(self)

    # ---------------- actions ----------------
    def on_connect(self):
        self.picker = DevicePicker(self)

    def connect_to(self, address):
        """Appelee par la fenetre de choix."""
        self.lbl_state.config(text="Connexion et vérification...", foreground=C["warn"])
        fut = self.runner.submit(self.dev.connect(address))
        def done(f):
            try:
                f.result()
            except Exception as e:
                self.events.put(("conn_failed", str(e)))
        fut.add_done_callback(done)

    def on_disconnect(self):
        if self.previewing:
            self.on_preview()
        self.runner.submit(self.dev.disconnect())
        self.connected = False
        self.lbl_state.config(text="Déconnecté (le laser est libre pour la tablette)", foreground=C["err"])
        self._log("Déconnexion demandée")
        self._update_buttons()

    def on_preview(self):
        if not self.rendered:
            return
        w, h = self.rendered.size
        model = core.model_from_firmware(core.FIRMWARE)
        power = int(self.var_pv_power.get()) if core.supports_preview_power(model) else core.PREVIEW_POWER_DEFAULT
        if self.previewing:
            self.runner.submit(self.dev.stop_preview())
            self.previewing = False
            self.btn_preview.config(text="Cadrage : démarrer")
            return
        self.cfg["preview_power"] = power; save_cfg(self.cfg)
        # apercu CONTINU : fichier d'apercu a part (trace repete, jamais grave), commande renvoyee
        # juste avant la fin de chaque passage. Contour et styles noir et blanc a formes nettes :
        # le point suit le CONTOUR du dessin ; photo (Trame, Gris) ou dessin trop detaille : le cadre.
        want = self.var_frame_mode.get()
        self.cfg["frame_mode"] = want; save_cfg(self.cfg)
        shapes = getattr(self, "paths", None) if self._is_contour() and want == "Contour" else None
        if not shapes and want == "Contour" and self.var_style.get() in ("Trait", "Crayon", "Tampon"):
            shapes = core.trace_contours(self.rendered)
            if sum(len(p) for p in shapes) > 2500:
                shapes = None
        what = "la forme du dessin"
        if want == "TraitH":                   # trait de centrage : aller-retour sur toute la largeur
            gy = self._guide_pos("y")
            shapes, what = [[(0, gy), (w, gy)]], f"le trait horizontal de centrage ({gy / 10:.1f} mm du haut)"
        elif want == "TraitV":
            gx = self._guide_pos("x")
            shapes, what = [[(gx, 0), (gx, h)]], f"le trait vertical de centrage ({gx / 10:.1f} mm de la gauche)"
        if not shapes:
            shapes, what = [[(0, 0), (w, 0), (w, h), (0, h), (0, 0)]], "le cadre de l'image"
        pv, dur = core.contour_preview_job(shapes, frame=(w, h))
        self._log(f"Cadrage continu : le point suit {what} "
                  f"({core.path_length_mm(shapes):.0f} mm par tour, relance toutes les {dur * 0.95:.1f} s)")
        fut = self.runner.submit(self.dev.start_path_preview(pv, power, interval=dur * 0.95))
        def started(f):                        # envoi refuse : ne pas laisser croire que ca tourne
            try:
                good = f.result()              # None = demande remplacee par une plus recente : pas un echec
            except Exception:
                good = False
            if good is False:
                self.events.put(("preview_failed", None))
        fut.add_done_callback(started)
        self.previewing = True
        self.btn_preview.config(text="Cadrage : arrêter")

    def open_series(self):
        if self.series_dlg is not None and self.series_dlg.winfo_exists():
            self.series_dlg.lift(); return
        self.series_dlg = SeriesDialog(self)

    def series_settings(self):
        """Reglages qui doivent rester identiques d'une image a l'autre d'une serie."""
        return {"Matériau": self.var_material.get(), "Style": self.var_style.get(),
                "Puissance": int(self.var_power.get()), "Profondeur": int(self.var_depth.get()),
                "Passes": max(1, int(self.var_passes.get() or 1)), "Hauteur": self.var_mm.get(),
                "Rognage": "oui" if self.var_trim.get() else "non",
                "Seuil": int(self.var_thresh.get()), "Inverser": "oui" if self.var_invert.get() else "non"}

    def series_state(self):
        """Reglages de gravure a garder dans un fichier de serie (valeurs brutes)."""
        return {"material": self.var_material.get(), "style": self.var_style.get(),
                "power": int(self.var_power.get()), "depth": int(self.var_depth.get()),
                "passes": max(1, int(self.var_passes.get() or 1)), "threshold": int(self.var_thresh.get()),
                "invert": bool(self.var_invert.get()), "overlap": self._overlap(),
                "frame_mode": self.var_frame_mode.get(),
                "guide": {"x": self.guide.get("x"), "y": self.guide.get("y"),
                          "size": list(self.guide["size"]) if self.guide.get("size") else None}}

    def apply_series_state(self, s):
        self._setting_material = True
        for key, var in (("style", self.var_style), ("threshold", self.var_thresh), ("invert", self.var_invert),
                         ("overlap", self.var_overlap), ("frame_mode", self.var_frame_mode)):
            if key in s:
                var.set(s[key])
        if s.get("material") in getattr(self, "materials", {}) or s.get("material") == CUSTOM:
            self.var_material.set(s["material"])
        for key, var in (("power", self.var_power), ("depth", self.var_depth), ("passes", self.var_passes)):
            if key in s:
                var.set(s[key])                # apres le materiau : les valeurs exactes de la serie gagnent
        self._setting_material = False
        g = s.get("guide") or {}
        self.guide = {"x": g.get("x"), "y": g.get("y"), "size": tuple(g["size"]) if g.get("size") else None}
        self._refresh_info()

    def load_prepared(self, img, label, height_mm, trim, index=None):
        """Charge une image deja preparee (serie) : taille par la hauteur, rognage impose. Le
        cadrage en cours est relance avec la nouvelle image."""
        self.src = img; self.series_current = index
        self.lbl_file.config(text=label + f"  ({img.size[0]} x {img.size[1]} px)")
        self.zone = None; self._zone_label()
        self.var_trim.set(trim); self.var_side.set("h"); self.var_mm.set(f"{height_mm:g}")
        self._refresh()
        self._log(f"Série : {label} chargée ({height_mm:g} mm de haut)")
        if self.previewing:
            self.on_preview(); self.on_preview()

    def _frame_mode_changed(self):
        """Choix rectangle / contour change pendant le cadrage : on relance avec le nouveau choix."""
        self.cfg["frame_mode"] = self.var_frame_mode.get(); save_cfg(self.cfg)
        self._draw()                           # montre ou cache le trait de centrage
        if self.previewing:
            self.on_preview(); self.on_preview()

    def _guide_mode(self):
        m = self.var_frame_mode.get()
        return "y" if m == "TraitH" else "x" if m == "TraitV" else None

    def _guide_pos(self, axis):
        """Position du trait de centrage (points de l'image) : milieu par defaut ; remise au milieu si
        la taille de l'image change (sauf meme taille, cas d'une serie alignee)."""
        w, h = self.rendered.size
        if self.guide.get("size") != (w, h):
            self.guide.update(x=None, y=None, size=(w, h))
        v = self.guide.get(axis)
        if v is None:
            v = (h if axis == "y" else w) / 2
        return int(round(max(0, min(h if axis == "y" else w, v))))

    def on_engrave(self):
        if not self.rendered:
            return
        self._start_engrave(self.rendered, "Graver", "Vérifie la matière et la mise au point.")

    def _start_engrave(self, img, title, warning):
        w, h = img.size
        g = self._geometry()
        passes = max(1, int(self.var_passes.get() or 1)); power = int(self.var_power.get())
        mode, frames, pts, key, sure = self._job_stats(img)
        rate = self._rate(key)
        depth = int(self.var_depth.get())
        if mode == 0x30 and not getattr(self, "paths", None):
            messagebox.showinfo(title, "Aucun contour à graver : l'image n'a pas de forme noire "
                                       "(essaie le seuil ou « Inverser »)."); return
        # garde-fou de serie : memes reglages que les images deja gravees de la serie
        sd = self.series_dlg if self.series_current is not None else None
        if sd is not None and sd.winfo_exists() and title == "Graver":
            now = self.series_settings()
            ref = getattr(sd, "ref_settings", None)
            if ref and ref != now:
                diff = "\n".join(f"  {k} : {ref[k]} pour la série, {now[k]} maintenant"
                                 for k in now if ref.get(k) != now[k])
                if not messagebox.askyesno(title, "ATTENTION : réglages différents des images déjà gravées de la "
                                                  f"série :\n\n{diff}\n\nGraver quand même avec les réglages actuels ?"):
                    return
        if not messagebox.askyesno(title, f"{title} maintenant ?\n\n"
                f"Style : {self.var_style.get()}   Matériau : {self.var_material.get()}\n"
                f"Taille : {g[2]:.1f} x {g[3]:.1f} mm ({w} x {h} points)\n"
                f"Puissance : {power} %   Profondeur : {depth} %   Passes : {passes}\n"
                f"Fichier : {frames} trames\n"
                f"Durée estimée : {core.fmt_duration(pts * passes / rate)}"
                f"{'' if sure else ' (approximative)'}\n\n{warning}"):
            return
        self.cfg.update(self.current_settings())
        save_cfg(self.cfg)
        self.previewing = False; self.btn_preview.config(text="Cadrage : démarrer")
        if mode == 0x30:     # traces places dans le cadre de l'image : meme position que le cadrage
            self.job = core.build_path_job(core.overlap_paths(self.paths, self._overlap()),
                                           power, passes, depth, frame=img.size)
        else:
            self.job = core.build_job(img, power, passes, mode, depth)
        self.job_px = pts * passes
        self.job_rate_key = key
        self.last_pct = 0
        self.engraving = True; self.paused = False; self.btn_pause.config(text="Pause"); self._update_buttons()
        self.pb_transfer["value"] = 0; self.pb_engrave["value"] = 0
        self.lbl_transfer.config(text="Préparation..."); self.lbl_engrave.config(text="")
        self._log(f"{title} : {w}x{h} points, {len(self.job['d0'])} trames, fichier {self.job['name'].hex().upper()}, "
                  f"{self.var_style.get()}, {self.var_material.get()}, puissance {power} %, profondeur {depth} %, "
                  f"{passes} passe(s)")
        fut = self.runner.submit(self.dev.engrave(self.job))
        def done(f):
            try:
                ok = f.result()
            except Exception as e:
                self.events.put(("error", f"Envoi interrompu : {e}")); ok = False
            if not ok:
                self.events.put(("engrave_failed", None))
        fut.add_done_callback(done)

    def on_pause(self):
        if not (self.connected and self.engraving and getattr(self, "job", None)):
            return
        if not self.paused:
            self.runner.submit(self.dev.pause(self.job))
            self.paused = True; self.btn_pause.config(text="Reprendre")
            self.lbl_engrave.config(text=f"En pause à {self.last_pct} %. Tu peux changer puissance / profondeur.")
        else:
            p, d = int(self.var_power.get()), int(self.var_depth.get())
            if (p, d) != (self.job["power"], self.job["depth"]):
                # verifie le 23/12 sur LP1 Pro : le laser garde les reglages du depart a la reprise
                self._log(f"Reprise : le laser garde puissance {self.job['power']} % et profondeur "
                          f"{self.job['depth']} % (les changements pendant la pause ne sont pas appliqués)")
                messagebox.showinfo("Reprise", "Le laser reprend avec les réglages du départ : il ignore les "
                                    "changements faits pendant la pause.\n\nPour repasser plus fort sur une partie, "
                                    "laisse finir (ou arrête), puis utilise « Regraver une zone ».")
            self.runner.submit(self.dev.resume(self.job))          # reglages d'origine
            self.paused = False; self.btn_pause.config(text="Pause")
        self._update_buttons()

    def on_stop(self):
        if not self.connected:
            return
        self.paused = False; self.btn_pause.config(text="Pause")
        self.runner.submit(self.dev.stop_all())
        self.previewing = False; self.btn_preview.config(text="Cadrage : démarrer")
        if self.engraving:
            self.engraving = False
            self.lbl_engrave.config(text="Arrêtée par l'utilisateur")
        self._update_buttons()

    # ---------------- evenements du laser ----------------
    def _pump(self):
        try:
            while True:
                kind, data = self.events.get_nowait()
                self._handle(kind, data)
        except queue.Empty:
            pass
        if self.engraving and self.t_engrave:
            self._update_engrave_label()
        self.after(100, self._pump)

    def _handle(self, kind, data):
        if kind == "log":
            self._log(data)
        elif kind == "error":
            self._log("ERREUR : " + data); messagebox.showerror("Laser", data)
        elif kind == "connected":
            self.connected = True
            self.cfg["address"] = data["address"]; save_cfg(self.cfg)
            model = data.get("model") or "modèle inconnu"
            self.laser_label = f"LaserPecker {model}, firmware {data.get('firmware')}"
            self.lbl_state.config(text=f"Connecté : {self.laser_label}", foreground=C["ok"])
            self._log(f"Laser vérifié : {self.laser_label} (matériel {data.get('hardware')}, adresse {data['address']})")
            self.materials_refresh()
            if core.supports_preview_power(data.get("model")):
                if self.row_pv_power.winfo_manager() == "":
                    self.row_pv_power.pack(fill="x", pady=(3, 0), before=self.btn_preview)
            else:
                self.row_pv_power.pack_forget()      # comme l'appli : sans effet sur LP1 / LP1 Pro
            if data.get("model") not in core.TESTED_MODELS:
                msg = (f"Ce laser est un {model}. Cette application n'a été testée que sur un LP1 Pro.\n\n"
                       + ("Le protocole est le même dans l'appli officielle : ça devrait fonctionner, "
                          "mais commence par un cadrage et une petite gravure sur une chute."
                          if data.get("model") in core.SUPPORTED_MODELS else
                          "Ce modèle utilise un autre protocole : la gravure risque de ne pas fonctionner."))
                self._log("ATTENTION : " + msg.replace("\n", " "))
                messagebox.showwarning("Modèle non testé", msg)
            if getattr(self, "picker", None):
                self.picker.on_connected(); self.picker = None
            self._update_buttons()
        elif kind == "conn_failed":
            self.lbl_state.config(text="Non connecté", foreground=C["err"])
            self._log("Connexion refusée : " + (data or ""))
            if getattr(self, "picker", None):
                self.picker.on_failed(data or "Connexion impossible")
            self._update_buttons()
        elif kind == "scan_item":
            if getattr(self, "picker", None):
                self.picker.add(data)
        elif kind == "scan_end":
            if getattr(self, "picker", None):
                self.picker.finish(data)
        elif kind == "scan_error":
            if getattr(self, "picker", None):
                self.picker.on_failed("Recherche impossible : " + data)
        elif kind == "disconnected":
            self.connected = False
            self.lbl_state.config(text="Déconnecté", foreground=C["err"])
            self._log("Laser déconnecté"); self._update_buttons()
        elif kind == "status":
            if not self.engraving:
                temp = f", {data['temp']} °C" if data and "temp" in data else ""
                self.lbl_state.config(text=f"Connecté : {getattr(self, 'laser_label', 'LaserPecker')}"
                                           f"\n{data['mode_text'] if data else 'au repos'}{temp}", foreground=C["ok"])
        elif kind == "laser_error":
            self._log("LASER : " + (data["error_text"] or f"erreur {data['error']}"))
            messagebox.showerror("Le laser signale un problème",
                                 data["error_text"] or f"Code d'erreur {data['error']} (inconnu).")
        elif kind == "settings":
            if data:
                self._log(f"Réglages machine : buzzer {'activé' if data['buzzer'] else 'coupé'}, "
                          f"mode sécurité {'activé' if data['safe'] else 'coupé'}")
        elif kind == "files":
            self._log(f"Fichiers dans le laser (expérimental) : "
                      f"{', '.join(n.hex().upper() for n in data) if data else 'réponse non comprise'}")
        elif kind == "transfer":
            pct = 100 * data["done"] / data["total"]
            self.pb_transfer["value"] = pct
            self.lbl_transfer.config(text=f"{data['done']} / {data['total']} trames ({pct:.0f} %), "
                                          f"reste {core.fmt_duration(data['remaining'])}")
        elif kind == "started":
            self.t_engrave = time.time()
            self.lbl_transfer.config(text="Fichier envoyé et accepté par le laser")
            self._log("Le laser a démarré la gravure")
        elif kind in ("grid_step", "grid_cell_done", "grid_end"):
            d = self.grid_dlg
            if kind == "grid_end":
                self.grid_running = False
            if d is not None and d.winfo_exists():
                {"grid_step": d.on_step, "grid_cell_done": d.on_cell_done, "grid_end": d.on_end}[kind](data)
            self._update_buttons()
        elif kind == "progress" and self.grid_running and self.grid_dlg is not None:
            if self.grid_dlg.winfo_exists():
                base = self.grid_dlg.lbl_run.cget("text").split("  (")[0]
                self.grid_dlg.lbl_run.config(text=f"{base}  ({data['pct']} %, {data.get('temp', '?')} °C)")
        elif kind == "progress":
            if self.engraving:
                self.pb_engrave["value"] = data["pct"]
                self.last_pct = data["pct"]
                if "temp" in data:
                    self.lbl_state.config(text=f"Connecté : {getattr(self, 'laser_label', 'LaserPecker')}"
                                               f"\nen gravure, {data['temp']} °C", foreground=C["ok"])
        elif kind == "done":
            if self.engraving and self.series_current is not None and self.series_dlg is not None \
                    and self.series_dlg.winfo_exists():
                self.series_dlg.mark_done(self.series_current)
            if self.engraving:
                dur = time.time() - (self.t_engrave or time.time())
                self.pb_engrave["value"] = 100
                self.lbl_engrave.config(text=f"Terminée en {core.fmt_duration(dur)}")
                self._log(f"Gravure terminée en {core.fmt_duration(dur)}")
                if dur > 20 and self.job_px:
                    key = getattr(self, "job_rate_key", "rate_px_s")
                    self.cfg[key] = round(self.job_px / dur, 3 if key == "rate_path_k" else 1); save_cfg(self.cfg)
                    unit = "mm/s par unité de vitesse" if key == "rate_path_k" else "points/s"
                    self._log(f"Vitesse mesurée ({key}) : {self.cfg[key]} {unit}, sert aux prochaines estimations")
                self.engraving = False; self.t_engrave = None
                self.paused = False; self.btn_pause.config(text="Pause")
                self._update_buttons(); self._refresh_info()
        elif kind == "engrave_failed":
            self.engraving = False; self.paused = False; self.btn_pause.config(text="Pause"); self._update_buttons()
        elif kind == "preview":
            pass
        elif kind == "preview_failed":
            if self.previewing:
                self.previewing = False; self.btn_preview.config(text="Cadrage : démarrer")
            self._log("Cadrage non démarré : le laser n'a pas accepté le fichier d'aperçu "
                      "(encore occupé ?). Attends quelques secondes et relance le cadrage.")
        elif kind == "corr_done":
            self.grid_running = False; self._update_buttons()
            d = self.corr_dlg
            if d is not None and d.winfo_exists():
                d.on_pass_done(data)

    def _update_engrave_label(self):
        el = time.time() - self.t_engrave
        pct = self.pb_engrave["value"]
        rest = f", reste ~{core.fmt_duration(el * (100 - pct) / pct)}" if pct >= 3 else ""
        self.lbl_engrave.config(text=f"{pct:.0f} %   écoulé {core.fmt_duration(el)}{rest}")

class MaterialTestDialog(tk.Toplevel):
    """Grille de test : une gravure par case (le laser n'applique qu'un reglage par gravure),
    toutes avec une image de meme taille donc a la meme position ; puis choix de la meilleure case."""
    def __init__(self, app):
        super().__init__(app)
        self.app = app; app.grid_dlg = self
        self.title("Grille de test de matériau")
        self.transient(app)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.grid_data = None; self.running = False; self.cancel = False; self.done_cells = set()
        self.selected = None; self.previewing = False
        top = ttk.Frame(self, padding=10); top.pack(fill="both", expand=True)
        top.columnconfigure(0, weight=1); top.rowconfigure(0, weight=1)
        self.cv = tk.Canvas(top, bg=C["canvas"], highlightthickness=0, cursor="hand2")
        self.cv.grid(row=0, column=0, sticky="nsew")
        self.cv.bind("<Button-1>", self.on_click)
        self.cv.bind("<Configure>", lambda e: self.draw())
        side = scroll_panel(top)

        def spin(parent, label, var, lo, hi, row, inc=1):
            ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=2)
            sp = ttk.Spinbox(parent, from_=lo, to=hi, increment=inc, width=6, textvariable=var,
                             command=self.rebuild)
            sp.grid(row=row, column=1, sticky="w"); sp.bind("<KeyRelease>", lambda e: self.rebuild())
        f = ttk.LabelFrame(side, text="Grille", padding=6); f.pack(fill="x")
        self.v_rows = tk.IntVar(value=4); self.v_cols = tk.IntVar(value=4)
        self.v_p_lo = tk.IntVar(value=40); self.v_p_hi = tk.IntVar(value=100)
        self.v_d_lo = tk.IntVar(value=20); self.v_d_hi = tk.IntVar(value=80)
        self.v_cell = tk.DoubleVar(value=8.0); self.v_gap = tk.DoubleVar(value=3.0)
        self.v_passes = tk.IntVar(value=1); self.v_labels = tk.BooleanVar(value=True)
        spin(f, "Lignes (puissance)", self.v_rows, 1, 6, 0)
        spin(f, "Puissance de (%)", self.v_p_lo, 1, 100, 1, 5)
        spin(f, "à (%)", self.v_p_hi, 1, 100, 2, 5)
        spin(f, "Colonnes (profondeur)", self.v_cols, 1, 6, 3)
        spin(f, "Profondeur de (%)", self.v_d_lo, 1, 100, 4, 5)
        spin(f, "à (%)", self.v_d_hi, 1, 100, 5, 5)
        spin(f, "Taille d'une case (mm)", self.v_cell, 3, 20, 6, 1)
        spin(f, "Écart (mm)", self.v_gap, 1, 10, 7, 1)
        spin(f, "Passes", self.v_passes, 1, 5, 8)
        self.v_kind = tk.StringVar(value=self.app.cfg.get("grid_kind", "Points"))
        rk = ttk.Frame(f); rk.grid(row=9, column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Label(rk, text="Cases :").pack(side="left")
        ttk.Radiobutton(rk, text="pleines (points)", value="Points", variable=self.v_kind,
                        command=self.rebuild).pack(side="left", padx=(4, 0))
        ttk.Radiobutton(rk, text="contour (tracés)", value="Tracés", variable=self.v_kind,
                        command=self.rebuild).pack(side="left", padx=(4, 0))
        # Etiquettes : leur propre reglage, retenu d'une fois sur l'autre (au depart : celui de
        # la fenetre principale). Elles ne servent qu'a se reperer, pas au test.
        f = ttk.LabelFrame(side, text="Étiquettes (chiffres)", padding=6); f.pack(fill="x", pady=(8, 0))
        cfg = self.app.cfg
        self.v_lab_power = tk.IntVar(value=int(cfg.get("grid_label_power", self.app.var_power.get())))
        self.v_lab_depth = tk.IntVar(value=int(cfg.get("grid_label_depth", self.app.var_depth.get())))
        ttk.Checkbutton(f, text="Graver les étiquettes", variable=self.v_labels,
                        command=self.rebuild).grid(row=0, column=0, columnspan=2, sticky="w")
        spin(f, "Puissance (%)", self.v_lab_power, 1, 100, 1, 5)
        spin(f, "Profondeur (%)", self.v_lab_depth, 1, 100, 2, 5)
        self.lbl_info = ttk.Label(side, text="", wraplength=340, foreground=C["muted"]); self.lbl_info.pack(anchor="w", pady=6)
        self.btn_frame = ttk.Button(side, text="Cadrer la grille", command=self.on_frame); self.btn_frame.pack(fill="x")
        self.btn_go = ttk.Button(side, text="Graver la grille", command=self.on_go, style="Accent.TButton")
        self.btn_go.pack(fill="x", pady=(6, 0))
        self.btn_stop = danger_button(side, "Arrêter", self.on_stop)
        self.btn_stop.pack(fill="x", pady=(6, 0))
        self.pb = ttk.Progressbar(side, maximum=100); self.pb.pack(fill="x", pady=(10, 0))
        self.lbl_run = ttk.Label(side, text="", wraplength=340); self.lbl_run.pack(anchor="w")
        f = ttk.LabelFrame(side, text="Meilleure case", padding=6); f.pack(fill="x", pady=(10, 0))
        self.lbl_sel = ttk.Label(f, text="Après la gravure, clique sur la case la plus réussie.",
                                 wraplength=240, foreground=C["muted"]); self.lbl_sel.pack(anchor="w")
        self.btn_apply = ttk.Button(f, text="Appliquer ce réglage", command=self.apply); self.btn_apply.pack(fill="x", pady=(4, 0))
        self.btn_save = ttk.Button(f, text="Enregistrer comme matériau...", command=self.save); self.btn_save.pack(fill="x", pady=(4, 0))
        self.btn_calib = ttk.Button(side, text="Calibrer : noter chaque case...", command=self.open_calibration)
        self.btn_calib.pack(fill="x", pady=(8, 0))
        Tooltip(self.btn_calib, "Après la gravure : pour chaque case, dis si elle est bien gravée, partielle,\n"
                                "ratée ou trop forte, et peins au pinceau les parties non gravées.\n"
                                "L'appli en déduit le réglage conseillé et la repasse du début.")
        self.calib_dlg = None
        self.last_overlap = self.app._overlap()
        self.rebuild()
        finish_dialog(self, 980, 760, side)

    # ---- grille et apercu
    def values(self):
        try:
            v = dict(rows=int(self.v_rows.get()), cols=int(self.v_cols.get()),
                     p_lo=int(self.v_p_lo.get()), p_hi=int(self.v_p_hi.get()),
                     d_lo=int(self.v_d_lo.get()), d_hi=int(self.v_d_hi.get()),
                     cell=float(self.v_cell.get()), gap=float(self.v_gap.get()), passes=int(self.v_passes.get()),
                     lab_p=int(self.v_lab_power.get()), lab_d=int(self.v_lab_depth.get()))
        except (tk.TclError, ValueError):
            return None
        ok = (1 <= v["rows"] <= 6 and 1 <= v["cols"] <= 6 and 1 <= min(v["p_lo"], v["p_hi"]) <= max(v["p_lo"], v["p_hi"]) <= 100
              and 1 <= min(v["d_lo"], v["d_hi"]) <= max(v["d_lo"], v["d_hi"]) <= 100 and 3 <= v["cell"] <= 20
              and 1 <= v["gap"] <= 10 and 1 <= v["passes"] <= 5
              and 1 <= v["lab_p"] <= 100 and 1 <= v["lab_d"] <= 100)
        return v if ok else None

    def rebuild(self):
        if self.running:
            return
        v = self.values()
        self.grid_data = None; self.done_cells = set(); self.selected = None
        if not v:
            self.lbl_info.config(text="Valeurs invalides.", foreground=C["err"]); self.draw(); self.update_buttons(); return
        try:
            self.grid_data = core.make_test_grid(v["rows"], v["cols"], v["p_lo"], v["p_hi"], v["d_lo"], v["d_hi"],
                                                 v["cell"], v["gap"], self.v_labels.get())
        except ValueError as e:
            self.lbl_info.config(text=str(e), foreground=C["err"]); self.draw(); self.update_buttons(); return
        w, h = self.grid_data["size"]
        rate = self.app.cfg.get("rate_bin_px_s", core.DEFAULT_RATE_PX_S)
        n = len(self.grid_data["cells"]) + (1 if self.v_labels.get() else 0)
        if self.v_kind.get() == "Tracés":       # duree des contours : longueur / (K x vitesse)
            k = self.app._rate("rate_path_k")
            cell_s = sum(core.path_length_mm(self.cell_paths(c)) / (k * core.depth_to_speed(c["depth"]))
                         for c in self.grid_data["cells"])
            pts = 0
        else:
            cell_s = 0
            pts = sum((c["box"][2] - c["box"][0]) ** 2 for c in self.grid_data["cells"])
        if self.grid_data["labels"] is not None:
            pts += self.grid_data["labels"].histogram()[0]
        est = (pts / rate + cell_s) * v["passes"] + n * 15  # + ~15 s par gravure (envoi, demarrage, fin)
        self.lbl_info.config(foreground=C["muted"], text=(
            f"Grille de {w / 10:.0f} x {h / 10:.0f} mm, {len(self.grid_data['cells'])} cases "
            f"({n} gravures successives). Durée estimée : ~{core.fmt_duration(est)}."))
        self.draw(); self.update_buttons()

    def cell_paths(self, c):
        """Case en contour : le bord du carre, ferme, prolonge de la repasse du debut."""
        x0, y0, x1, y1 = c["box"]
        return core.overlap_paths([[(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]], self.app._overlap())

    def draw(self):
        self.cv.delete("all")
        if not self.grid_data:
            return
        img = self.grid_data["preview"]
        cw, ch = max(50, self.cv.winfo_width() - 20), max(50, self.cv.winfo_height() - 20)
        w, h = img.size; k = min(cw / w, ch / h)
        disp = img.resize((max(1, int(w * k)), max(1, int(h * k))))
        self._img = ImageTk.PhotoImage(disp)
        cx, cy = self.cv.winfo_width() // 2, self.cv.winfo_height() // 2
        self.cv.create_image(cx, cy, image=self._img)
        ox, oy = cx - disp.size[0] / 2, cy - disp.size[1] / 2
        self._map = (ox, oy, k)
        contour = self.v_kind.get() == "Tracés"
        for i, c in enumerate(self.grid_data["cells"]):
            x0, y0, x1, y1 = [v * k for v in c["box"]]
            if contour:                         # case en contour : carre vide au trait
                self.cv.create_rectangle(ox + x0, oy + y0, ox + x1, oy + y1, fill="white", outline="black", width=2)
            if i in self.done_cells:
                self.cv.create_rectangle(ox + x0, oy + y0, ox + x1, oy + y1, outline="#4caf50", width=2)
            if i == self.selected:
                self.cv.create_rectangle(ox + x0 - 3, oy + y0 - 3, ox + x1 + 3, oy + y1 + 3, outline="#ffb300", width=3)

    def on_click(self, e):
        if not self.grid_data or self.running or not hasattr(self, "_map"):
            return
        ox, oy, k = self._map
        x, y = (e.x - ox) / k, (e.y - oy) / k
        for i, c in enumerate(self.grid_data["cells"]):
            x0, y0, x1, y1 = c["box"]
            if x0 <= x <= x1 and y0 <= y <= y1:
                self.selected = i
                self.lbl_sel.config(text=f"Case choisie : puissance {c['power']} %, profondeur {c['depth']} %, "
                                         f"{int(self.v_passes.get())} passe(s).", foreground=C["ok"])
                self.draw(); self.update_buttons(); return

    def update_buttons(self):
        con = self.app.connected
        ok = bool(self.grid_data) and not self.running
        self.btn_go.config(state="normal" if ok and con and not self.app.engraving else "disabled")
        self.btn_frame.config(state="normal" if ok and con else "disabled")
        self.btn_stop.config(state="normal" if self.running else "disabled")
        sel = self.selected is not None and not self.running
        self.btn_apply.config(state="normal" if sel else "disabled")
        self.btn_save.config(state="normal" if sel else "disabled")
        if hasattr(self, "btn_calib"):
            self.btn_calib.config(state="normal" if ok else "disabled")

    def open_calibration(self):
        if self.calib_dlg is not None and self.calib_dlg.winfo_exists():
            self.calib_dlg.lift(); return
        if self.grid_data:
            self.calib_dlg = CalibrationDialog(self)

    # ---- cadrage et gravure
    def on_frame(self):
        if not self.grid_data:
            return
        if self.previewing:
            self.app.runner.submit(self.app.dev.stop_preview())
            self.previewing = False; self.btn_frame.config(text="Cadrer la grille")
        else:
            w, h = self.grid_data["size"]
            self.app.runner.submit(self.app.dev.start_preview(w, h))
            self.previewing = True; self.btn_frame.config(text="Arrêter le cadrage")

    def on_go(self):
        v = self.values()
        if not v or not self.grid_data:
            return
        n = len(self.grid_data["cells"])
        if not messagebox.askyesno("Grille de test", f"Graver la grille maintenant ?\n\n{n} cases, "
                                   f"puissance {v['p_lo']} à {v['p_hi']} %, profondeur {v['d_lo']} à {v['d_hi']} %.\n"
                                   "Chaque case est une gravure séparée : NE DÉPLACE PAS la pièce "
                                   "avant la fin de la grille.", parent=self):
            return
        if self.previewing:
            self.on_frame()
        lp, ld = v["lab_p"], v["lab_d"]
        self.app.cfg["grid_label_power"], self.app.cfg["grid_label_depth"] = lp, ld
        save_cfg(self.app.cfg)
        jobs = []
        if self.grid_data["labels"] is not None:
            jobs.append((None, "étiquettes", core.build_job(self.grid_data["labels"], lp, v["passes"], 0x40, ld)))
        contour = self.v_kind.get() == "Tracés"
        self.app.cfg["grid_kind"] = self.v_kind.get(); save_cfg(self.app.cfg)
        self.last_overlap = self.app._overlap() if contour else 0.0      # pour la calibration
        for i, c in enumerate(self.grid_data["cells"]):
            if contour:   # bord de la case en traces, place dans le cadre de la grille
                job = core.build_path_job(self.cell_paths(c), c["power"], v["passes"], c["depth"],
                                          frame=self.grid_data["size"])
            else:
                job = core.build_job(core.cell_image(self.grid_data, c), c["power"], v["passes"], 0x40, c["depth"])
            jobs.append((i, f"puissance {c['power']} % / profondeur {c['depth']} %", job))
        self.running = True; self.cancel = False; self.done_cells = set(); self.selected = None
        self.app.grid_running = True; self.app._update_buttons(); self.update_buttons()
        self.app._log(f"Grille de test : {len(jobs)} gravures à la suite")
        self.app.runner.submit(self._run(jobs))

    async def _run(self, jobs):
        dev = self.app.dev; put = self.app.events.put
        for k, (idx, name, job) in enumerate(jobs):
            if self.cancel:
                put(("grid_end", "Grille arrêtée.")); return
            put(("grid_step", (k, len(jobs), idx, name)))
            try:
                ok = await dev.engrave(job)
            except Exception as e:
                put(("grid_end", f"Échec : {e}")); return
            if self.cancel:
                put(("grid_end", "Grille arrêtée.")); return
            if not ok:
                put(("grid_end", f"Le laser n'a pas démarré la gravure « {name} »."))
                return
            done = await dev.wait_done(timeout=1800)
            if self.cancel:
                put(("grid_end", "Grille arrêtée.")); return
            if not done:
                put(("grid_end", f"Délai dépassé sur « {name} »."))
                return
            if idx is not None:
                put(("grid_cell_done", idx))
            if k + 1 < len(jobs):
                await asyncio.sleep(3.0)      # laisser le laser revenir au repos avant le fichier suivant
        put(("grid_end", None))

    def on_step(self, data):
        k, n, idx, name = data
        self.pb["value"] = 100 * k / n
        self.lbl_run.config(text=f"Gravure {k + 1}/{n} : {name}")

    def on_cell_done(self, idx):
        self.done_cells.add(idx); self.draw()

    def on_end(self, err):
        self.running = False; self.app.grid_running = False
        self.pb["value"] = 100 if not err else self.pb["value"]
        self.lbl_run.config(text=err or "Grille terminée. Clique sur la case la plus réussie.",
                            foreground=C["err"] if err else C["ok"])
        self.app._log("Grille de test : " + (err or "terminée"))
        self.app._update_buttons(); self.update_buttons()

    def on_stop(self):
        self.cancel = True
        self.app.runner.submit(self.app.dev.stop_all())
        self.lbl_run.config(text="Arrêt demandé...")

    # ---- resultat
    def chosen(self):
        return self.grid_data["cells"][self.selected] if self.selected is not None else None

    def apply(self):
        c = self.chosen()
        if not c:
            return
        a = self.app
        a._setting_material = True
        a.var_power.set(c["power"]); a.var_depth.set(c["depth"]); a.var_passes.set(int(self.v_passes.get()))
        a.var_material.set(CUSTOM); a._setting_material = False
        a._refresh_info()
        a._log(f"Réglage de la grille appliqué : puissance {c['power']} %, profondeur {c['depth']} %")

    def save(self):
        from tkinter import simpledialog
        c = self.chosen()
        if not c:
            return
        name = simpledialog.askstring("Enregistrer comme matériau", "Nom du matériau (ex. « Papier épais 120 g ») :",
                                      parent=self)
        if not name or not name.strip():
            return
        name = name.strip()
        if name in materials_effective() or name == CUSTOM:
            messagebox.showerror("Matériau", f"« {name} » existe déjà : choisis un autre nom ou modifie-le dans "
                                 "« Gérer les matériaux… ».", parent=self); return
        user = load_materials_user()
        user["custom"][name] = {"power": c["power"], "depth": c["depth"], "passes": int(self.v_passes.get())}
        save_materials_user(user)
        self.app.materials_refresh(); self.app.var_material.set(name); self.app.on_material()
        self.lbl_sel.config(text=f"Enregistré comme matériau « {name} » et sélectionné.", foreground=C["ok"])

    def close(self):
        if self.running and not messagebox.askyesno("Grille de test", "La grille est en cours. Fermer quand même "
                                                    "(la gravure en cours continue, les suivantes sont annulées) ?",
                                                    parent=self):
            return
        self.cancel = True
        if self.previewing:
            self.on_frame()
        self.app.grid_dlg = None
        self.destroy()

class CalibrationDialog(tk.Toplevel):
    """Calibration : l'humain note chaque case de la grille gravee (verdict + pinceau sur les parties
    non gravees), l'appli en deduit le reglage conseille, les rates au hasard et la repasse du debut
    (lp1core.analyze_calibration). Chaque calibration est gardee dans calibrations.json."""
    COLORS = {"bien": "#2e7d32", "partiel": "#ef6c00", "rien": "#9e9e9e", "trop": C["danger"]}

    def __init__(self, grid):
        super().__init__(grid)
        self.grid, self.app = grid, grid.app
        self.data = grid.grid_data
        self.contour = grid.v_kind.get() == "Tracés"
        self.title("Calibration : noter la grille gravée")
        self.transient(grid)
        self.strokes = []                      # [(x, y, rayon)] en points de la grille
        self.result = None
        top = ttk.Frame(self, padding=8); top.pack(fill="both", expand=True)
        top.columnconfigure(0, weight=1); top.rowconfigure(0, weight=1)
        self.cv = tk.Canvas(top, bg=C["canvas"], highlightthickness=0, cursor="crosshair")
        self.cv.grid(row=0, column=0, sticky="nsew")
        self.cv.bind("<Configure>", lambda e: self.draw())
        self.cv.bind("<B1-Motion>", lambda e: self.paint(e, True)); self.cv.bind("<Button-1>", lambda e: self.paint(e, True))
        self.cv.bind("<B3-Motion>", lambda e: self.paint(e, False)); self.cv.bind("<Button-3>", lambda e: self.paint(e, False))
        side = scroll_panel(top)
        ttk.Label(side, wraplength=300, foreground=C["muted"], text=(
            "1. Pour chaque case, choisis son verdict ci-dessous.\n"
            "2. Au pinceau (clic gauche), peins les parties NON gravées ; clic droit pour effacer."
            + ("\n   La flèche verte marque le départ et le sens du tracé." if self.contour else ""))).pack(anchor="w")
        f = ttk.Frame(side); f.pack(fill="x", pady=(6, 0))
        ttk.Label(f, text="Pinceau (mm)").pack(side="left")
        self.v_brush = tk.DoubleVar(value=1.5)
        ttk.Spinbox(f, from_=0.5, to=5, increment=0.5, width=5, textvariable=self.v_brush).pack(side="left", padx=4)
        ttk.Button(f, text="Tout effacer", command=self.clear).pack(side="right")
        # verdicts : une liste par case, disposee comme la grille
        f = ttk.LabelFrame(side, text="Verdict de chaque case", padding=6); f.pack(fill="x", pady=(8, 0))
        rows, cols = len(self.data["powers"]), len(self.data["depths"])
        ttk.Label(f, text="P \\ D").grid(row=0, column=0)
        for c, d in enumerate(self.data["depths"]):
            ttk.Label(f, text=f"{d}").grid(row=0, column=c + 1)
        self.v_verdict = []
        for r, p in enumerate(self.data["powers"]):
            ttk.Label(f, text=f"{p}").grid(row=r + 1, column=0, padx=(0, 4))
            for c in range(cols):
                v = tk.StringVar(value="bien")
                cb = ttk.Combobox(f, textvariable=v, values=core.VERDICTS, state="readonly", width=7)
                cb.grid(row=r + 1, column=c + 1, padx=1, pady=1)
                cb.bind("<<ComboboxSelected>>", lambda e: self.draw())
                self.v_verdict.append(v)
        ttk.Label(f, foreground=C["muted"], wraplength=280, text="trop = traversé ou brûlé ; partiel = une partie "
                  "manque (peins-la)").grid(row=rows + 1, column=0, columnspan=cols + 1, sticky="w", pady=(4, 0))
        f = ttk.Frame(side); f.pack(fill="x", pady=(6, 0))
        ttk.Label(f, text="Repasse utilisée pendant la grille (mm)").pack(side="left")
        self.v_used = tk.DoubleVar(value=grid.last_overlap if self.contour else 0.0)
        ttk.Spinbox(f, from_=0, to=50, increment=1, width=5, textvariable=self.v_used).pack(side="left", padx=4)
        ttk.Button(side, text="Analyser", command=self.analyze, style="Accent.TButton").pack(fill="x", pady=(8, 0))
        self.lbl_res = ttk.Label(side, text="", wraplength=300, justify="left"); self.lbl_res.pack(anchor="w", pady=(6, 0))
        self.btn_apply = ttk.Button(side, text="Appliquer à la fenêtre principale", command=self.apply)
        self.btn_apply.pack(fill="x", pady=(6, 0))
        self.btn_save = ttk.Button(side, text="Enregistrer comme matériau...", command=self.save)
        self.btn_save.pack(fill="x", pady=(4, 0))
        self.btn_regrid = ttk.Button(side, text="Préparer la grille resserrée", command=self.regrid)
        self.btn_regrid.pack(fill="x", pady=(4, 0))
        self.update_buttons()
        finish_dialog(self, 1080, 760, side)

    # ---- dessin et pinceau
    def _paths(self, c):
        x0, y0, x1, y1 = c["box"]
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]

    def draw(self):
        cv = self.cv; cv.delete("all")
        w, h = self.data["size"]
        cw, ch = max(50, cv.winfo_width() - 30), max(50, cv.winfo_height() - 30)
        k = min(cw / w, ch / h); ox = (cv.winfo_width() - w * k) / 2; oy = (cv.winfo_height() - h * k) / 2
        self._map = (ox, oy, k)
        cv.create_rectangle(ox, oy, ox + w * k, oy + h * k, fill="white", outline="")
        for i, c in enumerate(self.data["cells"]):
            x0, y0, x1, y1 = [v * k for v in c["box"]]
            if not self.contour:
                cv.create_rectangle(ox + x0, oy + y0, ox + x1, oy + y1, fill="#bbb", outline="")
        for x, y, r in self.strokes:
            cv.create_oval(ox + (x - r) * k, oy + (y - r) * k, ox + (x + r) * k, oy + (y + r) * k,
                           fill="#ff9800", outline="")
        for i, c in enumerate(self.data["cells"]):
            x0, y0, x1, y1 = [v * k for v in c["box"]]
            col = self.COLORS.get(self.v_verdict[i].get(), "#000")
            cv.create_rectangle(ox + x0, oy + y0, ox + x1, oy + y1, outline=col if not self.contour else "black",
                                width=2)
            cv.create_text(ox + (x0 + x1) / 2, oy + (y0 + y1) / 2, fill=col, font=("Segoe UI", 10, "bold"),
                           text=f"{i + 1}\n{c['power']}/{c['depth']}", justify="center")
            if self.contour:                   # depart et sens du trace
                a = min(20, (x1 - x0) * 0.35)
                cv.create_line(ox + x0, oy + y0 - 6, ox + x0 + a, oy + y0 - 6, fill="#00c853", width=3, arrow="last")
            if self.result and i in self.result["random"]:
                cv.create_text(ox + x1 - 4, oy + y0 + 4, anchor="ne", fill=C["danger"], text="hasard",
                               font=("Segoe UI", 8, "bold"))
            if self.result and self.result.get("cell") == i:
                cv.create_rectangle(ox + x0 - 5, oy + y0 - 5, ox + x1 + 5, oy + y1 + 5, outline="#ffb300", width=3)

    def paint(self, e, add):
        if not hasattr(self, "_map"):
            return
        ox, oy, k = self._map
        x, y = (e.x - ox) / k, (e.y - oy) / k
        try:
            r = max(0.5, float(self.v_brush.get())) * core.POINTS_PER_MM / 2
        except (tk.TclError, ValueError):
            r = 7.5
        if add:
            self.strokes.append((round(x, 1), round(y, 1), r))
            for i, c in enumerate(self.data["cells"]):        # peindre une case = elle est partielle
                x0, y0, x1, y1 = c["box"]
                if x0 - r <= x <= x1 + r and y0 - r <= y <= y1 + r and self.v_verdict[i].get() == "bien":
                    self.v_verdict[i].set("partiel")
        else:
            self.strokes = [s for s in self.strokes if (s[0] - x) ** 2 + (s[1] - y) ** 2 > (r + s[2]) ** 2]
        self.result = None; self.update_buttons(); self.draw()

    def clear(self):
        self.strokes = []; self.result = None; self.update_buttons(); self.draw()

    # ---- analyse
    def cells_input(self):
        out = []
        for i, c in enumerate(self.data["cells"]):
            m = core.miss_stats(self._paths(c), self.strokes) if self.contour else \
                {"start_mm": 0.0, "other_mm": 0.0, "length_mm": 1.0}
            out.append(dict(power=c["power"], depth=c["depth"], verdict=self.v_verdict[i].get(), **m))
        return out

    def analyze(self):
        cells = self.cells_input()
        try:
            used = max(0.0, float(self.v_used.get()))
        except (tk.TclError, ValueError):
            used = 0.0
        self.result = core.analyze_calibration(cells, used if self.contour else 0.0, self.grid.selected)
        if not self.contour:
            self.result["overlap"] = None
            self.result["notes"] = [n for n in self.result["notes"] if "début" not in n.lower()
                                    and "repasse" not in n.lower()]
        self.lbl_res.config(text="\n".join("• " + n for n in self.result["notes"]))
        hist = []
        try:
            with open(CALIB_FILE, encoding="utf-8") as fh:
                hist = json.load(fh)
        except Exception:
            pass
        hist.append({"date": time.strftime("%Y-%m-%d %H:%M"), "type": "tracés" if self.contour else "points",
                     "material": self.app.var_material.get(), "overlap_used": used, "cells": cells,
                     "result": {k: v for k, v in self.result.items() if k != "notes"}, "notes": self.result["notes"]})
        with open(CALIB_FILE, "w", encoding="utf-8") as fh:
            json.dump(hist, fh, indent=1, ensure_ascii=False)
        self.app._log("Calibration : " + " ".join(self.result["notes"]))
        self.update_buttons(); self.draw()

    def update_buttons(self):
        r = self.result
        has = bool(r and r.get("power"))
        self.btn_apply.config(state="normal" if has else "disabled")
        self.btn_save.config(state="normal" if has else "disabled")
        self.btn_regrid.config(state="normal" if r and r.get("new_grid") else "disabled")

    def apply(self):
        r = self.result; a = self.app
        if not r or not r.get("power"):
            return
        a._setting_material = True
        a.var_power.set(r["power"]); a.var_depth.set(r["depth"])
        if r.get("overlap") is not None:
            a.var_overlap.set(r["overlap"])
        a.var_material.set(CUSTOM); a._setting_material = False
        a._refresh_info()
        a._log(f"Calibration appliquée : puissance {r['power']} %, profondeur {r['depth']} %"
               + (f", repasse du début {r['overlap']:g} mm" if r.get("overlap") is not None else ""))

    def save(self):
        from tkinter import simpledialog
        r = self.result
        if not r or not r.get("power"):
            return
        name = simpledialog.askstring("Enregistrer comme matériau", "Nom du matériau (ex. « Papier épais contour ») :",
                                      parent=self)
        if not name or not name.strip():
            return
        name = name.strip()
        if name in materials_effective() or name == CUSTOM:
            messagebox.showerror("Matériau", f"« {name} » existe déjà : choisis un autre nom.", parent=self); return
        user = load_materials_user()
        m = {"power": r["power"], "depth": r["depth"], "passes": int(self.grid.v_passes.get())}
        if r.get("overlap") is not None:
            m["overlap"] = r["overlap"]
        user["custom"][name] = m
        save_materials_user(user)
        self.app.materials_refresh(); self.app.var_material.set(name); self.app.on_material()
        self.lbl_res.config(text=self.lbl_res.cget("text") + f"\n\nEnregistré comme « {name} » et sélectionné.")

    def regrid(self):
        g = self.result and self.result.get("new_grid")
        if not g:
            return
        d = self.grid
        d.v_p_lo.set(g["p_lo"]); d.v_p_hi.set(g["p_hi"]); d.v_d_lo.set(g["d_lo"]); d.v_d_hi.set(g["d_hi"])
        d.v_rows.set(3 if g["p_lo"] != g["p_hi"] else 1); d.v_cols.set(3 if g["d_lo"] != g["d_hi"] else 1)
        d.rebuild(); d.lift()
        self.destroy()


class SeriesDialog(tk.Toplevel):
    """Serie d'images gravees au meme endroit (gabarit) : meme echelle, alignement commun, controle
    du plus petit et du plus grand par cadrage, puis chargement une a une dans la fenetre principale
    (cadrage et gravure habituels). Une image gravee est cochee dans la liste."""
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.files, self.images, self.done, self.layout = [], [], set(), None
        self.title("Série d'images (même endroit, même échelle)")
        self.transient(app)
        self.protocol("WM_DELETE_WINDOW", self.close)
        f = ttk.Frame(self, padding=8); f.pack(fill="both", expand=True)
        self.path = None                       # fichier de la serie (enregistrement automatique)
        row = ttk.Frame(f); row.pack(fill="x", pady=(0, 6))
        ttk.Button(row, text="Ouvrir une série...", command=self.on_open_file).pack(side="left")
        ttk.Button(row, text="Enregistrer la série...", command=self.on_save_as).pack(side="left", padx=6)
        last = app.cfg.get("last_series")
        self.btn_resume = ttk.Button(row, text=f"Reprendre : {os.path.basename(last)}" if last else "Reprendre",
                                     command=lambda: self.open_file(last))
        if last and os.path.exists(last):
            self.btn_resume.pack(side="left")
        self.lbl_path = ttk.Label(row, text="Série non enregistrée", foreground=C["muted"]); self.lbl_path.pack(side="right")
        row = ttk.Frame(f); row.pack(fill="x")
        ttk.Button(row, text="Choisir les images...", command=self.on_choose).pack(side="left")
        ttk.Label(row, text="Hauteur (mm)").pack(side="left", padx=(14, 4))
        self.v_h = tk.StringVar(value=str(app.cfg.get("series_h", 10)))
        e = ttk.Entry(row, textvariable=self.v_h, width=6); e.pack(side="left")
        e.bind("<KeyRelease>", lambda ev: self.recompute())
        ttk.Label(row, text="Alignement").pack(side="left", padx=(14, 4))
        self.v_align = tk.StringVar(value=app.cfg.get("series_align", "centré"))
        for a in core.ALIGNS:
            ttk.Radiobutton(row, text=a, value=a, variable=self.v_align, command=self.recompute).pack(side="left")
        row = ttk.Frame(f); row.pack(fill="x", pady=(4, 0))
        self.v_trim = tk.BooleanVar(value=False)
        ttk.Checkbutton(row, text="Rogner les marges blanches de chaque image", variable=self.v_trim,
                        command=self.recompute).pack(side="left")
        ttk.Label(row, foreground=C["muted"], text="(déconseillé : des dessins de même planche n'auraient "
                  "plus la même échelle)").pack(side="left", padx=4)
        self.tv = ttk.Treeview(f, columns=("img", "w", "h", "ink", "etat"), show="headings", height=10)
        for c, t, w in (("img", "Image", 250), ("w", "Largeur", 80), ("h", "Cadre", 70), ("ink", "Encre (L x H)", 120),
                        ("etat", "État", 190)):
            self.tv.heading(c, text=t); self.tv.column(c, width=w, anchor="w" if c in ("img", "etat") else "center")
        self.color_tags()
        self.tv.pack(fill="both", expand=True, pady=(8, 0))
        self.lbl = ttk.Label(f, text="Choisis les images de la série.", wraplength=720, justify="left")
        self.lbl.pack(anchor="w", pady=(6, 0))
        g = ttk.LabelFrame(f, text="Contrôle sur la pièce (cadrage)", padding=6); g.pack(fill="x", pady=(6, 0))
        self.btn_min = ttk.Button(g, text="Cadrer la plus COURTE", command=lambda: self.frame_one("min"))
        self.btn_max = ttk.Button(g, text="Cadrer la plus LONGUE", command=lambda: self.frame_one("max"))
        self.btn_tall = ttk.Button(g, text="Cadrer la plus HAUTE", command=lambda: self.frame_one("tall"))
        self.btn_env = ttk.Button(g, text="Cadrer l'ENVELOPPE de toute la série", command=self.frame_envelope)
        self.btn_min.grid(row=0, column=0, sticky="ew", padx=(0, 4)); self.btn_max.grid(row=0, column=1, sticky="ew", padx=(0, 4))
        self.btn_tall.grid(row=0, column=2, sticky="ew")
        self.v_ok_min = tk.BooleanVar(value=False); self.v_ok_max = tk.BooleanVar(value=False)
        self.v_ok_tall = tk.BooleanVar(value=False)
        for c, v in enumerate((self.v_ok_min, self.v_ok_max, self.v_ok_tall)):
            ttk.Checkbutton(g, text="Elle tombe bien sur la pièce", variable=v,
                            command=self.update_buttons).grid(row=1, column=c, sticky="w")
        self.btn_env.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        for c in range(3):
            g.columnconfigure(c, weight=1)
        ttk.Label(g, foreground=C["muted"], wraplength=700, text="« Plus haute » = le dessin qui monte ou descend le plus "
                  "(jambage d'un p, d'un y). L'enveloppe est le rectangle que N'IMPORTE QUELLE image de la série peut "
                  "toucher : s'il tient sur la pièce, aucune ne débordera. Si ça déborde : déplace la pièce (ou le "
                  "gabarit) puis recadre, ou réduis la hauteur ci-dessus : toute la série suit.").grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(4, 0))
        row = ttk.Frame(f); row.pack(fill="x", pady=(8, 0))
        self.btn_load = ttk.Button(row, text="Charger l'image choisie", command=self.load_selected)
        self.btn_load.pack(side="left")
        self.btn_next = ttk.Button(row, text="Charger la suivante non gravée", command=self.load_next,
                                   style="Accent.TButton")
        self.btn_next.pack(side="left", padx=6)
        ttk.Label(row, foreground=C["muted"], text="puis cadrage et GRAVER dans la fenêtre principale").pack(side="left")
        self.update_buttons()
        finish_dialog(self, 800, 620)

    def color_tags(self):
        self.tv.tag_configure("min", background=C["row_a"]); self.tv.tag_configure("max", background=C["row_b"])
        self.tv.tag_configure("done", foreground=C["ok"])

    # ---- fichier de serie : liste, gravees, hauteur, alignement, controles, reglages de gravure
    def state(self):
        return {"version": 1, "files": self.files, "done": [self.files[i] for i in sorted(self.done)],
                "height": self.v_h.get(), "align": self.v_align.get(), "trim": bool(self.v_trim.get()),
                "checks": [bool(self.v_ok_min.get()), bool(self.v_ok_max.get()), bool(self.v_ok_tall.get())],
                "ref_settings": getattr(self, "ref_settings", None), "engraving": self.app.series_state()}

    def save(self):
        """Enregistrement automatique (apres chaque gravure, chaque reglage) si la serie a un fichier."""
        if not self.path:
            return
        try:
            with open(self.path, "w", encoding="utf-8") as fh:
                json.dump(self.state(), fh, indent=1, ensure_ascii=False)
            self.lbl_path.config(text=f"Enregistrée : {os.path.basename(self.path)}", foreground=C["ok"])
        except OSError as e:
            self.lbl_path.config(text=f"Enregistrement impossible : {e}", foreground=C["err"])

    def on_save_as(self):
        p = filedialog.asksaveasfilename(parent=self, title="Enregistrer la série", defaultextension=".lp1serie",
                                         filetypes=[("Série de gravure", "*.lp1serie")],
                                         initialfile="ma-serie.lp1serie")
        if p:
            self.path = p; self.save()
            self.app.cfg["last_series"] = p; save_cfg(self.app.cfg)

    def on_open_file(self):
        p = filedialog.askopenfilename(parent=self, title="Ouvrir une série", filetypes=[("Série de gravure", "*.lp1serie")])
        if p:
            self.open_file(p)

    def open_file(self, p):
        try:
            with open(p, encoding="utf-8") as fh:
                s = json.load(fh)
        except Exception as e:
            messagebox.showerror("Série", f"Impossible d'ouvrir la série :\n{e}", parent=self); return
        missing = [f for f in s.get("files", []) if not os.path.exists(f)]
        if missing:
            messagebox.showwarning("Série", "Images introuvables (déplacées ?) :\n" + "\n".join(missing), parent=self)
        self.path = None                       # pas d'enregistrement pendant la restauration
        self.v_h.set(s.get("height", "10")); self.v_align.set(s.get("align", "centré")); self.v_trim.set(s.get("trim", False))
        self.app.apply_series_state(s.get("engraving", {}))
        self.set_files([f for f in s.get("files", []) if os.path.exists(f)])
        self.done = {i for i, f in enumerate(self.files) if f in set(s.get("done", []))}
        self.ref_settings = s.get("ref_settings")
        self.recompute()                       # (remet les controles a zero) puis on restaure les coches
        for v, c in zip((self.v_ok_min, self.v_ok_max, self.v_ok_tall), s.get("checks", [])):
            v.set(c)
        self.path = p
        self.app.cfg["last_series"] = p; save_cfg(self.app.cfg)
        self.lbl_path.config(text=f"Série : {os.path.basename(p)}", foreground=C["ok"])
        self.update_buttons()
        self.app._log(f"Série reprise : {os.path.basename(p)}, {len(self.done)}/{len(self.files)} déjà gravée(s)")

    def on_choose(self):
        paths = filedialog.askopenfilenames(parent=self, title="Images de la série",
            filetypes=[("Images", "*.jpg *.jpeg *.png *.bmp *.gif *.webp *.tif *.tiff"), ("Tous", "*.*")])
        if paths:
            self.set_files(list(paths))

    def set_files(self, paths):
        self.files, self.images, self.done = [], [], set()
        for p in sorted(paths):
            try:
                self.images.append(core.load_image(p)); self.files.append(p)
            except Exception as e:
                messagebox.showerror("Série", f"Impossible d'ouvrir {os.path.basename(p)} :\n{e}", parent=self)
        self.recompute()

    def _height(self):
        try:
            h = float(self.v_h.get().replace(",", "."))
            return h if 0 < h <= core.MAX_MM else None
        except ValueError:
            return None

    def prepared(self, i):
        """Image i telle qu'elle sera gravee : rognee si demande, completee de blanc selon l'alignement."""
        img = core.trim_white(self.images[i]) if self.v_trim.get() else self.images[i]
        it = self.layout["items"][i]
        return core.pad_image(img, it["pad_left"], it["pad_right"])

    def recompute(self):
        self.v_ok_min.set(False); self.v_ok_max.set(False); self.v_ok_tall.set(False)   # controle a refaire
        for r in self.tv.get_children():
            self.tv.delete(r)
        self.layout = None
        h = self._height()
        if not self.images or not h:
            self.lbl.config(text="Choisis les images de la série." if not self.images else "Hauteur invalide.",
                            foreground=C["err"] if self.images else "")
            self.update_buttons(); return
        self.app.cfg["series_h"] = h; self.app.cfg["series_align"] = self.v_align.get(); save_cfg(self.app.cfg)
        imgs = [core.trim_white(im) if self.v_trim.get() else im for im in self.images]
        self.layout = core.series_layout([im.size for im in imgs], h, self.v_align.get(),
                                         ink=[core.ink_box(im) for im in imgs])
        L = self.layout
        for i, (p, it) in enumerate(zip(self.files, L["items"])):
            tags = []
            if i == L["min_i"]:
                tags.append("min")
            if i == L["max_i"]:
                tags.append("max")
            if i in self.done:
                tags.append("done")
            etat = ("gravée" if i in self.done else "") + (" · plus courte" if i == L["min_i"] else "") \
                + (" · plus longue" if i == L["max_i"] else "") + (" · plus haute" if i == L["tall_i"] else "")
            b = it.get("ink_mm")
            ink = f"{b[2] - b[0]:.1f} x {b[3] - b[1]:.1f} mm" if b else "vide"
            self.tv.insert("", "end", iid=str(i), values=(os.path.basename(p), f"{it['w_mm']:.1f} mm",
                                                         f"{it['h_mm']:.1f} mm", ink, etat.strip(" ·")), tags=tags)
        heights = {im.size[1] for im in imgs}
        warn = ""
        if L["max_mm"] > core.MAX_MM:
            warn = f"\nATTENTION : la plus grande fait {L['max_mm']:.1f} mm, au-delà des 100 mm du laser : réduis la hauteur."
        elif len(heights) > 1:
            warn = ("\nAttention : les images n'ont pas toutes la même hauteur en pixels : à la même hauteur en mm, "
                    "leurs dessins n'auront pas exactement la même échelle.")
        e = L["envelope"]
        env = (f" Encre de toute la série (enveloppe) : {e[2] - e[0]:.1f} x {e[3] - e[1]:.1f} mm." if e else "")
        self.lbl.config(foreground=C["err"] if warn.startswith("\nATTENTION") else "", text=(
            f"{len(self.files)} images. Plus courte : {os.path.basename(self.files[L['min_i']])} "
            f"({L['items'][L['min_i']]['w_mm']:.1f} mm). Plus longue : {os.path.basename(self.files[L['max_i']])} "
            f"({L['max_mm']:.1f} mm). Plus haute : {os.path.basename(self.files[L['tall_i']])}. Cadre commun : "
            f"{L['max_mm']:.1f} x {h:g} mm, alignement {self.v_align.get()}.{env}" + warn))
        self.update_buttons()

    def update_buttons(self):
        ok = self.layout is not None and self.layout["max_mm"] <= core.MAX_MM
        con = self.app.connected
        for b in (self.btn_min, self.btn_max, self.btn_tall, self.btn_env):
            b.config(state="normal" if ok and con else "disabled")
        checked = self.v_ok_min.get() and self.v_ok_max.get() and self.v_ok_tall.get()
        self.btn_load.config(state="normal" if ok and checked and self.tv.selection() else "disabled")
        self.btn_next.config(state="normal" if ok and checked and len(self.done) < len(self.files) else "disabled")
        if ok and not hasattr(self, "_sel_bound"):
            self.tv.bind("<<TreeviewSelect>>", lambda e: self.update_buttons()); self._sel_bound = True
        self.save()                            # enregistrement automatique (si la serie a un fichier)

    def _load(self, i):
        self.app.load_prepared(self.prepared(i), os.path.basename(self.files[i]), self._height(),
                               self.v_trim.get(), index=i)

    def frame_one(self, which):
        i = self.layout[{"min": "min_i", "max": "max_i", "tall": "tall_i"}[which]]
        self._load(i)
        if not self.app.previewing:
            self.app.on_preview()
        self.app._log(f"Série : cadrage de la plus {dict(min='courte', max='longue', tall='haute')[which]} "
                      f"({os.path.basename(self.files[i])})")

    def frame_envelope(self):
        """Rectangle que n'importe quelle image de la serie peut toucher, en cadrage continu."""
        e = self.layout and self.layout.get("envelope")
        if not e:
            return
        a = self.app
        if a.previewing:
            a.on_preview()                     # arrete le cadrage en cours
        paths, frame = core.envelope_preview_paths(e)
        pv, dur = core.contour_preview_job(paths, frame=frame)
        a.runner.submit(a.dev.start_path_preview(pv, interval=dur * 0.95))
        a.previewing = True; a.btn_preview.config(text="Cadrage : arrêter")
        a._log(f"Série : cadrage de l'enveloppe ({e[2] - e[0]:.1f} x {e[3] - e[1]:.1f} mm) ; "
               "« Cadrage : arrêter » dans la fenêtre principale pour finir")

    def load_selected(self):
        sel = self.tv.selection()
        if sel:
            self._load(int(sel[0]))

    def load_next(self):
        for i in range(len(self.files)):
            if i not in self.done:
                self.tv.selection_set(str(i)); self._load(i); return

    def mark_done(self, i):
        self.done.add(i)
        if getattr(self, "ref_settings", None) is None:     # 1re image gravee : reglages de reference
            self.ref_settings = self.app.series_settings()
        if self.tv.exists(str(i)):
            vals = list(self.tv.item(str(i), "values")); vals[4] = ("gravée · " + vals[4]).strip(" ·")
            self.tv.item(str(i), values=vals, tags=list(self.tv.item(str(i), "tags")) + ["done"])
        self.app._log(f"Série : {os.path.basename(self.files[i])} gravée ({len(self.done)}/{len(self.files)})")
        self.update_buttons()                  # (enregistre la serie)
        if self.path:
            self.app._log(f"Série enregistrée dans {os.path.basename(self.path)}")

    def close(self):
        if self.path:
            self.save()
        elif self.done and messagebox.askyesno("Série", "Cette série n'est pas enregistrée. L'enregistrer pour "
                                                        "pouvoir la reprendre plus tard ?", parent=self):
            self.on_save_as()
        self.app.series_dlg = None; self.app.series_current = None
        self.destroy()


class CorrectionDialog(tk.Toplevel):
    """Correction des rates (style Contour) : l'utilisateur peint les morceaux rates, voit le point
    lumineux les suivre (apercu continu), les grave en allers-retours a la MEME place, dit si c'est
    corrige ; on recommence au besoin. Chaque session est gardee (corrections.json) et sert au
    conseil de reglage (lp1core.correction_advice)."""
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.paths = app.paths
        self.size = app.rendered.size
        j = app.job if app.job and app.job.get("mode") == 0x30 else None
        self.base = {"power": j["power"] if j else int(app.var_power.get()),
                     "depth": j["depth"] if j else int(app.var_depth.get())}
        self.material = app.var_material.get()
        self.strokes = []; self.pieces = []; self.burn = []; self.passes = []
        self.previewing = False; self.running = False
        self.missed_first = None               # longueur ratee signalee au premier pinceau (pour l'historique)
        self.title("Correction des ratés")
        self.transient(app)
        self.protocol("WM_DELETE_WINDOW", self.close)
        top = ttk.Frame(self, padding=8); top.pack(fill="both", expand=True)
        top.columnconfigure(0, weight=1); top.rowconfigure(0, weight=1)
        self.cv = tk.Canvas(top, bg=C["canvas"], highlightthickness=0, cursor="crosshair")
        self.cv.grid(row=0, column=0, sticky="nsew")
        self.cv.bind("<Configure>", lambda e: self.draw())
        self.cv.bind("<B1-Motion>", lambda e: self.paint(e, True)); self.cv.bind("<Button-1>", lambda e: self.paint(e, True))
        self.cv.bind("<B3-Motion>", lambda e: self.paint(e, False)); self.cv.bind("<Button-3>", lambda e: self.paint(e, False))
        side = scroll_panel(top)
        ttk.Label(side, wraplength=300, foreground=C["muted"], text=(
            "1. Peins (clic gauche) les morceaux que le laser a ratés ; clic droit pour effacer.\n"
            "2. « Aperçu » : le point lumineux repasse sur ces morceaux. Vérifie sur la pièce.\n"
            "3. « Graver la correction » : seulement ces morceaux, à la même place.\n"
            "NE DÉPLACE PAS la pièce depuis la gravure.")).pack(anchor="w")
        f = ttk.Frame(side); f.pack(fill="x", pady=(6, 0))
        ttk.Label(f, text="Pinceau (mm)").pack(side="left")
        self.v_brush = tk.DoubleVar(value=1.5)
        ttk.Spinbox(f, from_=0.5, to=5, increment=0.5, width=5, textvariable=self.v_brush).pack(side="left", padx=4)
        ttk.Button(f, text="Tout effacer", command=self.clear).pack(side="right")
        self.lbl_pieces = ttk.Label(side, text="", foreground=C["muted"]); self.lbl_pieces.pack(anchor="w", pady=(4, 0))
        f = ttk.LabelFrame(side, text="Réglage de la passe corrective", padding=6); f.pack(fill="x", pady=(8, 0))
        self.v_power = tk.IntVar(value=self.base["power"]); self.v_depth = tk.IntVar(value=self.base["depth"])
        self.v_extra = tk.DoubleVar(value=app._overlap() or core.DEFAULT_OVERLAP_MM)
        for r, (lab, var, lo, hi) in enumerate((("Puissance (%)", self.v_power, 1, 100),
                                                ("Profondeur (%)", self.v_depth, 1, 100),
                                                ("Élan (mm)", self.v_extra, 0, 50))):
            ttk.Label(f, text=lab).grid(row=r, column=0, sticky="w", pady=1)
            ttk.Spinbox(f, from_=lo, to=hi, width=6, textvariable=var).grid(row=r, column=1, sticky="w")
        ttk.Label(f, foreground=C["muted"], wraplength=270, text=f"Gravure d'origine : {self.base['power']} % / "
                  f"{self.base['depth']} %. Le laser prend son élan sur le trait déjà gravé avant chaque "
                  f"morceau (il rate le début), puis passe UNE fois sur le morceau. Si presque toute "
                  f"une boucle est peinte, il la regrave entière d'un seul trait.").grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self.btn_preview = ttk.Button(side, text="Aperçu : démarrer", command=self.on_preview)
        self.btn_preview.pack(fill="x", pady=(8, 0))
        self.btn_go = ttk.Button(side, text="Graver la correction", command=self.on_go, style="Accent.TButton")
        self.btn_go.pack(fill="x", pady=(4, 0))
        self.btn_stop = danger_button(side, "Arrêter", self.on_stop)
        self.btn_stop.pack(fill="x", pady=(4, 0))
        self.lbl_run = ttk.Label(side, text="", wraplength=300); self.lbl_run.pack(anchor="w", pady=(4, 0))
        f = ttk.LabelFrame(side, text="Résultat de la passe", padding=6); f.pack(fill="x", pady=(8, 0))
        row = ttk.Frame(f); row.pack(fill="x")
        self.btn_ok = ttk.Button(row, text="Corrigé", command=lambda: self.verdict("corrige"))
        self.btn_part = ttk.Button(row, text="En partie", command=lambda: self.verdict("partiel"))
        self.btn_no = ttk.Button(row, text="Pas du tout", command=lambda: self.verdict("rien"))
        for b in (self.btn_ok, self.btn_part, self.btn_no):
            b.pack(side="left", expand=True, fill="x", padx=1)
        self.lbl_verdict = ttk.Label(f, text="", wraplength=290, foreground=C["muted"]); self.lbl_verdict.pack(anchor="w", pady=(4, 0))
        f = ttk.LabelFrame(side, text="Conseil pour les prochaines gravures", padding=6); f.pack(fill="x", pady=(8, 0))
        self.lbl_advice = ttk.Label(f, text="", wraplength=290); self.lbl_advice.pack(anchor="w")
        self.btn_advice = ttk.Button(f, text="Appliquer ce conseil", command=self.apply_advice)
        self.btn_advice.pack(fill="x", pady=(4, 0))
        self.advice = None; self.awaiting = False
        self.refresh_advice(); self.update_buttons()
        finish_dialog(self, 1120, 760, side)

    # ---- historique et conseil
    @staticmethod
    def load_history():
        try:
            with open(CORR_FILE, encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            return []

    def refresh_advice(self):
        hist = self.load_history()
        if self.passes:
            hist = hist + [self.session()]
        txt, self.advice = core.correction_advice(hist, self.material)
        self.lbl_advice.config(text=f"Matériau « {self.material} » : {txt}")

    def session(self):
        return {"date": time.strftime("%Y-%m-%d %H:%M"), "material": self.material,
                "power": self.base["power"], "depth": self.base["depth"],
                "length_mm": round(core.path_length_mm(self.paths), 1),
                "missed_mm": self.missed_first or 0.0, "passes": self.passes}

    def apply_advice(self):
        if not self.advice:
            return
        a = self.app
        a._setting_material = True
        a.var_power.set(self.advice["power"]); a.var_depth.set(self.advice["depth"])
        a.var_material.set(CUSTOM); a._setting_material = False; a._refresh_info()
        a._log(f"Conseil appliqué : puissance {self.advice['power']} %, profondeur {self.advice['depth']} %")

    # ---- dessin et pinceau
    def draw(self):
        cv = self.cv; cv.delete("all")
        w, h = self.size
        cw, ch = max(50, cv.winfo_width() - 30), max(50, cv.winfo_height() - 30)
        k = min(cw / w, ch / h); ox = (cv.winfo_width() - w * k) / 2; oy = (cv.winfo_height() - h * k) / 2
        self._map = (ox, oy, k)
        cv.create_rectangle(ox, oy, ox + w * k, oy + h * k, fill="white", outline="")
        for x, y, r in self.strokes:
            cv.create_oval(ox + (x - r) * k, oy + (y - r) * k, ox + (x + r) * k, oy + (y + r) * k,
                           fill="#ffe0b2", outline="")
        for p in self.paths:
            cv.create_line(*[v for x, y in p for v in (ox + x * k, oy + y * k)], fill="#000", width=1)
        for p in self.pieces:
            cv.create_line(*[v for x, y in p for v in (ox + x * k, oy + y * k)], fill="#ef6c00", width=4)

    def paint(self, e, add):
        if self.running or not hasattr(self, "_map"):
            return
        ox, oy, k = self._map
        x, y = (e.x - ox) / k, (e.y - oy) / k
        try:
            r = max(0.5, float(self.v_brush.get())) * core.POINTS_PER_MM / 2
        except (tk.TclError, ValueError):
            r = 7.5
        if add:
            self.strokes.append((round(x, 1), round(y, 1), r))
        else:
            self.strokes = [s for s in self.strokes if (s[0] - x) ** 2 + (s[1] - y) ** 2 > (r + s[2]) ** 2]
        self.update_pieces()

    def clear(self):
        self.strokes = []; self.update_pieces()

    def _lead(self):
        try:
            return max(0.0, float(self.v_extra.get()))
        except (tk.TclError, ValueError):
            return core.DEFAULT_OVERLAP_MM

    def update_pieces(self):
        self.pieces, self.burn = core.correction_paths(self.paths, self.strokes, self._lead())
        L = core.path_length_mm(self.pieces)
        self.lbl_pieces.config(text=f"{len(self.pieces)} morceau(x) à corriger, {L:.1f} mm de tracé"
                               if self.pieces else "Aucun morceau peint.")
        if self.previewing:                    # le pinceau a change : l'apercu ne correspond plus
            self.on_preview()
        self.update_buttons(); self.draw()

    def update_buttons(self):
        con = self.app.connected
        has = bool(self.pieces) and not self.running
        self.btn_preview.config(state="normal" if has and con else "disabled")
        self.btn_go.config(state="normal" if has and con and not self.awaiting else "disabled")
        self.btn_stop.config(state="normal" if self.running else "disabled")
        for b in (self.btn_ok, self.btn_part, self.btn_no):
            b.config(state="normal" if self.awaiting else "disabled")
        self.btn_advice.config(state="normal" if self.advice else "disabled")

    # ---- apercu et gravure
    def _values(self):
        try:
            p, d = int(self.v_power.get()), int(self.v_depth.get())
            x = max(0.0, float(self.v_extra.get()))
        except (tk.TclError, ValueError):
            return None
        return (p, d, x) if 1 <= p <= 100 and 1 <= d <= 100 else None

    def on_preview(self):
        dev = self.app.dev
        if self.previewing:
            self.app.runner.submit(dev.stop_preview())
            self.previewing = False; self.btn_preview.config(text="Aperçu : démarrer"); return
        if not self.pieces:
            return
        pv, dur = core.contour_preview_job(self.pieces, frame=self.size)
        self.app.runner.submit(dev.start_path_preview(pv, interval=dur * 0.95))
        self.previewing = True; self.btn_preview.config(text="Aperçu : arrêter")
        self.app._log(f"Correction : aperçu de {len(self.pieces)} morceau(x)")

    def on_go(self):
        v = self._values()
        if not v or not self.pieces:
            return
        p, d, x = v
        L = core.path_length_mm(self.pieces)
        if not messagebox.askyesno("Correction des ratés", f"Graver {len(self.pieces)} morceau(x) ({L:.1f} mm) "
                                   f"à {p} % / {d} %, avec {x:g} mm d'élan sur le trait déjà gravé ?\n\n"
                                   "NE DÉPLACE PAS la pièce.", parent=self):
            return
        if self.previewing:
            self.on_preview()
        if self.missed_first is None:
            self.missed_first = round(L, 1)
        _, self.burn = core.correction_paths(self.paths, self.strokes, x)
        job = core.build_path_job(self.burn, p, 1, d, frame=self.size)
        self.current = {"power": p, "depth": d, "extra": x, "length_mm": round(L, 1)}
        self.running = True; self.app.grid_running = True; self.app._update_buttons(); self.update_buttons()
        self.lbl_run.config(text="Passe corrective en cours...", foreground="")
        self.app._log(f"Correction : {len(self.pieces)} morceau(x), {L:.1f} mm, {p} % / {d} %, fichier {job['name'].hex().upper()}")
        dev = self.app.dev
        async def run():
            if not await dev.engrave(job):
                return "échec"
            return "terminée" if await dev.wait_done(timeout=1800) else "arrêtée"
        fut = self.app.runner.submit(run())
        def done(f):
            try:
                res = f.result()
            except Exception as e:
                res = f"échec ({e})"
            self.app.events.put(("corr_done", res))
        fut.add_done_callback(done)

    def on_stop(self):
        self.app.runner.submit(self.app.dev.stop_all())
        self.lbl_run.config(text="Arrêt demandé...")

    def on_pass_done(self, res):
        self.running = False
        if res == "terminée":
            self.awaiting = True
            self.lbl_run.config(text="Passe terminée. Regarde la pièce et dis si c'est corrigé.", foreground=C["ok"])
        else:
            self.lbl_run.config(text=f"Passe {res}.", foreground=C["err"])
        self.update_buttons()

    def verdict(self, res):
        if not self.awaiting:
            return
        self.awaiting = False
        self.passes.append(dict(self.current, result=res))
        if res == "corrige":
            self.lbl_verdict.config(text="Corrigé. Tu peux fermer, ou peindre d'autres ratés.", foreground=C["ok"])
            self.strokes = []
        elif res == "partiel":
            self.lbl_verdict.config(foreground=C["warn"], text="En partie : efface (clic droit) les morceaux "
                                    "maintenant gravés, garde le reste, regarde l'aperçu, puis regrave.")
        else:
            p, d = int(self.v_power.get()), int(self.v_depth.get())
            if d < 90:                         # un cran de plus : la tete ralentit (au-dela de 90 : l'appli avertit)
                self.v_depth.set(min(90, d + 5))
            else:
                self.v_power.set(min(100, p + 5))
            self.lbl_verdict.config(foreground=C["err"], text=f"Pas du tout : un cran de plus est proposé "
                                    f"({int(self.v_power.get())} % / {int(self.v_depth.get())} %). Regrave.")
        self.app._log(f"Correction : passe {self.current['power']} % / {self.current['depth']} % -> {res}")
        self.update_pieces(); self.refresh_advice(); self.update_buttons()

    def close(self):
        if self.running and not messagebox.askyesno("Correction des ratés", "Une passe est en cours. Fermer quand "
                                                    "même (la gravure continue) ?", parent=self):
            return
        if self.previewing:
            self.on_preview()
        if self.passes:                        # garde la session pour les conseils futurs
            hist = self.load_history(); hist.append(self.session())
            with open(CORR_FILE, "w", encoding="utf-8") as fh:
                json.dump(hist, fh, indent=1, ensure_ascii=False)
        self.app.corr_dlg = None
        self.destroy()


class MaterialsDialog(tk.Toplevel):
    """Bibliotheque des materiaux : modifier les valeurs LaserPecker (retour au defaut possible),
    ajouter / supprimer des materiaux personnels."""
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Matériaux")
        self.transient(app); self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self.close)
        top = ttk.Frame(self, padding=10); top.pack(fill="both", expand=True)
        ttk.Label(top, text="Choisis un matériau pour voir ou modifier ses valeurs. Les valeurs « LaserPecker » "
                            "viennent de l'appli officielle ; tu peux les adapter puis y revenir à tout moment.",
                  wraplength=630, foreground=C["muted"]).pack(anchor="w")
        cols = ("nom", "p", "d", "pa", "o")
        self.tree = ttk.Treeview(top, columns=cols, show="headings", height=11, selectmode="browse")
        for c, t, w in zip(cols, ("Matériau", "Puissance %", "Profondeur %", "Passes", "Origine"),
                           (220, 90, 100, 70, 110)):
            self.tree.heading(c, text=t); self.tree.column(c, width=w, anchor="w" if c == "nom" else "center")
        self.color_tags()
        self.tree.pack(fill="both", expand=True, pady=6)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.on_select())

        form = ttk.Frame(top); form.pack(fill="x")
        self.v_name = tk.StringVar(); self.v_p = tk.IntVar(value=100); self.v_d = tk.IntVar(value=70)
        self.v_pa = tk.IntVar(value=1)
        ttk.Label(form, text="Nom").grid(row=0, column=0, sticky="w")
        self.e_name = ttk.Entry(form, textvariable=self.v_name, width=26); self.e_name.grid(row=0, column=1, sticky="w")
        ttk.Label(form, text="Puissance %").grid(row=0, column=2, padx=(10, 0))
        ttk.Spinbox(form, from_=1, to=100, width=5, textvariable=self.v_p).grid(row=0, column=3)
        ttk.Label(form, text="Profondeur %").grid(row=0, column=4, padx=(10, 0))
        ttk.Spinbox(form, from_=1, to=100, width=5, textvariable=self.v_d).grid(row=0, column=5)
        ttk.Label(form, text="Passes").grid(row=0, column=6, padx=(10, 0))
        ttk.Spinbox(form, from_=1, to=10, width=4, textvariable=self.v_pa).grid(row=0, column=7)

        btns = ttk.Frame(top); btns.pack(fill="x", pady=(8, 0))
        ttk.Button(btns, text="Enregistrer les valeurs", command=self.save).pack(side="left")
        self.btn_reset = ttk.Button(btns, text="Remettre les valeurs LaserPecker", command=self.reset)
        self.btn_reset.pack(side="left", padx=6)
        ttk.Button(btns, text="Ajouter comme nouveau matériau", command=self.add).pack(side="left")
        self.btn_del = ttk.Button(btns, text="Supprimer", command=self.delete)
        self.btn_del.pack(side="left", padx=6)
        ttk.Button(btns, text="Fermer", command=self.close).pack(side="right")
        self.lbl = ttk.Label(top, text="", foreground=C["ok"]); self.lbl.pack(anchor="w", pady=(6, 0))
        self.fill()
        finish_dialog(self, 700, 480)

    def color_tags(self):
        self.tree.tag_configure("modifié", foreground=C["warn"]); self.tree.tag_configure("perso", foreground=C["link"])

    def fill(self, select=None):
        self.tree.delete(*self.tree.get_children())
        for name, v in materials_effective().items():
            iid = self.tree.insert("", "end", iid=name, values=(name, v["power"], v["depth"], v["passes"], v["origin"]),
                                   tags=(v["origin"],))
            if name == select:
                self.tree.selection_set(iid); self.tree.see(iid)
        self.on_select()

    def selected(self):
        s = self.tree.selection()
        return s[0] if s else None

    def on_select(self):
        name = self.selected()
        origin = None
        if name:
            v = materials_effective()[name]; origin = v["origin"]
            self.v_name.set(name); self.v_p.set(v["power"]); self.v_d.set(v["depth"]); self.v_pa.set(v["passes"])
        self.btn_reset.config(state="normal" if origin == "modifié" else "disabled")
        self.btn_del.config(state="normal" if origin == "perso" else "disabled")

    def _values(self):
        try:
            p, d, pa = int(self.v_p.get()), int(self.v_d.get()), int(self.v_pa.get())
        except (tk.TclError, ValueError):
            messagebox.showerror("Matériaux", "Valeurs invalides.", parent=self); return None
        if not (1 <= p <= 100 and 1 <= d <= 100 and 1 <= pa <= 10):
            messagebox.showerror("Matériaux", "Puissance et profondeur : 1 à 100. Passes : 1 à 10.", parent=self)
            return None
        return {"power": p, "depth": d, "passes": pa}

    def save(self):
        name = self.selected(); vals = self._values()
        if not name or not vals:
            return
        user = load_materials_user()
        if name in core.MATERIALS:
            p, d = core.MATERIALS[name]
            if (vals["power"], vals["depth"], vals["passes"]) == (p, d, 1):
                user["overrides"].pop(name, None)
            else:
                user["overrides"][name] = vals
        else:
            user["custom"][name] = vals
        save_materials_user(user); self.fill(select=name)
        self.lbl.config(text=f"« {name} » enregistré.")

    def reset(self):
        name = self.selected()
        if not name or name not in core.MATERIALS:
            return
        user = load_materials_user(); user["overrides"].pop(name, None); save_materials_user(user)
        self.fill(select=name)
        self.lbl.config(text=f"« {name} » : valeurs LaserPecker rétablies.")

    def add(self):
        name = self.v_name.get().strip(); vals = self._values()
        if not name or not vals:
            if not name:
                messagebox.showerror("Matériaux", "Donne un nom au nouveau matériau.", parent=self)
            return
        if name in materials_effective() or name == CUSTOM:
            messagebox.showerror("Matériaux", f"« {name} » existe déjà : sélectionne-le pour le modifier.",
                                 parent=self); return
        user = load_materials_user(); user["custom"][name] = vals; save_materials_user(user)
        self.fill(select=name)
        self.lbl.config(text=f"Nouveau matériau « {name} » ajouté.")

    def delete(self):
        name = self.selected()
        user = load_materials_user()
        if name in user["custom"] and messagebox.askyesno("Matériaux", f"Supprimer « {name} » ?", parent=self):
            del user["custom"][name]; save_materials_user(user); self.fill()
            self.lbl.config(text=f"« {name} » supprimé.")

    def close(self):
        self.app.materials_refresh()
        if self.app.var_material.get() in self.app.materials:
            self.app.on_material()
        self.grab_release(); self.destroy()

class DevicePicker(tk.Toplevel):
    """Fenetre de choix du laser : recherche Bluetooth, liste, verification de compatibilite."""
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Choisir le laser")
        self.transient(app); self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        top = ttk.Frame(self, padding=10); top.pack(fill="both", expand=True)
        self.lbl = ttk.Label(top, text="Recherche des appareils Bluetooth...")
        self.lbl.pack(anchor="w")
        cols = ("nom", "adresse", "signal", "type")
        self.tree = ttk.Treeview(top, columns=cols, show="headings", height=10, selectmode="browse")
        for c, t, wd in zip(cols, ("Appareil", "Adresse", "Signal", "Type"), (200, 150, 70, 150)):
            self.tree.heading(c, text=t); self.tree.column(c, width=wd)
        self.color_tags()
        self.tree.pack(fill="both", expand=True, pady=6)
        self.tree.bind("<Double-1>", lambda e: self.on_choose())
        btns = ttk.Frame(top); btns.pack(fill="x")
        self.btn_scan = ttk.Button(btns, text="Tout lister (8 s)", command=lambda: self.scan(full=True))
        self.btn_scan.pack(side="left")
        ttk.Button(btns, text="Annuler", command=self.on_close).pack(side="right")
        self.btn_ok = ttk.Button(btns, text="Connecter", command=self.on_choose, style="Accent.TButton")
        self.btn_ok.pack(side="right", padx=6)
        finish_dialog(self, 640, 400)
        self.scan()

    def color_tags(self):
        self.tree.tag_configure("lp", background=C["row_a"], font=("Segoe UI", 10, "bold"))

    def scan(self, full=False):
        """full=False : s'arrete des qu'un LaserPecker est vu ; full=True : ecoute 8 s (tout lister)."""
        self.btn_scan.config(state="disabled"); self.btn_ok.config(state="disabled")
        self.lbl.config(text="Recherche des appareils Bluetooth...", foreground="")
        self.tree.delete(*self.tree.get_children())
        self.rows = {}; self.n_lp = 0; self.auto_done = False; self.auto_target = None
        fut = self.app.runner.submit(LP1Device.scan_stream(
            lambda item: self.app.events.put(("scan_item", item)), timeout=8.0, stop_on_laser=not full))
        def done(f):
            try:
                self.app.events.put(("scan_end", f.result()))
            except Exception as e:
                self.app.events.put(("scan_error", str(e)))
        fut.add_done_callback(done)

    def add(self, d):
        """Un appareil vient d'etre capte : on l'affiche tout de suite."""
        vals = (d["name"], d["address"], d["rssi"], "LaserPecker" if d["likely"] else "")
        tags = ("lp",) if d["likely"] else ()
        if d["address"] in self.rows:
            self.tree.item(self.rows[d["address"]], values=vals, tags=tags)
        else:
            iid = self.tree.insert("", 0 if d["likely"] else "end", values=vals, tags=tags)
            self.rows[d["address"]] = iid
        if d["likely"]:
            self.n_lp += 1
            iid = self.rows[d["address"]]
            self.tree.selection_set(iid); self.tree.see(iid)
            if d["address"] == self.app.cfg.get("address"):
                self.auto_target = d     # connexion auto des que la recherche est arretee

    def finish(self, seconds):
        self.btn_scan.config(state="normal")
        target = getattr(self, "auto_target", None)
        if target and not self.auto_done:
            # laser deja utilise la derniere fois : connexion directe, sans clic
            self.auto_done = True; self.auto_target = None
            self.lbl.config(text=f"{target['name']} retrouvé en {seconds:.1f} s : connexion automatique...")
            self.tree.selection_set(self.rows[target["address"]])
            self.on_choose()
            return
        if self.n_lp:
            self.btn_ok.config(state="normal")
            self.lbl.config(text=f"LaserPecker trouvé en {seconds:.1f} s. Vérifie la sélection puis « Connecter ».",
                            foreground="")
        else:
            self.lbl.config(foreground=C["err"], text="Aucun LaserPecker visible en 8 s. Est-il allumé ? "
                            "Est-il connecté à un autre appareil (tablette, autre programme) ?")

    def on_choose(self):
        sel = self.tree.selection()
        if not sel:
            return
        name, address = self.tree.item(sel[0], "values")[:2]
        self.btn_ok.config(state="disabled"); self.btn_scan.config(state="disabled")
        self.lbl.config(text=f"Connexion à {name} et vérification de compatibilité...", foreground="")
        self.app.connect_to(address)

    def on_connected(self):
        self.grab_release(); self.destroy()

    def on_failed(self, msg):
        self.lbl.config(text=msg, foreground=C["err"])
        self.btn_ok.config(state="normal"); self.btn_scan.config(state="normal")

    def on_close(self):
        self.app.picker = None
        self.grab_release(); self.destroy()

def enable_dpi_awareness():
    """Texte net sur un ecran agrandi (125 %, 150 %...) : sans cela, Windows etire la fenetre et
    tout parait flou. Les polices etant en points, Tk les met a la bonne taille."""
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass

def main():
    enable_dpi_awareness()
    app = App()
    app.mainloop()

if __name__ == "__main__":
    main()
