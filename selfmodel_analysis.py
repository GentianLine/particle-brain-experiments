"""Self-modeling analyses (D1/A1/A3/D2/L1) + temporal readouts, for run_experiments.analyze_all.

Kept in its own module so the main harness stays small. Pure functions: each takes the
`per_task` dict (id -> {"status","metrics","task"}) and returns a dict of verdict ENTRIES to be
merged into summary["verdicts"]. Only dependency is numpy; plotting uses HAVE_MPL passed in.

The per-frame disruption/blockage flags come from m["disrupt"] / m["blockage"] (logged by the
binary via C8; older files default them to 0).
"""
import math
import numpy as np


def _timeseries(PLOTS, HAVE_MPL, name, series_dict, xl, yl):
    """Overlay multiple time series (dict: label -> 1-D array) for temporal readouts (H4/H6)."""
    import matplotlib
    matplotlib.use("Agg")
    if not HAVE_MPL or not series_dict:
        return
    try:
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(7, 4))
        for label, arr in series_dict.items():
            a = np.asarray(arr, float)
            t = np.arange(a.shape[0])
            if a.shape[0] > 300:
                idx = np.linspace(0, a.shape[0] - 1, 300).astype(int)
                ax.plot(t[idx], a[idx], label=label)
            else:
                ax.plot(t, a, label=label)
        ax.set_xlabel(xl); ax.set_ylabel(yl); ax.set_title(name); ax.legend(fontsize=8)
        fig.tight_layout(); fig.savefig(PLOTS / f"{name}.png", dpi=110); plt.close(fig)
    except Exception:
        pass


def _event_spans(mask):
    spans = []; s = None
    for i, v in enumerate(mask):
        if v and s is None:
            s = i
        elif not v and s is not None:
            spans.append((s, i)); s = None
    if s is not None:
        spans.append((s, len(mask)))
    return spans


def t_reengage(P, active, pre_win=40, recov_frac=0.9, max_wait=None):
    """D1: mean re-engagement time after an event window ends (frames until P returns to
    >= recov_frac * pre-event baseline). Returns (mean_T, n_events, list_of_Ts) or NaN."""
    P = np.asarray(P, float); active = np.asarray(active, float)
    T = min(P.shape[0], active.shape[0]); P, active = P[:T], (active[:T] > 0.5)
    if max_wait is None:
        max_wait = int(0.25 * T)
    ts = []
    for (s, e) in _event_spans(active):
        pre = P[max(0, s - pre_win):s]; pre = pre[~np.isnan(pre)]
        if not pre.size:
            continue
        base = float(np.mean(pre))
        if not np.isfinite(base) or abs(base) < 1e-9:
            continue
        rec = None
        for t in range(e, min(T, e + max_wait)):
            pv = P[t]
            if not np.isnan(pv) and pv >= recov_frac * base:
                rec = t - e; break
        if rec is not None:
            ts.append(rec)
    if not ts:
        return float("nan"), 0, []
    return float(np.mean(ts)), len(ts), ts


def late_mean(m, key, frac=0.30):
    """Mean of the last `frac` of a series (ignoring NaN) — for LATE-behaviour readouts."""
    a = np.asarray(m[key], float)
    seg = a[int((1.0 - frac) * a.shape[0]):]; seg = seg[~np.isnan(seg)]
    return float(np.mean(seg)) if seg.size else float("nan")


