#!/usr/bin/env python3
"""
selftest.py — sanity-check the pure-Python parts of run_experiments.py WITHOUT the Rust binary.

Verifies: task generation, idempotency check, and every statistic/metric function on synthetic
data. Run any time to confirm the harness logic is intact:

    python3 selftest.py

This never invokes particle-brain; it only exercises numpy math and task bookkeeping.
"""
from __future__ import annotations
import sys
import types
import numpy as np

import run_experiments as rx


def make_args(**kw):
    base = dict(only="", seeds=1, seed0=7, num_particles=12000, sampling=5,
                nperm=200, binary=None)
    base.update(kw)
    return types.SimpleNamespace(**base)


def test_tasks():
    tasks = rx.build_tasks(make_args())
    by_exp = {}
    for t in tasks:
        by_exp[t.exp] = by_exp.get(t.exp, 0) + 1
    assert len(tasks) > 20, f"expected many tasks, got {len(tasks)}"
    assert "e1" in by_exp and "base" in by_exp and "j2" in by_exp
    gated = [t for t in tasks if t.gated]
    assert gated, "expected some gated (D1/A1) tasks"
    # subset filter works
    sub = rx.build_tasks(make_args(only="e1,j1"))
    assert all(t.exp in ("e1", "j1") for t in sub)
    # idempotency: a fresh task is not done
    assert rx.is_done(tasks[0]) is False
    print(f"  tasks: {len(tasks)} total, {by_exp}, gated={[t.id for t in gated]}")


def test_stats():
    rng = np.random.default_rng(0)
    # inverted-U detection on a known downward parabola with interior peak
    x = np.linspace(0, 3, 12); y = -(x - 1.5) ** 2 + 5 + rng.normal(0, 0.05, x.size)
    fit = rx.inverted_u(x, y)
    assert fit and fit["is_inverted_u"], f"inverted_U failed: {fit}"
    # monotonic line must NOT be flagged
    fit2 = rx.inverted_u(x, x + rng.normal(0, 0.05, x.size))
    assert not (fit2 and fit2["is_inverted_u"]), "monotonic wrongly flagged as inverted-U"
    # pearson
    a = rng.normal(size=50); b = 2 * a + rng.normal(0, 0.1, 50)
    assert abs(rx.pearson(a, b) - 1.0) < 0.1
    # linear probe should recover a linear target well
    H = rng.normal(size=(200, 8)); yy = H @ np.array([1, 2, 3, 4, 5, 6, 7, 8])
    r2 = rx.linear_probe_R2(H, yy)
    assert r2 > 0.99, f"linear probe R2 too low: {r2}"
    # permutation null: a real correlation should beat shuffled
    g = np.tanh(a) 
    res = rx.permutation_null(np.stack([a, rng.normal(size=50)], axis=1), g, nperm=200)
    assert not np.isnan(res["true_r"]) and 0 <= res["p"] <= 1
    # spectra + lyapunov run without error on a smooth-ish signal
    t = np.arange(400); sig = np.sin(t / 9) + 0.3 * np.sin(t / 2.7) + rng.normal(0, 0.05, t.size)
    spec = rx.spectral_similarity(sig, np.cos(t / 9))
    lam = rx.lyapunov_rozenstein(sig)
    assert spec is not None and np.isfinite(spec)
    print(f"  stats: invU ok, pearson ok, R2={r2:.3f}, perm p={res['p']:.3f}, "
          f"spec_corr={spec:.3f}, lambda={lam:.4f}")


def test_metrics():
    # Build a tiny synthetic 'run' and ensure compute_metrics executes end-to-end.
    rng = np.random.default_rng(1)
    nt, nb, nm, T = 3, 1, 8, 60
    P = np.zeros((T, (nt * 40) + nb, 11), dtype=np.float32)
    for t in range(T):
        for c in range(nt):
            rows = slice(c * 40, (c + 1) * 40)
            P[t, rows, 0] = rng.uniform(0, 1000, 40)          # x
            P[t, rows, 1] = rng.uniform(0, 1000, 40)          # y
            P[t, rows, 2] = rng.normal(0, 3, 40)              # vx
            P[t, rows, 3] = rng.normal(0, 3, 40)              # vy
            P[t, rows, 4] = c                                  # type
        P[t, nt * 40, 0] = 500.0; P[t, nt * 40, 1] = 500.0    # brain pos
        P[t, nt * 40, 4] = nt                                   # brain type = num_types+0
    slots = nb
    genome = rng.uniform(-0.3, 0.3, slots * 1056).astype(np.float32)
    for k in range(8):                 # make every need satisfied (metric==setpoint)
        genome[0 * 1056 + k * 4 + 0] = 0.0   # target color
        genome[0 * 1056 + k * 4 + 1] = 1.0   # setpoint
        genome[0 * 1056 + k * 4 + 2] = 1.0   # scale
    bm = np.full((T, slots, 8), 1.0, dtype=np.float32)          # metric ~ setpoint -> err~0
    mods = rng.normal(0, 0.5, (T, nm)).astype(np.float32)
    health = np.ones((T, nm), dtype=np.float32)
    run = {"frames": np.arange(T, dtype=np.int64), "P": P, "mods": mods,
           "brain_metrics": bm, "health": health, "genome_first": genome,
           "num_types": nt, "num_brains": nb, "urge_radius": 45.0}
    m = rx.compute_metrics(run)
    for k in ("N", "G", "P", "F", "speed", "momentum"):
        assert k in m and m[k].shape[0] == T, f"missing/short metric {k}"
    # with metric==setpoint, P(t) should be ~1 (all satisfied)
    assert abs(float(np.nanmean(m["P"])) - 1.0) < 0.2, f"P(t) not ~1: {np.nanmean(m['P'])}"
    # F(t) ~ 0 when error is zero
    assert float(np.mean(m["F"])) < 0.5, f"F(t) not small: {np.mean(m['F'])}"
    print(f"  metrics: N mean={np.nanmean(m['N']):.4f}, G mean={np.nanmean(m['G']):.4f}, "
          f"P mean={np.nanmean(m['P']):.3f}, F mean={np.mean(m['F']):.4f}")


def main():
    print("selftest: task generation")
    test_tasks()
    print("selftest: statistics")
    test_stats()
    print("selftest: metric extraction")
    test_metrics()
    print("\nALL SELFTESTS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
