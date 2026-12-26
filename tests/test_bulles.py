"""Verifie que les bulles d'aide restent dans la zone visible de l'ecran (bords droit et bas)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import tkinter as tk
import app as A

root = tk.Tk()
left, top, right, bottom = A.monitor_workarea(10, 10, root)
print(f"zone utile de l'ecran : {left},{top} -> {right},{bottom}")
ok = True
for nom, (gx, gy) in {"bord droit": (right - 60, top + 200), "coin bas droit": (right - 60, bottom - 40),
                      "milieu": ((left + right) // 2, (top + bottom) // 2)}.items():
    root.geometry(f"50x30+{gx}+{gy}"); root.update()
    lab = tk.Label(root, text="?"); lab.pack(); root.update()
    t = A.Tooltip(lab, A.HINTS["depth"]); t._show(); root.update()
    x, y = t.tip.winfo_rootx(), t.tip.winfo_rooty()
    w, h = t.tip.winfo_width(), t.tip.winfo_height()
    dedans = x >= left and y >= top and x + w <= right and y + h <= bottom
    ok = ok and dedans
    print(f"{nom:15} bulle {w}x{h} en ({x},{y})  {'ENTIEREMENT VISIBLE' if dedans else 'DEPASSE'}")
    t._hide(); lab.destroy()
root.destroy()
print("OK" if ok else "ECHEC")
