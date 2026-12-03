#!/usr/bin/env python3
"""Audit the G (intention-execution gap) metric: WHY is it flat ~0.36 in every arm?

Loads a few existing task dirs (no re-simulation) and, for sampled frames, inspects exactly what
the harness's G computation reads out of the genome + P frame:
  * Is g[b*1056 + k*4 + 0] actually a valid matter-color index in [0, num_types)?
  * Do those target colors have >=3 particles and a nonzero mean velocity?
  * Distribution of the per-slot gap value = 1 - |cos|  -> compare its mean to the random-alignment
    baseline 1 - 2/pi ~= 0.3634.
  * Frame-to-frame variance (is G alive at all?).
"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import numpy as np
import run_experiments_v2 as R

TIDS = ["puppet_a8g5_s7", "auton_a8g5_s7", "deadbody_s7"]
STRIDE = 40   # inspect every 40th sampled frame (fast, still representative)


def audit(tid):
    task = R.Task(id=tid, exp="puppet", config={})
    run = R.load_run(task)
    if run is None:
        print(f"!! could not load {tid}"); return
    nb, nt = run["num_brains"], run["num_types"]
    g = np.asarray(run["genome_first"], float)
    P = run["P"]   # (T, N, 11)
    T = P.shape[0]

    # --- genome layout sanity -------------------------------------------
    slots_in_genome = g.size // 1056
    print(f"\n=== {tid} ===")
    print(f"num_brains={nb}  num_types={nt}  genome_len={g.size}  genome_blocks(=slots)={slots_in_genome}")
    if slots_in_genome != nb:
        print(f"  !! MISMATCH: metric loops b in range({nb}) with base=b*1056 but genome has "
              f"{slots_in_genome} blocks -> reads are misaligned or out of the intended layout")

    # --- what is g[b*1056 + k*4 + 0]? (the 'target color') --------------
    tgt = []
    for b in range(nb):
        for k in range(8):
            tgt.append(g[b * 1056 + k * 4 + 0])
    tgt = np.array(tgt)
    print(f"target slot g[base+k*4+0]: min={tgt.min():.3g} max={tgt.max():.3g} "
          f"integers={np.isclose(tgt, np.round(tgt)).all()}")
    valid = (tgt >= 0) & (tgt < nt)
    print(f"valid color indices in [0,{nt}): {valid.sum()}/{valid.size} ({100*valid.mean():.0f}%)")

    # --- per-frame gap distribution over sampled frames -----------------
    gaps_all = []
    cos_abs_all = []
    n_brain_particles = []
    skipped_no_target = skipped_lowcnt = skipped_novec = used = 0
    G_frames = []
    for t in range(0, T, STRIDE):
        Pf = P[t]
        cstats = R._per_color_stats(Pf, nt)
        frame_gaps = []
        for b in range(nb):
            brow = Pf[Pf[:, 4] == nt + b]
            if brow.shape[0] == 0:
                continue
            n_brain_particles.append(brow.shape[0])
            bx, by = float(brow[0, 0]), float(brow[0, 1])
            base = b * 1056
            for k in range(8):
                target = int(g[base + k * 4 + 0])
                cnt, centroid, meanv = cstats.get(target, (0, np.zeros(2), np.zeros(2)))
                if cnt < 3:
                    skipped_lowcnt += 1; continue
                u = centroid - np.array([bx, by]); nu = float(np.linalg.norm(u))
                nv = float(np.linalg.norm(meanv))
                if nu < 1e-9 or nv < 1e-9:
                    skipped_novec += 1; continue
                cos = float(np.dot(u / nu, meanv / nv))
                gaps_all.append(1.0 - abs(cos)); cos_abs_all.append(abs(cos))
                frame_gaps.append(1.0 - abs(cos)); used += 1
        if frame_gaps:
            G_frames.append(float(np.mean(frame_gaps)))

    G_frames = np.array(G_frames)
    gaps_arr = np.array(gaps_all)
    print(f"sampled frames={len(G_frames)}  slots_used={used}  "
          f"skipped(lowcnt)={skipped_lowcnt} skipped(novec)={skipped_novec}")
    if n_brain_particles:
        print(f"particles-per-brain: min={min(n_brain_particles)} max={max(n_brain_particles)} "
              f"(should be 1 if each brain is a single particle)")
    print(f"G per-frame: mean={G_frames.mean():.4f} std={G_frames.std():.4f} "
          f"min={G_frames.min():.4f} max={G_frames.max():.4f}")
    print(f"per-slot gap=1-|cos|: mean={gaps_arr.mean():.4f}  (random baseline 1-2/pi = {1-2/np.pi:.4f})")
    # histogram of |cos|
    ca = np.array(cos_abs_all)
    q = np.quantile(ca, [0, .25, .5, .75, 1]) if ca.size else None
    print(f"|cos| quantiles (min,q1,med,q3,max)={np.round(q,3) if q is not None else 'n/a'}")
    # correlation of G with speed and N over the same sampled frames
    m = R.compute_metrics(run)
    idx = list(range(0, T, STRIDE))
    sp = m["speed"][idx]; Nv = m["N"][idx]
    if len(G_frames) == len(sp):
        print(f"corr(G, speed)={np.corrcoef(G_frames, sp)[0,1]:.3f}   "
              f"corr(G, N)={np.corrcoef(G_frames, Nv)[0,1]:.3f}")


if __name__ == "__main__":
    for tid in TIDS:
        audit(tid)
    print("\naudit complete")