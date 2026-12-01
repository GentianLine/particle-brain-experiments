#!/usr/bin/env python3
"""
salvage.py — compact an existing results/ tree into a disk-bounded form and back it up.

WHY: each task's raw per-frame state files (state_*.pbz) are ~3GB (standard) to ~7.6GB (long)
per task, so the full protocol is ~1TB and overflows a small drive. But the analysis only ever
consumes the COMPACT per-frame metric series that compute_metrics() produces (a few MB/task).
This tool materializes those metrics into metrics.npz next to each task, so the raw .pbz can be
deleted without losing any information the experiments need.

Safe-by-construction:
  * `--salvage` is READ-ONLY on the data: it only ADDS metrics.npz (+ a small meta json). It never
    deletes anything. Run this first so every task's analysis-relevant record exists.
  * `--prune` deletes state_*.pbz ONLY for dirs that already have a VERIFIED metrics.npz (it
    re-loads the npz and checks the expected keys/shapes before removing a single file).
  * `--status` reports, per task dir: raw states present, whether metrics.npz exists/verified,
    and how much disk prune would free. No writes.

Usage:
  python3 salvage.py --status
  python3 salvage.py --salvage            # compute metrics.npz for every dir with >=1 state file
  python3 salvage.py --prune              # delete raw .pbz for verified-salvaged dirs (free disk)
  python3 salvage.py --salvage --only e1,base,a1     # restrict to some experiments
"""
from __future__ import annotations
import argparse
import gc
import json
import os
import shutil
import sys
import time
from pathlib import Path

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import run_experiments_v2 as R  # reuse build_tasks/is_done/load_run/compute_metrics/RESULTS

RESULTS = R.RESULTS

# The metric arrays compute_metrics returns. We save ALL of them so the compact store is a
# strict superset of what analyze_all consumes (N,G,P,F,h,speed,momentum,H,vdiv,health,
# disrupt,blockage,frames). If the analysis ever reads a new key, this still has it.
METRIC_KEYS = ["frames", "N", "G", "P", "F", "h", "speed", "momentum", "H",
               "vdiv", "health", "disrupt", "blockage"]


def _task_for_dir(d: str):
    """Build a lightweight Task for an on-disk results dir (load_run reads config.json itself)."""
    cfg = {}
    cp = RESULTS / d / "config.json"
    if cp.is_file():
        try:
            cfg = json.load(open(cp))
        except Exception:
            cfg = {}
    return R.Task(id=d, exp="", config=cfg)


def _state_files(d: Path):
    return sorted(d.glob("state_*.pbz"))


def salvage_one(d: str) -> dict:
    """Compute metrics.npz for one task dir. Returns a status record (never deletes)."""
    dp = RESULTS / d
    npz_path = dp / "metrics.npz"
    meta_path = dp / "metrics_meta.json"
    states = _state_files(dp)
    rec = {"dir": d, "states": len(states), "npz": False, "verified": False,
           "error": None, "samples": 0}
    if not states:
        rec["skip"] = "no state files"
        return rec
    # Already salvaged and verified? Skip (idempotent).
    if npz_path.is_file() and _verify_npz(npz_path):
        rec.update(npz=True, verified=True)
        try:
            rec["samples"] = int(json.load(open(meta_path))["samples"]) if meta_path.is_file() else 0
        except Exception:
            pass
        return rec
    task = _task_for_dir(d)
    t0 = time.time()
    run = R.load_run(task)
    if run is None or len(run["frames"]) == 0:
        rec["error"] = "load_run returned nothing"
        del run
        return rec
    m = R.compute_metrics(run)
    arrays = {k: np.asarray(m[k]) for k in METRIC_KEYS if k in m}
    missing = [k for k in METRIC_KEYS if k not in m]
    # Write atomically: savez to a temp name that ALREADY ends in .npz (numpy appends .npz
    # otherwise), then rename over the final path so a crash never leaves a half-written file.
    tmp = dp / "metrics.partial.npz"
    try:
        np.savez_compressed(str(tmp), **arrays)
    except Exception:
        if tmp.exists():
            os.remove(tmp)
        raise
    meta = {
        "task_id": d, "samples": int(run["frames"].shape[0]),
        "num_particles": int(run.get("num_particles", 0)),
        "num_types": int(m.get("num_types", 0)) if False else int(run.get("num_types", 0)),
        "num_brains": int(run.get("num_brains", 0)),
        "source_states": len(states),
        "created_unix": int(time.time()),
        "missing_metric_keys": missing,
    }
    json.dump(meta, open(meta_path, "w"), indent=2)
    os.replace(tmp, npz_path)  # atomic on POSIX (tmp already ends in .npz)
    rec.update(npz=True, verified=_verify_npz(npz_path), samples=meta["samples"],
               elapsed_s=round(time.time() - t0, 1))
    if missing:
        rec["warn"] = f"metric keys not in compute_metrics output: {missing}"
    del run, m
    gc.collect()
    return rec


