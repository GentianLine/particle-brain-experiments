#!/usr/bin/env python3
"""Regenerate results/plots/h1_authority_sweep.png from the archived e1 metrics CSVs.

The original plot connected all 104 independent runs into a single polyline, which was
misleading (authority = urge_force*brain_gain collapses to ~9 x-values; each point is an
independent run, not a time series). This replaces it with two honest panels:
  A) a heatmap of mean N per (urge_force, brain_gain) cell across the 5 seeds, and
  B) every run as its own point, colored by seed, with NO connecting lines.

Usage: python3 regen_h1_plot.py   (writes results/plots/h1_authority_sweep.png)
"""
import csv, glob, os, re
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.abspath(__file__))
WARMUP = 0.30  # must match run_experiments_v2.py EXP["warmup_frac"]


def steady_n(path):
    """Steady-state N: mean over the last (1-warmup) fraction, NaNs dropped."""
    Ns = []
    with open(path) as f:
        for row in csv.DictReader(f):
            try:
                v = float(row["N"])
            except ValueError:
                continue
            Ns.append(v)
    if not Ns:
        return float("nan")
    seg = [v for v in Ns[int(len(Ns) * WARMUP):] if v == v]
    return sum(seg) / len(seg) if seg else float("nan")


def main():
    data = {}  # (uf, bg) -> list of per-seed steady N
    for p in sorted(glob.glob(os.path.join(ROOT, "results", "metrics", "e1_*.csv"))):
        m = re.match(r"e1_uf([\d.]+)_bg([\d.]+)_s(\d+)", os.path.basename(p))
        if not m:
            continue
        data.setdefault((float(m.group(1)), float(m.group(2))), []).append(steady_n(p))

    ufs = sorted({k[0] for k in data})
    bgs = sorted({k[1] for k in data})
    nuf, nbg = len(ufs), len(bgs)
    mean = np.full((nuf, nbg), np.nan)
    cnt = np.zeros((nuf, nbg), int)
    for (uf, bg), vals in data.items():
        vals = [v for v in vals if v == v]
        i, j = ufs.index(uf), bgs.index(bg)
        mean[i, j] = np.mean(vals)
        cnt[i, j] = len(vals)

    seed_cols = {7: "#4c8bf5", 8: "#f5a623", 9: "#3ecf8e", 10: "#e05a7d", 11: "#9b6bff"}

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 5.2))
    fig.patch.set_facecolor("white")

    # Panel A: heatmap of mean N over the grid
    ax = axes[0]
    im = ax.imshow(mean, origin="lower", aspect="auto", cmap="viridis", interpolation="nearest")
    ax.set_xticks(range(nbg)); ax.set_xticklabels([f"{b:g}" for b in bgs])
    ax.set_yticks(range(nuf)); ax.set_yticklabels([f"{u:g}" for u in ufs])
    ax.set_xlabel("brain_gain"); ax.set_ylabel("urge_force")
    ax.set_title("H1 — novelty vs authority\nmean across 5 seeds (no sweet spot)", fontsize=12)
    thr = np.nanpercentile(mean, 60)
    for i in range(nuf):
        for j in range(nbg):
            c = "white" if mean[i, j] > thr else "#0b1e3a"
            ax.text(j, i, f"{mean[i, j]:.2f}", ha="center", va="center", fontsize=10, color=c, weight="bold")
            ax.text(j, i + 0.28, f"n={cnt[i, j]}", ha="center", va="bottom", fontsize=7.5, color=c, alpha=0.9)
    cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04); cb.set_label("mean steady-state N")

    # Panel B: every run as a point, colored by seed (NO lines)
    ax = axes[1]
    for p in sorted(glob.glob(os.path.join(ROOT, "results", "metrics", "e1_*.csv"))):
        m = re.match(r"e1_uf([\d.]+)_bg([\d.]+)_s(\d+)", os.path.basename(p))
        if not m:
            continue
        uf, bg, seed = float(m.group(1)), float(m.group(2)), int(m.group(3))
        n = steady_n(p)
        if n != n:
            continue
        i, j = ufs.index(uf), bgs.index(bg)
        jit = (seed - 9) * 0.06  # deterministic in-cell jitter so replication is visible
        ax.scatter(j + jit, i + jit * 0.4, s=34, color=seed_cols[seed], edgecolor="white", linewidth=0.5, zorder=2)
    ax.set_xticks(range(nbg)); ax.set_xticklabels([f"{b:g}" for b in bgs])
    ax.set_yticks(range(nuf)); ax.set_yticklabels([f"{u:g}" for u in ufs])
    ax.set_xlabel("brain_gain"); ax.set_ylabel("urge_force")
    ax.set_title("Every run (104 pts) — colored by seed\nno lines: points are independent runs", fontsize=12)
    for s, c in seed_cols.items():
        ax.scatter([], [], s=34, color=c, edgecolor="white", linewidth=0.5, label=f"seed {s}")
    ax.legend(loc="lower left", fontsize=9, framealpha=0.9)

    fig.tight_layout()
    out = os.path.join(ROOT, "results", "plots", "h1_authority_sweep.png")
    fig.savefig(out, dpi=110, bbox_inches="tight"); plt.close(fig)
    print("wrote", out, os.path.getsize(out), "bytes")


if __name__ == "__main__":
    main()
