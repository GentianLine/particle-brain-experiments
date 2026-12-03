#!/usr/bin/env python3
"""Candidate redefinitions of the G (intention-execution gap) metric.

Goal: find a G that actually MEASURES 'how far the body's behaviour is from what the brain intends'
and therefore DISCRIMINATES arms as the theory predicts:
  puppet (autonomy off, brain on)  -> gap CLOSED  -> LOW G
  autonomous (autonomy on, brain on) -> gap OPEN   -> HIGH G
  deadbody (autonomy off, brain off) -> no motion  -> excluded / trivially defined

All candidates use ONLY data already in the .pbz frames (no re-simulation). We subsample frames for speed.
"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import numpy as np
import run_experiments_v2 as R

STRIDE = 40

def frame_metrics(Pf, nb, nt, urge_r):
    """Return a dict of per-frame candidate gap values for one P frame (N,11)."""
    mat = Pf[Pf[:, 4] < nt].astype(float)          # matter only
    if mat.shape[0] == 0:
        return None
    X = mat[:, 0]; Y = mat[:, 1]
    VX = mat[:, 2]; VY = mat[:, 3]
    sp2 = VX * VX + VY * VY
    total_KE = float(sp2.sum())
    brains = Pf[Pf[:, 4] >= nt][:, :nb]           # first nb brain particles (type nt..nt+nb-1)
    bX = brains[:, 0]; bY = brains[:, 1]
    r2 = urge_r * urge_r

    G_energy = float("nan")
    G_coherence_vals = []
    G_flow_vals = []
    if total_KE > 1e-9 and bX.size:
        # squared distance from each matter particle to each brain -> nearest
        d2 = ((X[:, None] - bX[None, :]) ** 2 + (Y[:, None] - bY[None, :]) ** 2)   # (N, nb)
        near_any = (d2.min(axis=1)) < r2
        far_KE = float(sp2[~near_any].sum())
        G_energy = far_KE / total_KE
        gvx_all, gvy_all = VX.sum(), VY.sum()
        gmag = float(np.hypot(gvx_all, gvy_all))
        # local coherence + local-vs-global flow alignment per brain
        for i in range(nb):
            local = ((X - bX[i]) ** 2 + (Y - bY[i]) ** 2) < r2
            if local.sum() < 4:
                continue
            lvx, lvy = VX[local], VY[local]
            lsum_m = float(np.linalg.norm([lvx.sum(), lvy.sum()]))
            lke = float((lvx * lvx + lvy * lvy).sum())
            coh = (lsum_m ** 2) / lke if lke > 1e-9 else float("nan")
            G_coherence_vals.append(1.0 - np.clip(coh, 0, 1))
            if gmag > 1e-6 and lsum_m > 1e-6:
                cos = (lvx.sum() * gvx_all + lvy.sum() * gvy_all) / (lsum_m * gmag)
                G_flow_vals.append(1.0 - abs(cos))
    return {
        "G_energy": G_energy,
        "G_coherence": float(np.mean(G_coherence_vals)) if G_coherence_vals else float("nan"),
        "G_flow_align": float(np.mean(G_flow_vals)) if G_flow_vals else float("nan"),
    }


def analyze(tid):
    task = R.Task(id=tid, exp="puppet", config={})
    run = R.load_run(task)
    if run is None:
        print(f"!! could not load {tid}"); return None
    urge_r = float(run["urge_radius"] or 150.0)
    nb, nt = run["num_brains"], run["num_types"]
    P = run["P"]; T = P.shape[0]
    out = {}
    for t in range(0, T, STRIDE):
        fm = frame_metrics(P[t], nb, nt, urge_r)
        if fm is None:
            continue
        for k, v in fm.items():
            out.setdefault(k, []).append(v)
    m = R.compute_metrics(run)   # original G + speed + N for reference
    idx = list(range(0, T, STRIDE))
    res = {k: (float(np.nanmean(v)), float(np.nanstd(v))) for k, v in out.items()}
    res["G_orig"] = (float(np.nanmean(m["G"][idx])), 0.0)
    res["speed_late"] = (R.late_mean(m, "speed"), 0.0)
    res["N_steady"] = (R.steady(m, "N"), 0.0)
    return res


def main():
    arms = sys.argv[1:] if len(sys.argv) > 1 else [
        "deadbody_s7", "puppet_a8g5_s7", "auton_a8g5_s7",
        "puppet_a10g6_s7", "auton_a10g6_s7"]
    rows = {}
    for tid in arms:
        r = analyze(tid)
        if r is None:
            continue
        rows[tid] = r
        print(f"{tid:20s} " + "  ".join(f"{k}={v[0]:.3f}" for k, v in r.items()))
    # discrimination summary
    keys = ["G_energy", "G_coherence", "G_flow_align", "G_orig"]
    print("\n--- means (want: puppet < autonomous) ---")
    hdr = f"{'metric':<14s}" + "".join(f"{t[:16]:>18s}" for t in rows)
    print(hdr)
    for k in keys:
        print(f"{k:<14s}" + "".join(f"{rows[t][k][0]:>18.3f}" for t in rows))


if __name__ == "__main__":
    main()