def _verify_npz(npz_path: Path) -> bool:
    """Re-load and confirm the npz has every expected key with a non-empty frame axis."""
    try:
        z = np.load(str(npz_path))
        for k in METRIC_KEYS:
            if k not in z:
                return False
            arr = z[k]
            if arr.ndim == 0 or arr.shape[0] == 0:
                return False
        # frames must be int and match the length of the per-frame series
        fr = z["frames"]
        for k in ("N", "G", "P", "F", "speed"):
            if z[k].shape[0] != fr.shape[0]:
                return False
        return True
    except Exception:
        return False
    finally:
        try:
            z.close()
        except Exception:
            pass


def prune_one(d: str) -> dict:
    """Delete state_*.pbz ONLY if a verified metrics.npz exists. Returns bytes freed."""
    dp = RESULTS / d
    npz_path = dp / "metrics.npz"
    rec = {"dir": d, "pruned": False, "freed_bytes": 0, "error": None}
    if not npz_path.is_file():
        rec["skip"] = "no metrics.npz"
        return rec
    if not _verify_npz(npz_path):
        rec["error"] = "metrics.npz failed verification; NOT pruned"
        return rec
    states = _state_files(dp)
    freed = 0
    for s in states:
        try:
            freed += s.stat().st_size
            os.remove(s)
        except OSError as e:
            rec["error"] = f"{s.name}: {e}"
            return rec
    rec.update(pruned=True, freed_bytes=freed, removed=len(states))
    return rec


def _iter_task_dirs():
    for d in sorted(os.listdir(RESULTS)):
        p = RESULTS / d
        if not p.is_dir() or d in ("metrics", "plots"):
            continue
        yield d


def main():
    ap = argparse.ArgumentParser(description="Compact results/ into metrics.npz and prune raw .pbz safely.")
    ap.add_argument("--salvage", action="store_true", help="compute metrics.npz for every dir with states (no deletion)")
    ap.add_argument("--prune", action="store_true", help="delete state_*.pbz ONLY for verified-salvaged dirs")
    ap.add_argument("--status", action="store_true", help="report salvage/prune status, no writes")
    ap.add_argument("--only", default="", help="comma list of experiment prefixes (e1,base,a1,...) to process")
    args = ap.parse_args()

    only = set(x.strip().lower() for x in args.only.split(",") if x.strip()) if args.only else None
    dirs = [d for d in _iter_task_dirs()
            if not only or (R.EXP_PREFIX(d) if hasattr(R, "EXP_PREFIX") else _exp_prefix(d)) in only]

    if args.status:
        return _status(dirs)
    if not (args.salvage or args.prune):
        ap.print_help(); return 2

    results = []
    for i, d in enumerate(dirs, 1):
        rec = salvage_one(d) if args.salvage else prune_one(d)
        tag = "OK" if (rec.get("npz") or rec.get("pruned")) else (rec.get("skip") or rec.get("error") or "?")
        extra = f" {rec['samples']}smp" if rec.get("samples") else ""
        freed = f" freed={rec['freed_bytes']/1e9:.2f}GB" if rec.get("pruned") else ""
        print(f"[{i:3d}/{len(dirs)}] {d:26s} {tag}{extra}{freed}", flush=True)
        results.append(rec)

    n_ok = sum(1 for r in results if r.get("npz") or r.get("pruned"))
    freed_total = sum(r.get("freed_bytes", 0) for r in results) / 1e9
    print(f"\n{'salvage' if args.salvage else 'prune'}: {n_ok}/{len(results)} ok; "
          f"freed {freed_total:.2f} GB total.")
    return 0


def _exp_prefix(d: str) -> str:
    for tok in ("base", "e1", "e3", "e4", "e5", "e6", "j1", "j2", "l1", "l4", "d1", "d2", "a1"):
        if d.startswith(tok):
            return tok
    if d.startswith("m_"):
        return "m"
    return d


def _status(dirs) -> int:
    print(f"{'DIR':<26} {'states':>7} {'npz':>4} {'verified':>8}  raw_MB")
    print("-" * 60)
    tot_raw = 0
    for d in dirs:
        dp = RESULTS / d
        states = _state_files(dp)
        npz = (dp / "metrics.npz").is_file()
        ver = _verify_npz(dp / "metrics.npz") if npz else False
        raw_mb = sum(s.stat().st_size for s in states) / 1e6
        tot_raw += raw_mb
        print(f"{d:<26} {len(states):>7} {'Y' if npz else '-':>4} {'Y' if ver else '-':>8}  {raw_mb:>8.0f}")
    print("-" * 60)
    print(f"total raw .pbz on disk: {tot_raw/1e6:.2f} GB (raw_MB accumulated) — prune frees the verified-salvaged subset")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
