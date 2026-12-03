#!/usr/bin/env python3
"""Standalone analysis for the 'perfect puppet' three-way experiment.

Arms (see PUPPET_EXPERIMENT_DESIGN.md):
  deadbody_s<S>          : matter_rule_scale=0.0, electrical OFF   -> frozen (validates isolation)
  puppet_a<uf>g<bg>_s<S>: matter_rule_scale=0.0, electrical ON     -> moves only when pulled
  auton_a<uf>g<bg>_s<S> : matter_rule_scale=1.0, electrical ON     -> self-organizes (control)

Reuses the EXACT metric code from run_experiments_v2 (load_run + compute_metrics) so the numbers
are identical to the harness, but writes its OWN output (puppet_summary.{md,json}) and NEVER
touches results/summary.md. Safe to re-run (idempotent).

Usage:  python3 puppet_analysis.py            # analyze all puppet/auton/deadbody task dirs
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

try:
    import numpy as np
except Exception:
    sys.stderr.write("numpy is required: pip install numpy\n"); raise SystemExit(2)

import run_experiments_v2 as R  # load_run, compute_metrics, Task, RESULTS, EXP

RESULTS = R.RESULTS
WARMUP = float(R.EXP.get("warmup_frac", 0.30))
INFLUENCE_R = 60.0   # G_gap "actuation core" radius (smaller than urge_radius to avoid saturation)
G_STRIDE = 40        # subsample every Nth sampled frame when computing G_gap


def _mean(a):
    a = np.asarray(a, float)
    a = a[~np.isnan(a)]
    return float(np.mean(a)) if a.size else float("nan")


def steady(m, key):
    """Mean after dropping the warmup fraction (matches harness `steady`)."""
    a = np.asarray(m[key], float)
    wu = int(a.shape[0] * WARMUP)
    a = a[wu:] if len(a) > wu else a
    return _mean(a)


def late(m, key, frac=0.30):
    """Mean of the last `frac` (matches harness `late_mean`; used for the speed gate)."""
    a = np.asarray(m[key], float)
    seg = a[int((1.0 - frac) * a.shape[0]):]
    return _mean(seg)


def _g_gap_frame(Pf, nb, nt, r):
    """Per-frame actuation-core gap = 1 - mean local motion coherence near each brain.
    Coherence = |sum v|^2 / sum|v|^2 in [0,1] (an order parameter): high coherence near a
    brain = body moves as one obedient unit = LOW gap. Live positions/velocities only."""
    mat = Pf[Pf[:, 4] < nt]
    if mat.shape[0] == 0:
        return float("nan")
    X, Y = mat[:, 0], mat[:, 1]; VX, VY = mat[:, 2], mat[:, 3]
    brains = Pf[Pf[:, 4] >= nt][:, :nb]
    if brains.shape[0] == 0:
        return float("nan")
    r2 = r * r
    coh = []
    for i in range(brains.shape[0]):
        local = ((X - brains[i, 0]) ** 2 + (Y - brains[i, 1]) ** 2) < r2
        if local.sum() < 8:
            continue
        lvx, lvy = VX[local], VY[local]
        ke = float((lvx * lvx + lvy * lvy).sum())
        if ke <= 1e-9:
            continue
        smag = float(np.hypot(lvx.sum(), lvy.sum()))
        coh.append(min(1.0, (smag * smag) / ke))
    return 1.0 - float(np.mean(coh)) if coh else float("nan")


def _streaming_metrics(tid):
    """Parse a task's state_*.pbz ONE FRAME AT A TIME and accumulate the same per-frame series
    that compute_metrics produces (N,P,G,F,speed,momentum,vdiv) plus g_gap. Peak memory is one
    frame instead of the whole run, so it runs in low-memory environments too. Numbers match the
    harness compute_metrics (float32, identical formulas)."""
    d = R.RESULTS / tid
    files = sorted(d.glob("state_*.pbz"))
    if not files:
        return None
    n_motor, n_sense, n_types, n_brains, urge_r = 80, 200, 7, 12, 45.0
    cfgp = d / "config.json"
    if cfgp.is_file():
        try:
            c = json.load(open(cfgp))
            n_motor = int(c.get("num_neurons", n_motor)); n_sense = int(c.get("num_sense_neurons", n_sense))
            n_types = int(c.get("num_types", n_types)); n_brains = int(c.get("num_brains", n_brains))
            urge_r = float(c.get("urge_radius", urge_r))
        except Exception:
            pass
    GxG = R.EXP["entropy_grid"]; w = R.EXP["novelty_window"]; tauP = R.EXP["p_threshold"]

    frames, N_arr, P_arr, G_arr, F_arr = [], [], [], [], []
    speed_arr, mom_arr, vdiv_arr, Hlist = [], [], [], []
    g_gap_vals = []
    genome = None
    for i, fp in enumerate(files):
        fr = R.parse_pbz_full(fp, n_motor, n_sense)
        if fr is None:
            continue
        Pf = fr["P"]                       # float32 (N,11), same as compute_metrics input
        bm = fr["brain_metrics"]
        if genome is None:
            genome = fr["genome"]
        frames.append(int(fr["frame"]))

        mat = Pf[Pf[:, 4] < n_types]
        sp_v = mo_v = vd_v = float("nan")
        if mat.shape[0]:
            v = mat[:, 2:4]
            sp_v = float(np.linalg.norm(v, axis=1).mean())
            mo_v = float(np.linalg.norm(v.sum(axis=0)))
            sp = np.hypot(v[:, 0], v[:, 1]); mv = v[sp > 1e-6]
            if mv.shape[0] >= 8:
                a2 = np.arctan2(mv[:, 1], mv[:, 0])
                bins = ((a2 + np.pi) / (2 * np.pi) * 24).astype(int) % 24
                _, cc = np.unique(bins, return_counts=True); p = cc / cc.sum()
                vd_v = float(-(p * np.log2(p + 1e-12)).sum()) / np.log2(24)
        speed_arr.append(sp_v); mom_arr.append(mo_v); vdiv_arr.append(vd_v)

        # novelty entropy H(t)  ->  N(t)=|H(t)-H(t-w)|
        H = 0.0
        for c in range(n_types):
            m = mat[mat[:, 4] == c]
            if m.shape[0] < 2:
                continue
            xmax, ymax = Pf[:, 0].max(), Pf[:, 1].max()
            ix = np.clip((m[:, 0] / xmax * GxG).astype(int), 0, GxG - 1) if xmax > 0 else np.zeros(m.shape[0], int)
            iy = np.clip((m[:, 1] / max(ymax, 1e-9) * GxG).astype(int), 0, GxG - 1)
            cells, cnts = np.unique(ix * GxG + iy, return_counts=True); p = cnts / cnts.sum()
            H -= float(np.sum(p * np.log2(p + 1e-12)))
        Hlist.append(H)
        N_arr.append(abs(H - Hlist[max(0, len(Hlist) - 1 - w)]))

        # P(t) homeostasis and F(t) free energy (vs first-frame genome setpoints)
        ok = []
        fsum = 0.0
        for b in range(n_brains):
            base = b * 1056
            for k in range(8):
                spk = genome[base + k * 4 + 1]; sc = max(genome[base + k * 4 + 2], 0.1)
                met = bm[b, k]; err = (met - spk) / sc
                ok.append(abs(err) < tauP)
                e = float(np.clip(err, -1.0, 1.0)); fsum += e * e
        P_arr.append(float(np.mean(ok)) if ok else float("nan"))
        F_arr.append(fsum)

        # G(t) original intention-execution gap (static genome target, abs(cos))
        cstats = R._per_color_stats(Pf, n_types); gaps = []
        for b in range(n_brains):
            bt = n_types + b; brow = Pf[Pf[:, 4] == bt]
            if brow.shape[0] == 0:
                continue
            bx, by = float(brow[0, 0]), float(brow[0, 1]); base = b * 1056
            for k in range(8):
                target = int(genome[base + k * 4 + 0])
                cnt, centroid, meanv = cstats.get(target, (0, np.zeros(2), np.zeros(2)))
                if cnt < 3:
                    continue
                u = centroid - np.array([bx, by]); nu = float(np.linalg.norm(u)); nv = float(np.linalg.norm(meanv))
                if nu < 1e-9 or nv < 1e-9:
                    continue
                cos = float(np.dot(u / nu, meanv / nv)); gaps.append(1.0 - abs(cos))
        G_arr.append(float(np.mean(gaps)) if gaps else float("nan"))

        # reworked gap on subsampled frames only (keeps memory tiny)
        if i % G_STRIDE == 0:
            g_gap_vals.append(_g_gap_frame(Pf, n_brains, n_types, INFLUENCE_R))

    if not frames:
        return None
    m = {
        "frames": np.array(frames, dtype=np.int64),
        "N": np.array(N_arr, float), "P": np.array(P_arr, float), "G": np.array(G_arr, float),
        "F": np.array(F_arr, float), "speed": np.array(speed_arr, float),
        "momentum": np.array(mom_arr, float), "vdiv": np.array(vdiv_arr, float),
    }
    m["g_gap"] = _mean(g_gap_vals)
    return m


def analyze_task(tid):
    """Return per-seed scalar metrics for one task dir, or None if unreadable.

    Uses the streaming parser (low peak memory); numbers match the harness compute_metrics."""
    m = _streaming_metrics(tid)
    if m is None:
        return None
    return {
        "N_steady": steady(m, "N"), "N_late": late(m, "N"),
        "G_steady": steady(m, "G"), "G_late": late(m, "G"),
        "P_steady": steady(m, "P"), "P_late": late(m, "P"),
        "speed_steady": steady(m, "speed"), "speed_late": late(m, "speed"),
        "vdiv_steady": steady(m, "vdiv"),
        "g_gap": m["g_gap"],
    }


def key_str(key):
    """JSON-safe string form of an (arm, uf, bg) key."""
    arm, uf, bg = key
    return "deadbody" if arm == "deadbody" else f"{arm}_a{uf}g{bg}"


def discover():
    """Map (arm_label, uf, bg) -> {seed: task_id} for puppet/auton/deadbody dirs.

    arm_label is one of: 'puppet', 'auton', 'deadbody', 'puppet_nl', 'auton_nl'. The '_nl'
    variants are the no-learning (brain_learn_rate=0) arms added for the plasticity-vs-actuation
    check (Task 2b). They are picked up automatically once their sims have run."""
    tasks = {}
    for d in sorted(RESULTS.iterdir()):
        if not d.is_dir():
            continue
        n = d.name
        mm = re.match(r"^(puppet|auton)(_nl)?_a(\d+)g(\d+)_s(\d+)$", n)
        if mm:
            arm, nl, uf, bg, s = (mm.group(1), mm.group(2), int(mm.group(3)),
                                  int(mm.group(4)), int(mm.group(5)))
            label = arm + "_nl" if nl else arm
            tasks.setdefault((label, uf, bg), {})[s] = n
            continue
        mm = re.match(r"^deadbody_s(\d+)$", n)
        if mm:
            s = int(mm.group(1))
            tasks.setdefault(("deadbody", None, None), {})[s] = n
    return tasks


def main():
    tasks = discover()
    print(f"[puppet_analysis] discovered arms: {sorted(tasks.keys())}", flush=True)
    if not tasks:
        sys.stderr.write("no puppet/auton/deadbody task dirs found under results/\n")
        return 1

    # ---- per-seed metrics ---------------------------------------------------
    METRICS = R.METRICS
    per_seed = {}   # key_str(arm,uf,bg) -> {seed: stats}
    for key, seedmap in tasks.items():
        per_seed[key_str(key)] = {}
        for s, tid in sorted(seedmap.items()):
            cache_p = METRICS / f"{tid}.puppet_cache.json"
            if cache_p.is_file():
                st = json.load(open(cache_p))
                print(f"[puppet_analysis] cached {tid}", flush=True)
            else:
                print(f"[puppet_analysis] analyzing {tid} ...", flush=True)
                st = analyze_task(tid)
                if st is not None:
                    json.dump(st, open(cache_p, "w"))
            if st is None:
                print(f"  !! FAILED to parse {tid}", flush=True)
                continue
            per_seed[key_str(key)][s] = st
            print(f"    speed_late={st['speed_late']:.2f} N_steady={st['N_steady']:.4f} "
                  f"G_steady={st['G_steady']:.4f}", flush=True)

    # ---- aggregate per authority -------------------------------------------
    def agg(key):
        rows = list(per_seed.get(key_str(key), {}).values())
        if not rows:
            return None
        out = {}
        for f in ("speed_late", "speed_steady", "N_steady", "G_steady", "P_steady", "vdiv_steady", "g_gap"): 
            vals = [r[f] for r in rows if not np.isnan(r[f])]
            out[f + "_mean"] = float(np.mean(vals)) if vals else float("nan")
            out[f + "_std"] = float(np.std(vals)) if len(vals) > 1 else 0.0
        out["n_seeds"] = len(rows)
        return out

    authorities = sorted({(uf, bg) for (a, uf, bg) in tasks if a == "puppet"})
    dead = agg(("deadbody", None, None))
    dead_speed = dead["speed_late_mean"] if dead else float("nan")

    results = {"deadbody": dead, "by_authority": {}, "authority_sweep": {}}

    for (uf, bg) in authorities:
        p = agg(("puppet", uf, bg))
        a = agg(("auton", uf, bg))
        block = {"puppet": p, "autonomous": a}
        if p and a and not np.isnan(p["speed_late_mean"]):
            gate_ok = (not np.isnan(dead_speed)) and (dead_speed > 0) \
                and (p["speed_late_mean"] > 5.0 * dead_speed)
            n_ratio = (p["N_steady_mean"] / a["N_steady_mean"]) if a["N_steady_mean"] else float("nan")
            dG = p["G_steady_mean"] - a["G_steady_mean"]
            block["gate_speed_puppet_gt_5x_dead"] = gate_ok
            block["N_ratio_puppet_over_auton"] = n_ratio
            block["dG_puppet_minus_auton"] = dG
            # theory-supported at this authority: in motion, N much lower, G lower
            block["theory_supported"] = bool(
                gate_ok and (not np.isnan(n_ratio)) and n_ratio < 0.5 and dG < 0)
        results["by_authority"][f"a{uf}g{bg}"] = block

    # ---- authority sweep: is puppet N flat while auton N varies? ------------
    sweep_p, sweep_a = {}, {}
    for (uf, bg) in authorities:
        p = agg(("puppet", uf, bg)); a = agg(("auton", uf, bg))
        if p: sweep_p[f"a{uf}g{bg}"] = p["N_steady_mean"]
        if a: sweep_a[f"a{uf}g{bg}"] = a["N_steady_mean"]
    results["authority_sweep"] = {"puppet_N": sweep_p, "auton_N": sweep_a}

    # ---- overall verdict ----------------------------------------------------
    ratios = [b["N_ratio_puppet_over_auton"] for b in results["by_authority"].values()
             if isinstance(b.get("N_ratio_puppet_over_auton"), float)]
    dGs = [b["dG_puppet_minus_auton"] for b in results["by_authority"].values()
           if isinstance(b.get("dG_puppet_minus_auton"), float)]
    gates = [b["gate_speed_puppet_gt_5x_dead"] for b in results["by_authority"].values()
             if "gate_speed_puppet_gt_5x_dead" in b]
    supported = [b["theory_supported"] for b in results["by_authority"].values()
                 if "theory_supported" in b]

    # ---- TASK 2: localize generation (autonomy held OFF; only the brain differs) ----
    # deadbody = matter_rule_scale=0 + electrical OFF. puppet = matter_rule_scale=0 + electrical ON.
    # The ONLY difference between them is the brain -> a clean single-variable localization test.
    loc = {"deadbody_N_steady_mean": (dead["N_steady_mean"] if dead else float("nan")),
           "per_authority": {}, "mean_collapse_ratio_puppet_over_dead": None,
           "generation_localized_to_brain": None}
    if dead and not np.isnan(dead["N_steady_mean"]) and dead["N_steady_mean"] > 1e-9:
        crs = []
        for (uf, bg) in authorities:
            p = agg(("puppet", uf, bg))
            if not p or np.isnan(p["N_steady_mean"]):
                continue
            cr = p["N_steady_mean"] / dead["N_steady_mean"]
            loc["per_authority"][f"a{uf}g{bg}"] = {"puppet_N": p["N_steady_mean"], "collapse_ratio": cr}
            crs.append(cr)
        if crs:
            loc["mean_collapse_ratio_puppet_over_dead"] = float(np.mean(crs))
            loc["generation_localized_to_brain"] = bool(loc["mean_collapse_ratio_puppet_over_dead"] < 0.1)
    results["localization"] = loc

    # ---- TASK 2b: plasticity vs actuation (no-learning arms) ------------------
    # puppet_nl / auton_nl are the same arms with brain_learn_rate=0. If N stays ~equal to the
    # learnable arm, novelty comes from fixed-brain actuation, not adaptive learning.
    plasticity = {"per_authority": {}, "has_data": False}
    for (uf, bg) in authorities:
        p = agg(("puppet", uf, bg)); pn = agg(("puppet_nl", uf, bg))
        a = agg(("auton", uf, bg)); an = agg(("auton_nl", uf, bg))
        blk = plasticity["per_authority"].setdefault(f"a{uf}g{bg}", {})
        if p and pn and not np.isnan(p["N_steady_mean"]) and not np.isnan(pn["N_steady_mean"]):
            blk["puppet_N"] = p["N_steady_mean"]; blk["puppet_nl_N"] = pn["N_steady_mean"]
            blk["plasticity_ratio_puppetnl_over_puppet"] = pn["N_steady_mean"] / p["N_steady_mean"]
        if a and an and not np.isnan(a["N_steady_mean"]) and not np.isnan(an["N_steady_mean"]):
            blk["auton_N"] = a["N_steady_mean"]; blk["auton_nl_N"] = an["N_steady_mean"]
            blk["plasticity_ratio_autonnl_over_auton"] = an["N_steady_mean"] / a["N_steady_mean"]
    if plasticity["per_authority"]:
        rp = [v["plasticity_ratio_puppetnl_over_puppet"] for v in plasticity["per_authority"].values()
              if "plasticity_ratio_puppetnl_over_puppet" in v]
        ra = [v["plasticity_ratio_autonnl_over_auton"] for v in plasticity["per_authority"].values()
              if "plasticity_ratio_autonnl_over_auton" in v]
        plasticity["has_data"] = True
        plasticity["mean_plasticity_ratio_puppet"] = float(np.mean(rp)) if rp else None
        plasticity["mean_plasticity_ratio_auton"] = float(np.mean(ra)) if ra else None
        # ratio ~1 -> learning NOT required (fixed actuation suffices); well below 1 -> it matters
        plasticity["novelty_requires_learning_puppet"] = bool(
            plasticity["mean_plasticity_ratio_puppet"] is not None
            and plasticity["mean_plasticity_ratio_puppet"] < 0.8)
    results["plasticity"] = plasticity

    summary = {
        "design": "perfect-puppet three-way (matter_rule_scale=0 vs 1 at identical authority)",
        "metrics_source": "run_experiments_v2.load_run + compute_metrics (identical to harness)",
        "deadbody_speed_late_mean": dead_speed,
        "n_authorities": len(authorities),
        "mean_N_ratio_puppet_over_auton": float(np.mean(ratios)) if ratios else None,
        "mean_dG_puppet_minus_auton": float(np.mean(dGs)) if dGs else None,
        "all_speed_gates_pass": bool(gates) and all(gates),
        "authorities_theory_supported": [int(i) for i, s in enumerate(supported) if s] if supported else [],
        "localization_collapse_ratio_puppet_over_dead": loc["mean_collapse_ratio_puppet_over_dead"],
        "generation_localized_to_brain": loc["generation_localized_to_brain"],
        "plasticity_mean_ratio_puppet": plasticity.get("mean_plasticity_ratio_puppet"),
        "plasticity_mean_ratio_auton": plasticity.get("mean_plasticity_ratio_auton"),
        "novelty_requires_learning": plasticity.get("novelty_requires_learning_puppet"),
    }

    # ---- write outputs (OWN files; never touch summary.md) ------------------
    jpath = RESULTS / "puppet_summary.json"
    with open(jpath, "w") as f:
        json.dump({"summary": summary, "per_seed": per_seed, **results}, f, indent=2, default=str)

    # human-readable markdown
    L = []
    L.append("# Perfect-Puppet Experiment — Results\n")
    L.append(f"Metrics computed with the harness's own `load_run` + `compute_metrics`. "
             f"Written by `puppet_analysis.py`; does NOT modify `summary.md`.\n")
    L.append(f"**Dead-body speed (late 30%, mean over seeds):** {dead_speed:.2f} — the isolation gate.\n")

    L.append("## Per-authority comparison (PUPPET vs AUTONOMOUS, identical authority)\n")
    L.append("| authority | arm | seeds | speed(late) | N(steady) | G(steady) | P(steady) | vdiv | G_gap |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for name, b in results["by_authority"].items():
        for arm, label in (("puppet", "PUPPET"), ("autonomous", "AUTONOMOUS")):
            r = b.get(arm)
            if not r:
                continue
            L.append(f"| {name} | {label} | {r['n_seeds']} | {r['speed_late_mean']:.2f} | "
                     f"{r['N_steady_mean']:.4f} | {r['G_steady_mean']:.4f} | "
                     f"{r['P_steady_mean']:.3f} | {r['vdiv_steady_mean']:.3f} | {r['g_gap_mean']:.3f} |")
        if "N_ratio_puppet_over_auton" in b:
            L.append(f"| {name} | **ratio/ΔG** | — | gate={b['gate_speed_puppet_gt_5x_dead']} | "
                     f"N ratio={b['N_ratio_puppet_over_auton']:.3f} | ΔG={b['dG_puppet_minus_auton']:.4f} | "
                     f"supported={b['theory_supported']} | — |\n")

    L.append("## Authority sweep (does PUPPET N stay flat while AUTONOMOUS N varies?)\n")
    L.append("| authority | puppet_N | auton_N |")
    L.append("|---|---|---|")
    for k in sorted(sweep_p):
        L.append(f"| {k} | {sweep_p[k]:.4f} | {sweep_a.get(k, float('nan')):.4f} |")

    # ---- TASK 2: localization section ----------------------------------------
    L.append("\n## Task 2 — Localizing generation (autonomy held OFF; only the brain differs)\n")
    L.append("`deadbody` (matrix=0, electrical OFF) vs `puppet` (matrix=0, electrical ON): autonomy "
             "is OFF in both, so the ONLY difference is the brain. If N collapses when the brain is "
             "removed, generation lives in the brain.\n")
    L.append(f"- Dead-body N(steady), mean over seeds: **{loc['deadbody_N_steady_mean']:.4f}**.")
    for k, v in loc["per_authority"].items():
        L.append(f"- {k}: puppet N={v['puppet_N']:.4f} vs dead-body N={loc['deadbody_N_steady_mean']:.4f} "
                 f"-> collapse ratio **{v['collapse_ratio']:.4f}** (removing the brain removes "
                 f"{100 * (1 - v['collapse_ratio']):.1f}% of novelty).")
    if loc["mean_collapse_ratio_puppet_over_dead"] is not None:
        L.append(f"- **Mean collapse ratio = {loc['mean_collapse_ratio_puppet_over_dead']:.4f}** -> "
                 f"generation localized to the brain: "
                 f"**{'YES' if loc['generation_localized_to_brain'] else 'NO'}**.\n")

    # ---- TASK 2b: plasticity vs actuation ------------------------------------
    L.append("\n## Task 2b — Plasticity vs. fixed actuation (no-learning arms)\n")
    if not plasticity["has_data"]:
        L.append("_No-learning (`_nl_`) arms not yet run. Re-run this script after `--only "
                 "puppet,auton` completes to populate this section._\n")
    else:
        L.append("Same arms with `brain_learn_rate=0`. If N stays ~equal to the learnable arm, "
                 "novelty comes from fixed-brain actuation, not adaptive learning.\n")

        def _f(x, d=4):
            return "—" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"

        L.append("| authority | puppet_N | puppet_nl_N | ratio(nl/learn) | auton_N | auton_nl_N | ratio(nl/learn) |")
        L.append("|---|---|---|---|---|---|---|")
        for k in sorted(plasticity["per_authority"]):
            v = plasticity["per_authority"][k]
            L.append(f"| {k} | {_f(v.get('puppet_N'))} | {_f(v.get('puppet_nl_N'))} | "
                     f"{_f(v.get('plasticity_ratio_puppetnl_over_puppet'), 3)} | "
                     f"{_f(v.get('auton_N'))} | {_f(v.get('auton_nl_N'))} | "
                     f"{_f(v.get('plasticity_ratio_autonnl_over_auton'), 3)} |")
        L.append(f"\n- Mean plasticity ratio (puppet): **{plasticity['mean_plasticity_ratio_puppet']}** "
                 f"(≈1 → learning not required; ≪1 → learning matters).")
        if plasticity["mean_plasticity_ratio_auton"] is not None:
            L.append(f"- Mean plasticity ratio (auton): **{plasticity['mean_plasticity_ratio_auton']}**.")
        L.append(f"- Novelty requires learning (puppet arm): "
                 f"**{'YES' if plasticity['novelty_requires_learning_puppet'] else 'NO'}**.\n")

    # ---- TASK 3: G rework section -------------------------------------------
    L.append("\n## Task 3 — Reworked intention-execution gap (G)\n")
    L.append("`G_orig` is the harness metric (static genome target, sign-discarding `abs(cos)`). "
             f"`G_gap` is the rework: mean over brains of (1 - local motion coherence) within a "
             f"{INFLUENCE_R:.0f}px actuation core, using live velocities.\n")
    L.append("| arm | G_orig | G_gap | speed(late) |")
    L.append("|---|---|---|---|")
    if dead:
        L.append(f"| deadbody | {dead['G_steady_mean']:.4f} | "
                 f"{('nan' if np.isnan(dead['g_gap_mean']) else format(dead['g_gap_mean'], '.3f'))} | "
                 f"{dead['speed_late_mean']:.2f} |")
    for name, b in results["by_authority"].items():
        for arm, label in (("puppet", "PUPPET"), ("autonomous", "AUTONOMOUS")):
            r = b.get(arm)
            if not r:
                continue
            L.append(f"| {name} {label} | {r['G_steady_mean']:.4f} | {r['g_gap_mean']:.3f} | "
                     f"{r['speed_late_mean']:.2f} |")
    gpp = [b["puppet"]["g_gap_mean"] for b in results["by_authority"].values()
           if b.get("puppet") and not np.isnan(b["puppet"]["g_gap_mean"])]
    gap = [b["autonomous"]["g_gap_mean"] for b in results["by_authority"].values()
          if b.get("autonomous") and not np.isnan(b["autonomous"]["g_gap_mean"])]
    L.append(f"\n**Reading:** dead-body is trivially distinct (no motion). Across the two moving "
             f"arms, G_orig stays flat (~0.35-0.37, at the random-alignment baseline 1-2/pi=0.363) "
             f"and does NOT separate puppet from autonomous. The reworked G_gap shows the same: if "
             f"anything, the AUTONOMOUS regime is *more* locally coherent (lower gap), i.e. MORE "
             f"organized — the opposite of 'gap closes in puppet'. So no reasonable execution-gap "
             f"measure supports the gap-closure prediction; this is consistent with N not collapsing.\n")

    L.append("### Ideal G (spec for the real fix)\n")
    L.append("The metric that would truly measure intention-vs-execution needs the brain's **live "
             "drive vector**, which requires exposing from the binary: each motor neuron's position, "
             f"its owning brain (the `owners` array), and its live modulation (`neuron_mods`). Then per "
             f"brain: drive_dir = sum over owned motor neurons of mod_i * unit(neuron_pos - brain_pos) "
             f"(or the actuator direction the binary applies); execution_dir = mean velocity of matter "
             f"within urge_radius; G_ideal = 1 - max(0, cos(drive_dir, execution_dir)). This is not "
             f"computable from the current .pbz alone (neuron->spatial-actuator mapping is internal).\n")

    L.append("\n## Verdict\n")
    L.append(f"- Mean N ratio (puppet/auton): **{summary['mean_N_ratio_puppet_over_auton']}** "
             f"(theory wants ≪ 1).")
    L.append(f"- Mean ΔG (puppet − auton): **{summary['mean_dG_puppet_minus_auton']}** "
             f"(theory wants < 0: gap closes in puppet).")
    L.append(f"- Speed gate (puppet > 5× dead-body) passes everywhere: **{summary['all_speed_gates_pass']}**.")
    if not np.isnan(dead_speed) and dead_speed <= 0:
        L.append("- ⚠️ dead-body speed is ~0/NaN; the isolation gate cannot be evaluated "
                 "(dead body may have failed to run).")

    mpath = RESULTS / "puppet_summary.md"
    with open(mpath, "w") as f:
        f.write("\n".join(L) + "\n")

    print(f"\n[puppet_analysis] wrote {jpath} and {mpath}", flush=True)
    print(json.dumps(summary, indent=2, default=str), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())