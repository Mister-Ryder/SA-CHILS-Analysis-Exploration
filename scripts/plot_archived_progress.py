"""Plot archived runs only; no interpolation between observed improvements."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parents[1] / "results/sa_v2"
with (HERE / "curves_1s.csv").open(encoding="utf-8-sig", newline="") as stream:
    rows = list(csv.DictReader(stream))
x = [float(r["elapsed_seconds"]) for r in rows]
sa = [float(r["sa_mean_contact_seconds"]) / 1e6 for r in rows]
c05 = [float(r["c05_mean_contact_seconds"]) / 1e6 for r in rows]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "pdf.fonttype": 42})
fig, axes = plt.subplots(1, 2, figsize=(10, 4.4))
for ax in axes:
    ax.step(x, c05, where="post", label="C05", color="#3969AC", linewidth=1.8)
    ax.step(x, sa, where="post", label="Archived SA v2", color="#E17C05", linewidth=1.8)
    ax.grid(axis="y", alpha=.18)
    ax.set_xlabel("Recorded elapsed time (s)")
    ax.set_ylabel("Mean best-so-far objective (million contact-s)")
axes[0].set(xlim=(0, 900), ylim=(0, 1.2), title="(a) Full recorded run")
axes[0].legend(loc="lower right", frameon=False)
axes[1].set(xlim=(550, 900), ylim=(1.12, 1.149), title="(b) Late search")
axes[1].ticklabel_format(axis="y", style="plain", useOffset=False)
fig.text(.07, .04, "Historical 900 s runs; 8 constraint views of one contact source, 5 seeds/view.\n"
         "Each method uses its recorded outer clock. SA remains on hold pending protocol review.", fontsize=8, color="#555555")
fig.subplots_adjust(left=.075, right=.98, top=.89, bottom=.24, wspace=.34)
fig.savefig(HERE / "archived_sa_progress.png", dpi=180, facecolor="white")
fig.savefig(HERE / "archived_sa_progress.pdf", facecolor="white")
plt.close(fig)
print(HERE / "archived_sa_progress.png")
