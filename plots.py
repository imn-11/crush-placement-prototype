"""
Makes the figures and saves them in the plots/ folder
Needs matplotlib: pip install matplotlib
Run it again and the figures are simply redone (same settings = same images)
"""
import argparse
import math
import os
import matplotlib
matplotlib.use("Agg")  # save images to files without opening a window
import matplotlib.pyplot as plt
from crush import build_cluster
from evaluation import load_ratios, per_disk_movement, eval_naive


def make_plots(racks, disks, objects, replicas, out="plots"):
    """Draw the three figures and save them in the folder"""
    os.makedirs(out, exist_ok=True)
    nd = racks * disks  # total number of disks

    # ---- Figure 1: how full is each disk compared to its fair share?
    # 1.0 means the disk holds exactly what it should
    fig, axes = plt.subplots(1, 2, figsize=(12, 4), sharey=True)
    mu = objects * replicas / nd  # average number of copies per disk
    for ax, hetero, title in zip(
            axes, (False, True),
            ("Equal weights", "Heterogeneous (even racks: weight 2)")):
        cmap = build_cluster(racks, disks, hetero)
        ratios = load_ratios(cmap, objects, replicas)
        ax.bar(range(nd), ratios, color="tab:blue", width=0.9)
        ax.axhline(1, color="k", lw=1)  # the fair share line
        ax.set_ylim(0.8, 1.2)  # the differences are only a few percent
        if not hetero:
            # the orange band is how much a perfectly random process would vary
            s = 1 / math.sqrt(mu)
            ax.axhspan(1 - s, 1 + s, color="orange", alpha=0.25,
                       label=f"±1σ binomial ({s:.3f})")
            ax.legend(loc="upper left")
        ax.set_title(title)
        ax.set_xlabel("disk id")
    axes[0].set_ylabel("actual / expected load")
    fig.suptitle("Distribution of replicas across disks")
    fig.tight_layout()
    fig.savefig(f"{out}/fig1_distribution.png", dpi=150)
    plt.close(fig)

    # ---- measure what happens when each disk fails, for both modes
    cmap = build_cluster(racks, disks)
    optimal = 100 / nd  # ideal case: only the failed disk's own data moves
    data = {m: per_disk_movement(cmap, objects, replicas, m)
            for m in ("firstn", "indep")}
    # average over all disks
    # (in firstn this is always exactly the ideal: each failure moves exactly one copy
    # per affected object)
    means = {m: sum(v.values()) / nd for m, v in data.items()}
    naive = eval_naive(objects, nd)  # the simple hash mod N method, for comparison

    # ---- Figure 2: CRUSH vs ideal vs the simple method
    # log scale because the simple method is about 40 times bigger
    fig, ax = plt.subplots(figsize=(6, 4))
    labels = ["CRUSH\nfirstn", "CRUSH\nindep", "Optimal\n(w/W)",
              "Naive\nhash mod N"]
    vals = [means["firstn"], means["indep"], optimal, naive]
    bars = ax.bar(labels, vals,
                  color=["tab:blue", "tab:green", "gray", "tab:red"])
    ax.set_yscale("log")
    ax.set_ylabel("% of data moved (log scale)")
    ax.set_title("Data moved when one disk fails")
    for b, v in zip(bars, vals):  # write the value above each bar
        ax.text(b.get_x() + b.get_width() / 2, v * 1.1, f"{v:.2f}%",
                ha="center")
    fig.tight_layout()
    fig.savefig(f"{out}/fig2_movement_comparison.png", dpi=150)
    plt.close(fig)

    # ---- Figure 3: one dot per disk = data moved if that disk fails
    fig, ax = plt.subplots(figsize=(9, 4))
    for m, c in (("firstn", "tab:blue"), ("indep", "tab:green")):
        ax.scatter(list(data[m].keys()), list(data[m].values()),
                   s=14, color=c, label=m)
    ax.axhline(optimal, color="k", ls="--", label=f"optimal ({optimal:.2f}%)")
    ax.set_xlabel("failed disk id")
    ax.set_ylabel("% of replica copies moved")
    ax.set_title(f"Data moved per failed disk (all {nd} disks)")
    ax.set_ylim(0, max(max(v.values()) for v in data.values()) * 1.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(f"{out}/fig3_movement_per_disk.png", dpi=150)
    plt.close(fig)

    print(f"   mean moved: firstn={means['firstn']:.3f}%  "
          f"indep={means['indep']:.3f}%  optimal={optimal:.3f}%  "
          f"naive={naive:.2f}%")
    print(f"   saved figures in ./{out}/")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--racks", type=int, default=8)
    ap.add_argument("--disks", type=int, default=5, help="disks per rack")
    ap.add_argument("--objects", type=int, default=10000)
    ap.add_argument("--replicas", type=int, default=3)
    ap.add_argument("--out", default="plots", help="folder for the images")
    a = ap.parse_args()
    make_plots(a.racks, a.disks, a.objects, a.replicas, a.out)


if __name__ == "__main__":
    main()