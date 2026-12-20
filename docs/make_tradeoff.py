"""docs/tradeoff.png: accepted share against wrong share on held-out set 3, from numbers.json."""
import json, os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
c = json.load(open(os.path.join(ROOT, "numbers.json")))["sets"]["heldout3"]["curve"]
fig, ax = plt.subplots(figsize=(7.2, 3.4), dpi=200)
for key, name, col in (("patram", "Patram 1.5 + its own confidence", "#c2700f"), ("kul", "Kul: + the sheet's sums", "#1f7a4d")):
    pts = sorted(c[key], key=lambda p: p["accepted_share"])
    x = [100 * p["accepted_share"] for p in pts]; y = [100 * max(p["wrong_share"], 5e-5) for p in pts]
    ax.plot(x, y, color=col, lw=2, zorder=2)
    ax.scatter(x, y, s=34, color=col, edgecolor="white", linewidth=1.5, zorder=3)
    if key == "kul":
        ax.annotate(name, (x[-1], y[-1]), xytext=(8, 0), textcoords="offset points", va="center", fontsize=9, color="#1d1b17", fontweight="bold")
    else:
        ax.annotate(name, (x[0], y[0]), xytext=(-8, 0), textcoords="offset points", va="center", ha="right", fontsize=9, color="#1d1b17", fontweight="bold")
    for p, xx, yy in zip(pts, x, y):
        if key == "kul" and p["cut"] == -0.5 or key == "patram" and p["cut"] in (-3.0, -0.001):
            ax.annotate(f"{p['wrong']} wrong", (xx, yy), xytext=(0, -13 if key == "kul" else 9), textcoords="offset points", ha="center", fontsize=8, color="#57514a")
ax.set_yscale("log"); ax.set_ylim(0.005, 3); ax.set_xlim(55, 100)
ax.set_yticks([0.01, 0.1, 1]); ax.set_yticklabels(["0.01%", "0.1%", "1%"])
ax.set_xlabel("numbers accepted (%)", fontsize=9, color="#57514a"); ax.set_ylabel("wrong among accepted", fontsize=9, color="#57514a")
ax.grid(axis="y", color="#e4ddd0", lw=0.8); ax.set_axisbelow(True)
for s in ("top", "right"): ax.spines[s].set_visible(False)
for s in ("left", "bottom"): ax.spines[s].set_color("#c9c1b2")
ax.tick_params(colors="#57514a", labelsize=8)
ax.set_title("Held-out set 3 (42 unseen pages): each point is one confidence cut", fontsize=9.5, loc="left", color="#1d1b17")
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "docs", "tradeoff.png")); print("ok")