def repertoire_diversity(P, n_clusters=6, min_cluster_frac=0.05):
    """D2/C9: behavioural repertoire diversity = number of STABLE clusters in matter velocity.

    P is a (T, N, 11) position/velocity window; gathers finite (vx,vy) vectors, runs a
    deterministic k-means, and returns the count of clusters holding >= min_cluster_frac of the
    points (a 'stable' repertoire element). Higher = more distinct action strategies in use.
    """
    P = np.asarray(P, float)
    vx = P[:, :, 2]; vy = P[:, :, 3]
    vecs = np.concatenate([vx.reshape(-1, 1), vy.reshape(-1, 1)], axis=1)
    vecs = vecs[np.isfinite(vecs).all(axis=1)]
    if vecs.shape[0] < max(30, n_clusters * 5):
        return float("nan")
    rng = np.random.default_rng(0)
    idx = rng.choice(vecs.shape[0], size=n_clusters, replace=False)
    C = vecs[idx].copy()
    for _ in range(15):
        d = ((vecs[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
        assign = d.argmin(axis=1)
        newC = np.array([vecs[assign == c].mean(axis=0) if (assign == c).any() else C[c]
                         for c in range(n_clusters)])
        if np.allclose(newC, C):
            break
        C = newC
    d = ((vecs[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
    assign = d.argmin(axis=1)
    counts = np.bincount(assign, minlength=n_clusters) / vecs.shape[0]
    return float((counts >= min_cluster_frac).sum())


def _cond(per_task, exp, level_key=None, level=None):
    """List of (metrics, task) for a given exp, optionally filtered by params[level_key]==level."""
    out = []
    for v in per_task.values():
        if v.get("status") != "ok" or v["task"].exp != exp:
            continue
        if level_key is not None and v["task"].params.get(level_key) != level:
            continue
        out.append((v["metrics"], v["task"]))
    return out


def _pearson(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    m = ~(np.isnan(x) | np.isnan(y))
    if m.sum() < 3:
        return float("nan")
    return float(np.corrcoef(x[m], y[m])[0, 1])


def analyze_d1(per_task):
    """D1: self-model amplifies drive persistence.
    Primary: T_reengage after DAMAGE events (common perturbation across all three disruption
    levels) should RISE with disruption. Secondary: T_reengage after DISRUPTION windows (the
    self-model knock-out; uses the C8 disrupt flag) = 'recovery after the self-model is restored'.
    Returns verdict entry or None."""
    levels = {}
    for lvl in (0, 1, 2):
        runs = _cond(per_task, "d1", "disrupt_level", lvl)
        trs_dmg, trs_dis = [], []
        for m, t in runs:
            dmg = (m["health"] < 0.5).any(axis=1)
            mt, ne, _ = t_reengage(m["P"], dmg)
            if not np.isnan(mt):
                trs_dmg.append((mt, ne))
            dis = m["disrupt"] > 0.5
            if len(_event_spans(dis)):
                mt2, ne2, _ = t_reengage(m["P"], dis)
                if not np.isnan(mt2):
                    trs_dis.append((mt2, ne2))
        entry = {"n_runs": len(runs)}
        if trs_dmg:
            entry["T_reengage_after_damage"] = float(np.mean([x[0] for x in trs_dmg]))
            entry["n_damage_events"] = int(sum(x[1] for x in trs_dmg))
        if trs_dis:
            entry["T_reengage_after_disruption"] = float(np.mean([x[0] for x in trs_dis]))
            entry["n_disruption_events"] = int(sum(x[1] for x in trs_dis))
        levels[lvl] = entry
    if len(levels) < 2:
        return None
    lvls = sorted(levels)
    finite = [levels[l].get("T_reengage_after_damage", float("nan")) for l in lvls]
    finite = [v for v in finite if not np.isnan(v)]
    monotone_up = bool(all(b > a for a, b in zip(finite, finite[1:]))) if len(finite) >= 2 else False
    return {"D1_drive_persistence": {
        "by_disrupt_level": {str(l): levels[l] for l in lvls},
        "pass": bool(monotone_up and (finite[-1] > finite[0])),
        "note": ("Pass if T_reengage after damage RISES monotonically with disruption level (self-model "
                 "amplifies drive persistence). Secondary: T_reengage_after_disruption = recovery "
                 "after the self-model is restored (C8 disrupt flag).")}}



def _report_dyn(m):
    hsum = np.nanmean(m["h"], axis=1); mom = m["momentum"]
    mm = ~(np.isnan(hsum) | np.isnan(mom))
    return _pearson(hsum[mm], mom[mm]) if mm.sum() >= 3 else float("nan")


def analyze_a1(per_task):
    """A1: disruption changes the report, not dynamics. Disrupted (a1) vs intact (base): does
    report-dynamics coupling drop MORE than behavior degrades? Returns verdict entry or None."""
    a1_runs = _cond(per_task, "a1"); base_runs = _cond(per_task, "base")
    if not a1_runs or not base_runs:
        return None
    cd = float(np.mean([abs(_report_dyn(m)) for m, _ in a1_runs]))
    cc = float(np.mean([abs(_report_dyn(m)) for m, _ in base_runs]))
    bd = float(np.nanmean([_steady(m) for m, _ in a1_runs]))
    bc = float(np.nanmean([_steady(m) for m, _ in base_runs]))
    report_deg = (1 - cd / max(cc, 1e-9)) if cc else float("nan")
    behav_deg = (1 - bd / max(bc, 1e-9)) if bc else float("nan")
    return {"A1_report_not_dynamics": {
        "coupling_control": cc, "coupling_disrupted": cd,
        "behavior_control": bc, "behavior_disrupted": bd,
        "report_degradation": report_deg, "behavior_degradation": behav_deg,
        "pass": bool(not np.isnan(report_deg) and not np.isnan(behav_deg) and report_deg > behav_deg),
        "note": ("Pass if report-dynamics coupling degrades MORE than behavior (dissociation). If both "
                 "collapse together the self-model and motor are NOT separable at this complexity — "
                 "a valued finding (theory §5.2/§8).")}}


def _steady(m):
    a = np.asarray(m["P"], float); seg = a[int(0.3 * a.shape[0]):]; seg = seg[~np.isnan(seg)]
    return float(np.mean(seg)) if seg.size else float("nan")


def _overreport(m):
    """A3: mean |h| in low-G (quiet) vs high-G (active) domains. Returns (low, high)."""
    hsum = np.abs(np.nanmean(m["h"], axis=1)); g = m["G"]
    mm = ~(np.isnan(hsum) | np.isnan(g))
    if mm.sum() < 20:
        return float("nan"), float("nan")
    gs, hs = g[mm], hsum[mm]; med = float(np.median(gs))
    low, high = hs[gs <= med], hs[gs > med]
    if low.size == 0 or high.size == 0:
        return float("nan"), float("nan")
    return float(np.mean(low)), float(np.mean(high))


def analyze_a3(per_task):
    """A3: disruption over-reports in quiet domains. Disrupted (a1) vs intact (base)."""
    a1_runs = _cond(per_task, "a1"); base_runs = _cond(per_task, "base")
    if not a1_runs or not base_runs:
        return None
    lo_d = float(np.nanmean([_overreport(m)[0] for m, _ in a1_runs]))
    hi_d = float(np.nanmean([_overreport(m)[1] for m, _ in a1_runs]))
    lo_c = float(np.nanmean([_overreport(m)[0] for m, _ in base_runs]))
    hi_c = float(np.nanmean([_overreport(m)[1] for m, _ in base_runs]))
    infl_lo = (lo_d / max(lo_c, 1e-9)) if lo_c else float("nan")
    infl_hi = (hi_d / max(hi_c, 1e-9)) if hi_c else float("nan")
    return {"A3_overreport_quiet": {
        "lowG_report_ctrl": lo_c, "lowG_report_disrupt": lo_d,
        "highG_report_ctrl": hi_c, "highG_report_disrupt": hi_d,
        "inflation_lowG": infl_lo, "inflation_highG": infl_hi,
        "pass": bool(not np.isnan(infl_lo) and not np.isnan(infl_hi) and infl_lo > infl_hi),
        "note": ("Pass if the disrupted report inflates MORE in quiet (low-G) domains than active ones "
                 "(asymmetric over-reporting, §8.3). If disruption SILENCES the report instead "
                 "(under-reporting), this FAILS -> the analog here is loss, not delusional misattribution.")}}


def _post_blockage_R(m):
    """D2: mean velocity-direction-entropy proxy over a post-blockage window (120 frames)."""
    blk = m["blockage"] > 0.5; spans = _event_spans(blk)
    if not spans:
        return float("nan")
    vals = []
    for (s, e) in spans:
        win = m["vdiv"][e:e+120]; win = win[~np.isnan(win)]
        if win.size >= 10: vals.append(float(np.mean(win)))
    return float(np.mean(vals)) if vals else float("nan")


def analyze_d2(per_task):
    """D2: self-model amplifies flexibility under blockage. Intact (no disruption) vs disrupted:
    repertoire R after blockage should be HIGHER when the self-model is intact."""
    d2_intact = _cond(per_task, "d2", "disrupt", 0); d2_disrupt = _cond(per_task, "d2", "disrupt", 1)
    if not d2_intact or not d2_disrupt:
        return None
    Ri_list = [r for r in (_post_blockage_R(m) for m, _ in d2_intact) if not np.isnan(r)]
    Rd_list = [r for r in (_post_blockage_R(m) for m, _ in d2_disrupt) if not np.isnan(r)]
    if not Ri_list or not Rd_list:
        return None
    Ri, Rd = float(np.mean(Ri_list)), float(np.mean(Rd_list))
    return {"D2_flexibility_blockage": {
        "R_intact": Ri, "R_disrupted": Rd,
        "pass": bool(Ri > Rd * 1.1),
        "note": ("Pass if behavioural repertoire diversity is HIGHER with an intact self-model after "
                 "blockage (flexibility); lower when disrupted -> the self-model amplifies flexibility.")}}


def analyze_l1(per_task):
    """L1: causal intervention — one-shot latent kick; does its effect on dynamics decay (corrected)
    or persist? Within-run measurement around the configured perturbation frame."""
    l1_runs = _cond(per_task, "l1")
    if not l1_runs:
        return None
    results = []
    for m, t in l1_runs:
        sp = m["speed"]; T = sp.shape[0]; kp = int(0.33 * T)
        pre = sp[max(0, kp - 40):kp]; pre = pre[~np.isnan(pre)]
        if not pre.size:
            continue
        base_sp = float(np.mean(pre))
        dev = [abs(sp[kp + i] - base_sp) for i in range(min(60, T - kp)) if not np.isnan(sp[kp + i])]
        if len(dev) < 10:
            continue
        early, late = float(np.mean(dev[:5])), float(np.mean(dev[-10:]))
        results.append({"kick_frame": int(kp), "early_dev": early, "late_dev": late,
                        "decay_frac": (early - late) / max(early, 1e-9)})
    if not results:
        return None
    mean_decay = float(np.mean([r["decay_frac"] for r in results]))
    return {"L1_causal_intervention": {
        "results": results, "mean_decay_frac": mean_decay,
        "pass": bool(mean_decay > 0.3),
        "note": ("Pass if the latent kick's effect on dynamics decays (self-corrected) within ~60 frames. "
                 "If it persists, the net has no corrective latent dynamics. (Feed-forward analog: "
                 "expect weak/absent correction.)")}}


def analyze_m(per_task):
    """M: Metabolic behavioral-diversity × constraint interaction (morphological limit test).

    Primary test: does the effect of food scarcity on G depend on neurons-per-brain?
    Prediction: constraint hurts small brains more than large brains.
    
    The 'brain size' axis is really 'behavioral diversity': more motor/sense neurons per brain
    means more I/O channels (more possible actions) but a smaller hidden layer H (due to the
    fixed WEIGHT_BUDGET=1024). So this tests whether having MORE behavioral options helps
    under morphological constraint, not whether deeper reasoning helps.
    
    Requires M-family tasks with params {brain_size (label), motor_per_brain, constraint}.
    Returns verdict entry or None if insufficient data.
    """
    m_runs = _cond(per_task, "m")
    if len(m_runs) < 4:
        return None

    from collections import defaultdict
    # Brain size ordering: tiny < std < med < large
    size_order = {"tiny": 0, "std": 1, "med": 2, "large": 3}
    
    grid = defaultdict(list)  # (brain_label, constraint) -> list of {G, N, speed}
    for m, t in m_runs:
        bs = t.params.get("brain_size")
        cl = t.params.get("constraint", "unknown")
        if bs is None or bs not in size_order:
            continue
        g_val = late_mean(m, "G")
        n_val = late_mean(m, "N")
        sp_val = late_mean(m, "speed")
        grid[(bs, cl)].append({"G": g_val, "N": n_val, "speed": sp_val})

    if not grid:
        return None

    brain_sizes = sorted(set(bs for bs, _ in grid.keys()), key=lambda x: size_order.get(x, 99))
    constraints = sorted(set(cl for _, cl in grid.keys()))
    if len(brain_sizes) < 2 or len(constraints) < 2:
        return None

    # Build interaction tables
    g_table, n_table, sp_table = {}, {}, {}
    for bs in brain_sizes:
        for cl in constraints:
            vals_g = [v["G"] for v in grid.get((bs, cl), []) if not np.isnan(v["G"])]
            vals_n = [v["N"] for v in grid.get((bs, cl), []) if not np.isnan(v["N"])]
            vals_sp = [v["speed"] for v in grid.get((bs, cl), []) if not np.isnan(v["speed"])]
            g_table[(bs, cl)] = float(np.mean(vals_g)) if vals_g else float("nan")
            n_table[(bs, cl)] = float(np.mean(vals_n)) if vals_n else float("nan")
            sp_table[(bs, cl)] = float(np.mean(vals_sp)) if vals_sp else float("nan")

    # Interaction: constraint effect (high - low) per brain size
    c_levels = [c for c in constraints if c in ("low", "high")]
    if len(c_levels) < 2:
        return None
    lo, hi = c_levels[0], c_levels[-1]
    
    constraint_effects_g = {}
    n_collapse = {}
    speed_drop = {}
    for bs in brain_sizes:
        g_lo = g_table.get((bs, lo), float("nan"))
        g_hi = g_table.get((bs, hi), float("nan"))
        if not (np.isnan(g_lo) or np.isnan(g_hi)):
            constraint_effects_g[bs] = g_hi - g_lo
        n_lo = n_table.get((bs, lo), float("nan"))
        n_hi = n_table.get((bs, hi), float("nan"))
        if not (np.isnan(n_lo) or np.isnan(n_hi)) and n_lo > 0.1:
            n_collapse[bs] = (n_hi - n_lo) / n_lo
        else:
            n_collapse[bs] = float("nan")
        sp_lo = sp_table.get((bs, lo), float("nan"))
        sp_hi = sp_table.get((bs, hi), float("nan"))
        if not (np.isnan(sp_lo) or np.isnan(sp_hi)) and sp_lo > 1.0:
            speed_drop[bs] = (sp_hi - sp_lo) / sp_lo
        else:
            speed_drop[bs] = float("nan")

    # Key test: does constraint effect correlate with brain size?
    # If hypothesis holds: larger brains have SMALLER constraint effect (more robust)
    # i.e., correlation between size_order and constraint_effect should be NEGATIVE.
    if len(constraint_effects_g) >= 3:
        bs_numeric = np.array([size_order.get(bs, 99) for bs in constraint_effects_g], float)
        eff_arr = np.array(list(constraint_effects_g.values()), float)
        interaction_r = _pearson(bs_numeric, eff_arr)
    else:
        interaction_r = float("nan")

    # Pass: negative correlation (bigger brains more robust) with at least 3 data points
    pass_ = bool(not np.isnan(interaction_r) and interaction_r < -0.3 and len(constraint_effects_g) >= 3)

    return {"M_metabolic_complexity": {
        "G_table": {f"{bs}/{cl}": g_table.get((bs, cl), float("nan"))
                    for bs in brain_sizes for cl in constraints},
        "N_table": {f"{bs}/{cl}": n_table.get((bs, cl), float("nan"))
                    for bs in brain_sizes for cl in constraints},
        "constraint_effect_G": constraint_effects_g,
        "N_collapse_frac": n_collapse,
        "speed_drop_frac": speed_drop,
        "interaction_r": interaction_r,
        "n_runs_total": len(m_runs),
        "pass": pass_,
        "note": ("Pass if food-constraint effect on G is STRONGER for smaller brains "
                 "(negative corr between brain_size and constraint_effect). Tests whether more "
                 "behavioral diversity (more motor/sense neurons per brain) helps under "
                 "morphological constraint. NOTE: this axis tests behavioral breadth, not depth "
                 "(WEIGHT_BUDGET=1024 means more neurons → smaller hidden layer H).")}}


def _steady(m: dict, key: str, frac: float = 0.3) -> float:
    """Late-window mean of a metric series (ignoring NaN). Local copy so this module stays standalone."""
    a = np.asarray(m[key], float)
    seg = a[int((1.0 - frac) * a.shape[0]):]
    seg = seg[~np.isnan(seg)]
    return float(np.mean(seg)) if seg.size else float("nan")


def analyze_puppet(per_task):
    """PP / H3 (REDESIGNED): does removing body autonomy (a gapless MOVING puppet) reduce novelty?

    Compare steady N of `puppet` (matter_rule_scale=0, brain ON) vs `auton` (matter_rule_scale=1,
    brain ON) at IDENTICAL authority. The gate is speed isolation: the puppet must be clearly moving
    (>> the frozen `deadbody` arm) yet a fraction of autonomous activity - proving we isolated
    autonomy, not all motion. If N_auton > N_puppet while both move, autonomy is doing something;
    if N is the same, autonomy does not generate novelty (confounded by the speed difference,
    which is reported alongside so it can be judged).
    Returns a verdict entry or None.
    """
    from collections import defaultdict
    pupN = defaultdict(list); autN = defaultdict(list)
    pupS = defaultdict(list); autS = defaultdict(list)
    for m, t in _cond(per_task, "puppet"):
        a = t.params.get("authority"); pupN[a].append(_steady(m, "N")); pupS[a].append(_steady(m, "speed"))
    for m, t in _cond(per_task, "auton"):
        a = t.params.get("authority"); autN[a].append(_steady(m, "N")); autS[a].append(_steady(m, "speed"))
    deadS = [_steady(m, "speed") for m, _ in _cond(per_task, "deadbody")]
    if not pupN or not autN:
        return None
    common = sorted(set(pupN) & set(autN), reverse=True)
    if not common:
        return None
    prim = common[0]   # highest shared authority

    def _mean(xs):
        xs = [x for x in xs if not np.isnan(x)]
        return float(np.mean(xs)) if xs else float("nan")

    Np, Na = _mean(pupN[prim]), _mean(autN[prim])
    sp_pup, sp_aut = _mean(pupS[prim]), _mean(autS[prim])
    sp_dead = _mean(deadS)
    iso_ok = (not np.isnan(sp_dead)) and (sp_pup > 5 * max(sp_dead, 1e-6)) and (sp_aut > 2 * sp_pup)
    n_ratio = Na / Np if Np > 1e-9 else float("inf")
    # gap: expect G_auton > G_puppet (removing autonomy closes the intention-execution gap)
    allG_pup = [_steady(m, "G") for m, _ in _cond(per_task, "puppet")]
    allG_aut = [_steady(m, "G") for m, _ in _cond(per_task, "auton")]
    Gp, Ga = _mean(allG_pup), _mean(allG_aut)
    # pass: autonomy raises novelty while isolation holds (both regimes genuinely moving)
    passed = bool(iso_ok and not np.isnan(Na) and not np.isnan(Np) and Na > 1.2 * Np)
    note = ("PASS if, at equal authority, the gapless MOVING puppet has LOWER steady novelty than "
           "the autonomous body (autonomy is generative). Gate: speed_puppet >> frozen deadbody but "
           "<< autonomous (isolation). n_ratio=N_auton/N_puppet; speed ratio reported so a large "
           "speed gap can be judged as a possible activity confound.")
    return {"PP_puppet_autonomy": {
        "authority": prim,
        "N_puppet": Np, "N_autonomous": Na, "N_ratio_auton_over_puppet": n_ratio,
        "speed_puppet": sp_pup, "speed_autonomous": sp_aut, "speed_deadbody": sp_dead,
        "G_puppet": Gp, "G_autonomous": Ga, "gap_closed_under_puppet": (Ga - Gp) if not (np.isnan(Ga) or np.isnan(Gp)) else float("nan"),
        "isolation_ok": bool(iso_ok),
        "pass": passed,
        "note": note,
    }}


def run_selfmodel(per_task):
    """Run all self-modeling analyses; return a dict of verdict entries to merge into summary."""
    out = {}
    for fn in (analyze_d1, analyze_a1, analyze_a3, analyze_d2, analyze_l1, analyze_m, analyze_puppet):
        try:
            r = fn(per_task)
        except Exception as e:  # never let one analysis kill the whole run
            r = {fn.__name__: {"error": str(e), "pass": None}}
        if r:
            out.update(r)
    return out
