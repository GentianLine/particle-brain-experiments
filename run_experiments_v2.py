#!/usr/bin/env python3
"""
run_experiments_v2.py — missing-first, parallel, screenshot-capturing harness for Somatic Coupling.

Tests the falsifiable claims in:
  - docs/theory/somatic-coupling-final-v2.md  (Part IV: H1-H6, J1-J2, D1-D2, A1-A3)
  - docs/thought-experiment-stabilization-latent-space.md  (latent battery L0-L4)

Design doc: docs/experiments/somatic-coupling-experiment-design.md

v2 CHANGES (this is a copy of run_experiments.py; the original is untouched):
  * MISSING-FIRST: tasks whose outputs are incomplete/absent (is_done == False) are scheduled before
    already-complete ones, so a bounded run fills the gaps first. `--status` prints a per-experiment
    completion table (done/total + which ids are missing) without running anything.
  * PARALLEL: up to `--parallel N` simulations run concurrently (default 2). The GPU does the
    per-frame hot path; rayon only handles low-frequency lifecycle/capture sync, so 2 concurrent sims
    use idle cores with little wall-clock loss. Per-sim RAYON threads are auto-divided by N.
  * KEY-FRAME SCREENSHOTS: each sim renders offscreen PNGs at "key points" (start/end + quartiles,
    plus event frames such as L1's latent-perturb frame) into <task>/screenshots/, and writes a
    keyframes.json manifest. Disable with --no-screenshots; size via --screenshot-size. Requires the
    gpu build (the binary must expose --key-frames).

It orchestrates the headless `particle-brain` CLI (see particle-brain/README.md) and then parses the
`.pbz`/telemetry outputs to compute the theory's quantities (N, G, P, F, latent h(t), T_reengage,
repertoire R) and run the statistical tests. It is:

  * IDEMPOTENT / rerun-safe: a task is skipped if its outputs already exist and are complete.
    (GPU drops pure bit-determinism — allowed ordering/atomic jitter — so idempotency is by output
    existence + completeness, NOT by hash; reruns remain safe.)
  * TIME-BOUNDED: calibration estimates total cost; a watchdog stops starting new tasks after a budget.
  * RESOURCE-CAPPED: sets RAYON_NUM_THREADS to cap the CPU-side (rayon) work — on the gpu backend that's
    only the low-frequency lifecycle/capture sync (the per-frame hot path runs on the GPU); on cpu it's all.

Backend: the harness drives a headless `particle-brain` binary. Choose with --backend {gpu,cpu} (default gpu):
  * gpu — invokes `particle-brain run --gpu ...`, the M-G4 GPU orchestrator (spatial hash + force pass +
    integration + brain math offloaded to WGSL compute). Requires a binary built WITH the `gpu` feature
    AND with M-G4 wired in. This is the default: the per-frame hot path is what the experiments measure.
  * cpu — invokes the original CPU (rayon) `particle-brain run ...` path (reference / pre-M-G4 fallback).

The data-file layout (.pbz / telemetry.csv / manifest.json) is identical across backends, so all analysis
below is unchanged regardless of backend.

The Rust binary must be built first; this script does NOT build it by default but can, with --build:
    cd particle-brain && cargo build --release --features gpu     # for --backend gpu  (needs `cargo` on PATH)
    cd particle-brain && cargo build --release                    # for --backend cpu
(or pass --binary / $PB_BINARY). With --build the script runs the matching cargo command itself.

Usage:
  python3 run_experiments.py --estimate                          # cost estimate only (uses selected backend)
  python3 run_experiments.py --backend gpu --time-budget-min 360 --max-threads 8
  python3 run_experiments.py --build --only e1,j1               # build with --features gpu, then run a subset
  python3 run_experiments.py --analyze-only                     # parse+analyze existing results/
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

# ----------------------------------------------------------------------------
# numpy is required for analysis; matplotlib optional.
try:
    import numpy as np
except Exception:  # pragma: no cover
    np = None
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    HAVE_MPL = True
except Exception:
    HAVE_MPL = False

# Self-modeling analyses (D1/A1/A3/D2/L1) + temporal helpers live in a sibling module.
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import selfmodel_analysis as _sm

# ----------------------------------------------------------------------------
# Paths
SCRIPT_DIR = Path(__file__).resolve().parent          # <repo>/experiments (or nested one level deeper)
# The repo root is whichever ancestor actually contains the particle-brain crate
# (layout drift: experiments/ may sit directly under sandbox/ or one level deeper).
def _find_repo_root() -> Path:
    for cand in (SCRIPT_DIR.parent, SCRIPT_DIR.parent.parent):
        if (cand / "particle-brain" / "Cargo.toml").is_file():
            return cand
    return SCRIPT_DIR.parent

REPO_ROOT = _find_repo_root()
RESULTS = SCRIPT_DIR / "results"
METRICS = RESULTS / "metrics"
PLOTS = RESULTS / "plots"


def find_binary(override: str | None) -> Path | None:
    cands = []
    if override:
        cands.append(Path(override))
    env = os.environ.get("PB_BINARY")
    if env:
        cands.append(Path(env))
    cands += [
        REPO_ROOT / "particle-brain" / "target" / "release" / "particle-brain",
        REPO_ROOT / "particle-brain" / "target" / "debug" / "particle-brain",
        Path("particle-brain") / "target" / "release" / "particle-brain",
    ]
    for c in cands:
        if c and Path(c).is_file():
            return Path(c)
    return None


# GPU backend knobs. M-G4 wires the GPU orchestrator into `particle-brain run --gpu`.
# If that flag is renamed/changed when M-G4 lands, adjust here (one place).
GPU_RUN_FLAG = "--gpu"
CARGO_BUILD_FEATURES_GPU = "gpu"


def binary_supports_gpu(binary: Path) -> bool:
    """True if this binary's `run` subcommand accepts the LEGACY `--gpu` flag.

    NOTE on CLI evolution: current builds make GPU the DEFAULT run mode and no longer accept
    a `--gpu` flag (older binaries do). We probe so we only pass `--gpu` when it is supported,
    which keeps both old and new binaries working. A binary without the flag still runs on the
    GPU when it was built with the `gpu` feature (the default).
    """
    try:
        r = subprocess.run([str(binary), "run", "--help"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        text = (r.stdout + r.stderr).decode(errors="ignore")
        return GPU_RUN_FLAG in text
    except Exception:
        return False


def build_binary(gpu: bool) -> bool:
    """Build the release binary (with the gpu feature when gpu is True). Returns success."""
    pb_root = REPO_ROOT / "particle-brain"
    if not (pb_root / "Cargo.toml").is_file():
        sys.stderr.write(f"particle-brain crate not found at {pb_root}\n")
        return False
    features = [CARGO_BUILD_FEATURES_GPU] if gpu else []
    cmd = ["cargo", "build", "--release"] + (["--features", ",".join(features)] if features else [])
    sys.stderr.write(f"[build] {' '.join(cmd)} (in {pb_root})\n")
    try:
        r = subprocess.run(cmd, cwd=str(pb_root),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
        if r.returncode != 0:
            sys.stderr.write(r.stdout.decode(errors="ignore")[-1500:])
            return False
        return True
    except subprocess.TimeoutExpired:
        sys.stderr.write("[build] cargo build timed out after 600s\n")
        return False
    except Exception as e:
        sys.stderr.write(f"[build] {e}\n")
        return False


def build_run_cmd(binary: Path, cfg_path, seed, frames, out,
                  use_gpu: bool = False, headless: bool = True, pass_gpu_flag: bool = False,
                  key_frames: list[int] | None = None, screenshot_size: int = 900) -> list[str]:
    """Assemble the run command.

    `--headless` is ALWAYS set (default on for long data runs; pass headless=False to open the
    live render window for debugging). `--gpu` is only appended for older binaries that still
    take it — current CLI builds have GPU as the default run mode and reject an unknown flag.

    `key_frames` (list of absolute frame numbers) enables offscreen PNG capture at those points via
    the binary's `--key-frames`/`--screenshot-size` flags (gpu build only). None = no capture.
    """
    cmd = [str(binary), "run"]
    if pass_gpu_flag:
        cmd.append(GPU_RUN_FLAG)
    cmd += ["--config", str(cfg_path), "--seed", str(seed),
            "--frames", str(frames), "--out", str(out), "--mode", "full",
            "--verbose-every", "0",
            "--headless", "true" if headless else "false"]
    if key_frames:
        cmd += ["--key-frames", ",".join(str(int(f)) for f in key_frames),
                "--screenshot-size", str(int(screenshot_size))]
    return cmd


# ----------------------------------------------------------------------------
# Config: full defaults mirroring particle-brain/src/config.rs so runs are fully specified.
DEFAULTS = {
    "sim_width": 1000.0, "sim_height": 1000.0, "num_particles": 20000, "particle_size": 2.0,
    "num_types": 7, "wall_mode": "Wrap", "cell_subdivisions": 2,
    "force_factor": 1.0, "matter_rule_scale": 1.0, "friction_factor": 0.3, "repel": 1.0, "magnetic_strength": 0.0,
    "rules_option": 0, "position_option": 0, "min_radius_range": [12, 24], "max_radius_range": [32, 64],
    "electrical_enabled": True, "num_brains": 12, "num_neurons": 80, "urge_radius": 45.0,
    "neuron_radius": 30.0, "urge_force": 0.2, "brain_gain": 1.5, "brain_learn_rate": 0.01,
    "capture_interval_frames": 600, "cohesion": 0.6, "max_neurons_per_brain": 16,
    "num_sense_neurons": 200, "sense_radius": 60.0, "sense_cone_half_angle_deg": 35.0, "sense_mode": 0,
    "drift_enabled": False, "drift_strength": 0.05, "drift_interval": 200,
    "damage_enabled": False, "neuron_damage_probability": 0.01, "neuron_damage_duration": 60,
    "cloning_enabled": True, "clone_metric_threshold": 1.5, "birth_sustained_ticks": 2,
    "clone_impulse": 1500.0, "num_clone_pool": 100, "death_enabled": False,
    "death_metric_threshold": 0.4, "death_sustained_ticks": 12, "merge_enabled": True,
    "merge_radius": 27.0, "merge_sustained_ticks": 8, "murder_enabled": False, "murder_radius": 16.0,
    "murder_power_margin": 0.5, "dt": 1.0 / 60.0, "lifecycle_interval_frames": 30,
}

# Experiment-tunable defaults (kept separate so they are easy to audit).
# OVERPOWERED (longer + bigger) so the analyses actually have data to bite on:
#   - H4/H6 need long runs to see convergence (static decay) and sustained growth;
#   - A2/H2/J2 need multiple seeds for real error bars (was 1);
#   - J1 needs a wide F range (see the j1 task family);
#   - L2 spectra + Rosenstein Lyapunov need ~3-8k samples/run.
# Every value is a CLI knob (--frames/--long-frames/--num-particles/--seeds/--sampling) —
# push further if you have the compute; runs are resumable and budget-bounded.
EXP = {
    "num_particles": 20000,     # bigger body (was 12000); metrics + Lyapunov benefit from N
    "frames": 20000,            # per run (was 6000) -> ~4000 samples at sampling=5
    "sampling_interval": 5,     # ~4000 sampled frames/run (spectra / Lyapunov need >=~3k)
    "long_frames": 50000,       # >=50k protocol-timescale runs: H4/H6 convergence & sustain, J2 floor, D1 re-engagement
    "warmup_frac": 0.30,        # drop first fraction of samples from steady-state metrics
    "entropy_grid": 16,         # GxG grid for novelty entropy
    "novelty_window": 20,       # sampled-frame window w for N(t)=|H(t)-H(t-w)|
    "p_threshold": 0.5,         # tau_P: |err|<tau_P counts as satisfied
    "seeds": 5,                 # multi-seed variance for A2/H2/J2 (was 1)
}


@dataclass
class Task:
    id: str
    exp: str                    # e1,e2,e3,e4,e5,e6,j1,j2,a2,l0,l2,l4,base
    config: dict = field(default_factory=dict)
    seed: int = 7
    frames: int = EXP["frames"]
    sampling_interval: int = EXP["sampling_interval"]
    params: dict = field(default_factory=dict)   # authority, force_factor, drift_strength, ...
    gated: bool = False          # True -> analysis is prepared but blocked on a code change
    note: str = ""


# ----------------------------------------------------------------------------
# Task list builder. Same seed across a sweep isolates the knob (README determinism note).
def build_tasks(args) -> list[Task]:
    seeds = list(range(args.seed0, args.seed0 + max(1, args.seeds)))
    print(seeds)
    tasks: list[Task] = []

    def base_cfg(**over):
        c = dict(DEFAULTS)
        c.update(EXP_defaults())
        c.update(over)
        return c

    def EXP_defaults():
        return {"num_particles": args.num_particles, "sampling_interval": args.sampling}

    only = set(x.strip().lower() for x in args.only.split(",") if x.strip()) if args.only else None

    def add(t: Task):
        if only and t.exp not in only:
            return
        tasks.append(t)

    # --- baseline (control, also used by L0/L2/A2 latent tests) ---------------
    for s in seeds:
        add(Task(f"base_s{s}", "base", base_cfg(), seed=s,
                 params={"authority": DEFAULTS["urge_force"] * DEFAULTS["brain_gain"]}))

    # --- E1 / H1: authority sweep (inverted-U novelty vs authority) -----------
    uf_grid = [0.0, 0.1, 0.2, 0.4, 0.8, 1.2, 1.5]
    bg_grid = [0.5, 1.5, 3.0]
    for s in seeds:
        for uf in uf_grid:
            for bg in bg_grid:
                a = round(uf * bg, 4)
                add(Task(f"e1_uf{uf}_bg{bg}_s{s}", "e1", base_cfg(urge_force=uf, brain_gain=bg),
                         seed=s, params={"authority": a, "urge_force": uf, "brain_gain": bg}))

    # --- E2 / H2: trade-off triangle reuses E1 (no new sims) ------------------
    # (analyzed from e1 + base; nothing to add here)

    # --- E3 / H3: body-autonomy ablation via force_factor --------------------
    for s in seeds:
        for ff in [1.0, 0.2, 0.0]:
            add(Task(f"e3_ff{ff}_s{s}", "e3", base_cfg(force_factor=ff), seed=s,
                     params={"force_factor": ff}))

    # --- PP / H3 (REDESIGNED): perfect-puppet body-autonomy ablation -----------
    # Replaces the broken force_factor=0 test (which zeroed ALL force -> a frozen corpse).
    # `matter_rule_scale` scales ONLY the matter<->matter rule block (the body's autonomous
    # dynamics / morphism engine); brain motor-actuation reads neuronMods, NOT the matrix, so
    # it stays active. That gives a genuine GAPLESS-MOVING puppet: the body moves only when the
    # brain pulls it, with no self-organizing structure of its own.
    #   puppet : autonomy OFF, brain ON  -> gapless moving body (the missing clean H3)
    #   auton  : autonomy ON,  brain ON  -> control at identical authority
    #   deadbody:autonomy OFF, brain OFF -> frozen validation arm (isolation check)
    # Tuning (from smoke test) makes the puppet visibly alive: default urge_radius=30/force=0.2/
    # gain=1.5 is too local + damped; 150/10/6 with friction 0.15 gives clear brain "string" halos.
    PP_TUNE = {"urge_radius": 150.0, "friction_factor": 0.15}
    PP_AUTH = [(8.0, 5.0), (10.0, 6.0)]   # both in the "puppet is alive" range
    for s in seeds:
        for (uf, bg) in PP_AUTH:
            a = round(uf * bg, 4)
            add(Task(f"puppet_a{int(uf)}g{int(bg)}_s{s}", "puppet",
                     base_cfg(matter_rule_scale=0.0, urge_force=uf, brain_gain=bg, **PP_TUNE),
                     seed=s, params={"regime": "puppet", "matter_rule_scale": 0.0,
                                    "urge_force": uf, "brain_gain": bg, "authority": a}))
            add(Task(f"auton_a{int(uf)}g{int(bg)}_s{s}", "auton",
                     base_cfg(matter_rule_scale=1.0, urge_force=uf, brain_gain=bg, **PP_TUNE),
                     seed=s, params={"regime": "auton", "matter_rule_scale": 1.0,
                                    "urge_force": uf, "brain_gain": bg, "authority": a}))
        # frozen validation arm (brain OFF; authority irrelevant) - one per seed
        add(Task(f"deadbody_s{s}", "deadbody",
                 base_cfg(matter_rule_scale=0.0, electrical_enabled=False,
                          urge_force=PP_AUTH[-1][0], brain_gain=PP_AUTH[-1][1], **PP_TUNE),
                 seed=s, params={"regime": "deadbody", "matter_rule_scale": 0.0, "brain": False}))

        # --- Task 2 (deeper): is *plasticity* (learning) what sustains novelty, or just the
        #     brain's ongoing actuation? Same puppet/auton arms with brain_learn_rate=0.
        #     If N stays ~equal to the learnable arm, novelty comes from fixed-brain actuation,
        #     not adaptive dynamics. (Optional; run with --only puppet,auton -> missing-first.)
        for (uf, bg) in PP_AUTH:
            a = round(uf * bg, 4)
            add(Task(f"puppet_nl_a{int(uf)}g{int(bg)}_s{s}", "puppet",
                     base_cfg(matter_rule_scale=0.0, urge_force=uf, brain_gain=bg,
                              brain_learn_rate=0.0, **PP_TUNE),
                     seed=s, params={"regime": "puppet_nl", "matter_rule_scale": 0.0,
                                    "urge_force": uf, "brain_gain": bg, "authority": a,
                                    "learn_rate": 0.0}))
            add(Task(f"auton_nl_a{int(uf)}g{int(bg)}_s{s}", "auton",
                     base_cfg(matter_rule_scale=1.0, urge_force=uf, brain_gain=bg,
                              brain_learn_rate=0.0, **PP_TUNE),
                     seed=s, params={"regime": "auton_nl", "matter_rule_scale": 1.0,
                                    "urge_force": uf, "brain_gain": bg, "authority": a,
                                    "learn_rate": 0.0}))

    # --- E4 / H4: environmental drift ----------------------------------------
    for s in seeds:
        for ds in [0.0, 0.02, 0.05, 0.1]:
            add(Task(f"e4_ds{ds}_s{s}", "e4",
                     base_cfg(drift_enabled=(ds > 0), drift_strength=ds, drift_interval=200),
                     seed=s, params={"drift_strength": ds}))

    # --- E5 / H5: damage / coupling plasticity --------------------------------
    for s in seeds:
        for dp in [0.0, 0.001, 0.005]:
            add(Task(f"e5_dp{dp}_s{s}", "e5",
                     base_cfg(damage_enabled=(dp > 0), neuron_damage_probability=dp,
                              neuron_damage_duration=200),
                     seed=s, params={"damage_p": dp}))

    # --- E6 / H6: learning vs frozen (long runs) ------------------------------
    for s in seeds:
        for lr in [0.0, 0.001, 0.01]:
            add(Task(f"e6_lr{lr}_s{s}", "e6", base_cfg(brain_learn_rate=lr), seed=s,
                     frames=EXP["long_frames"], params={"learn_rate": lr}))

    # --- J2 / reflexivity floor: high gain, long runs -------------------------
    for s in seeds:
        for bg in [3.0, 5.0, 10.0]:
            add(Task(f"j2_bg{bg}_s{s}", "j2", base_cfg(brain_gain=bg, urge_force=1.5), seed=s,
                     frames=EXP["long_frames"], params={"brain_gain": bg}))

    # --- L4 / OOD generalization: same seed, vary 'physics' by delta ----------
    for s in seeds:
        for ff in [1.0, 0.75, 0.5, 0.25]:   # delta = 1 - ff
            add(Task(f"l4_ff{ff}_s{s}", "l4", base_cfg(force_factor=ff), seed=s,
                     params={"ood_delta": round(1.0 - ff, 3)}))

    # --- D1: self-model amplifies drive persistence (C7+C8, now runnable) -----
    # Common perturbation source = damage events (same across conditions); the only variable is
    # the disruption level. T_reengage (re-engagement after a damage window) should RISE with
    # disruption if the self-model amplifies drive persistence.
    for s in seeds:
        add(Task(f"d1_ctrl_s{s}", "d1",
                 base_cfg(damage_enabled=True, neuron_damage_probability=0.005, neuron_damage_duration=200),
                 seed=s, params={"disrupt_level": 0}))
        add(Task(f"d1_brief_s{s}", "d1",
                 base_cfg(damage_enabled=True, neuron_damage_probability=0.005, neuron_damage_duration=200,
                          rnn_disruption_enabled=True, rnn_disruption_probability=0.01,
                          rnn_disruption_duration=50, rnn_disruption_magnitude=0.5),
                 seed=s, params={"disrupt_level": 1}))
        add(Task(f"d1_persist_s{s}", "d1",
                 base_cfg(damage_enabled=True, neuron_damage_probability=0.005, neuron_damage_duration=200,
                          rnn_disruption_enabled=True, rnn_disruption_probability=0.05,
                          rnn_disruption_duration=200, rnn_disruption_magnitude=0.5),
                 seed=s, params={"disrupt_level": 2}))

    # --- A1 + A3: self-model disruption changes the report (C7, now runnable) ----
    # One disrupted condition; analysis compares it against `base` (intact control).
    #   A1: report-dynamics coupling drops more than behavior (dissociation?)
    #   A3: over-reporting in quiet (low-G) domains.
    for s in seeds:
        add(Task(f"a1_s{s}", "a1",
                 base_cfg(rnn_disruption_enabled=True, rnn_disruption_probability=0.05,
                          rnn_disruption_duration=50, rnn_disruption_magnitude=0.5),
                 seed=s, params={"disrupt": 1}))

    # --- D2: self-model amplifies flexibility under blockage (C7+C9, runnable) -
    # Blockage cuts the top-3 most active motors (the "obvious path"). Intact vs disrupted
    # self-model; repertoire diversity R post-blockage should be HIGHER when intact.
    for s in seeds:
        add(Task(f"d2_intact_s{s}", "d2",
                 base_cfg(blockage_enabled=True, blockage_probability=0.02, blockage_duration=50,
                          blockage_topk=3),
                 seed=s, params={"disrupt": 0}))
        add(Task(f"d2_disrupt_s{s}", "d2",
                 base_cfg(blockage_enabled=True, blockage_probability=0.02, blockage_duration=50,
                          blockage_topk=3,
                          rnn_disruption_enabled=True, rnn_disruption_probability=0.05,
                          rnn_disruption_duration=50, rnn_disruption_magnitude=0.5),
                 seed=s, params={"disrupt": 1}))

    # --- L1: causal intervention — one-shot latent kick (now runnable) ---------
    # Kick every motor's latent output at a mid-run frame; analysis checks whether the effect on
    # body dynamics decays (self-correction) within a window.
    for s in seeds:
        add(Task(f"l1_s{s}", "l1",
                 base_cfg(latent_perturb_enabled=True, latent_perturb_frame=6000,
                          latent_perturb_magnitude=0.5),
                 seed=s, params={"perturb_frame": 6000}))

    # --- J1: free-energy inverted-U — WIDEN F's dynamic range (was ~60-91) ------
    # Add conditions that push F toward 0 (needs satisfied) and toward max (needs maximally
    # unsatisfied). Pooled with e1+base in the analysis.
    for s in seeds:
        add(Task(f"j1_sat_s{s}", "j1",
                 base_cfg(brain_learn_rate=0.01, brain_gain=1.5, urge_force=0.2),
                 seed=s, params={"Fregime": "low"}))
        add(Task(f"j1_desat_bg0_s{s}", "j1",
                 base_cfg(brain_gain=0.0, damage_enabled=True,
                          neuron_damage_probability=0.05, neuron_damage_duration=200),
                 seed=s, params={"Fregime": "high"}))
        add(Task(f"j1_desat_drift_s{s}", "j1",
                 base_cfg(drift_enabled=True, drift_strength=0.1, brain_gain=3.0, urge_force=1.5),
                 seed=s, params={"Fregime": "high2"}))

    # --- M: Metabolic complexity × brain size (morphological constraint test) ---
    # Tests whether larger brains maintain low G under tighter food constraints.
    # Requires stomachs-and-plants binary support. Gated on --with-metabolic.
    if args.with_metabolic:
        # Constraint levels: (num_plants, seed_interval, label)
        constraint_levels = [
            (8, 30, "low"),      # abundant food
            (4, 60, "med"),      # moderate scarcity
            (2, 120, "high"),    # severe scarcity
        ]
        # Brain size axis: neurons-per-brain (NOT total).
        # Each level scales num_neurons AND max_neurons_per_brain together so the cap
        # is never the bottleneck. Sense neurons scale at 2:1 with motor.
        # NOTE: WEIGHT_BUDGET=1024 is fixed, so more neurons → smaller hidden layer H.
        #   (3M+6S)→H=27, (7M+17S)→H=22, (12M+24S)→H=18, (20M+40S)→H=13
        # The axis tests "more behavioral diversity under constraint" not "deeper reasoning".
        brain_sizes = [
            # (motor_per_brain, sense_per_brain, label)
            (3, 6, "tiny"),
            (7, 17, "std"),
            (12, 24, "med"),
            (20, 40, "large"),
        ]
        num_brains = 12
        for s in seeds:
            for (m_per_b, s_per_b, blabel) in brain_sizes:
                total_motor = m_per_b * num_brains
                total_sense = s_per_b * num_brains
                cap = max(m_per_b, s_per_b)  # cap >= per-brain target so it's not binding
                for (nplants, seed_int, clabel) in constraint_levels:
                    cid = f"m_{blabel}_{clabel}_s{s}"
                    cfg = base_cfg(
                        num_particles=10000,
                        num_types=4,
                        sim_width=600.0, sim_height=600.0,
                        stomachs_enabled=True,
                        num_stomachs=8,
                        num_plants=nplants,
                        food_color=0,
                        plant_seed_interval=seed_int,
                        plant_food_capacity=5.0,
                        stomach_radius=30.0,
                        stomach_hunger_decay=0.002,
                        stomach_eat_cooldown=30,
                        stomach_food_range=50.0,
                        stomach_food_strength=0.08,
                        stomach_brain_radius=40.0,
                        stomach_attention_boost=1.0,
                        stomach_boost=0.5,
                        sense_boost=0.3,
                        plant_radius=40.0,
                        plant_friction_factor=0.95,
                        plant_food_range=60.0,
                        plant_food_strength=0.05,
                        brain_stomach_repel_range=12.0,
                        brain_stomach_attract_range=55.0,
                        brain_stomach_repel_strength=0.30,
                        brain_stomach_attract_strength=0.06,
                        plant_stomach_range=25.0,
                        plant_stomach_strength=0.15,
                        self_repel_range=12.0,
                        self_repel_strength=0.15,
                        num_brains=num_brains,
                        num_neurons=total_motor,
                        num_sense_neurons=total_sense,
                        max_neurons_per_brain=cap,
                        neuron_radius=45.0,  # slightly larger capture radius for faster clumping
                        brain_learn_rate=0.01,
                        brain_gain=1.5,
                        urge_force=0.2,
                        sense_radius=60.0,
                        sense_mode=1,
                    )
                    add(Task(cid, "m", cfg, seed=s,
                             params={"brain_size": blabel,
                                     "motor_per_brain": m_per_b,
                                     "sense_per_brain": s_per_b,
                                     "constraint": clabel,
                                     "num_plants": nplants, "seed_interval": seed_int}))

    return tasks


# ----------------------------------------------------------------------------
# Idempotency: a task is done iff manifest + expected telemetry rows + state files exist.
def expected_samples(task: Task) -> int:
    return max(1, task.frames // task.sampling_interval)


def is_done(task: Task) -> bool:
    d = RESULTS / task.id
    man = d / "manifest.json"
    tel = d / "telemetry.csv"
    if not (d.is_dir() and man.is_file() and tel.is_file()):
        return False
    exp = expected_samples(task)
    try:
        with open(tel) as f:
            rows = sum(1 for _ in f) - 1  # minus header
    except Exception:
        return False
    states = len(list(d.glob("state_*.pbz")))
    return rows >= 0.9 * exp and states >= 0.9 * exp


def _print_status(tasks) -> None:
    """Per-experiment completion table: done/total + which task ids are missing."""
    from collections import OrderedDict
    by_exp: "OrderedDict[str, list[Task]]" = OrderedDict()
    for t in tasks:
        by_exp.setdefault(t.exp, []).append(t)
    print(f"\n{'EXP':<6} {'DONE':>5} {'MISSING':>8}  missing task ids")
    print("-" * 72)
    tot_done = tot_all = 0
    for exp in sorted(by_exp):
        ts = by_exp[exp]
        done = [t for t in ts if is_done(t)]
        missing = [t for t in ts if not is_done(t)]
        tot_done += len(done); tot_all += len(ts)
        ids = ", ".join(sorted(m.id for m in missing)) or "-"
        print(f"{exp:<6} {len(done):>5} {len(missing):>8}  {ids[:92]}")
    print("-" * 72)
    nmissing = tot_all - tot_done
    print(f"TOTAL  {tot_done}/{tot_all} complete; {nmissing} task(s) still to run.")
    if nmissing:
        miss_exps = sorted({t.exp for t in tasks if not is_done(t)})
        print("Experiments with gaps (run these first): " + ", ".join(miss_exps))


# ----------------------------------------------------------------------------
# Key-frame selection for screenshots: start/end + quartiles, plus event frames specific to the
# experiment (e.g. L1's latent-perturb frame). Returns absolute frame numbers in [0, frames-1],
# deduped and capped so a run never emits more than MAX_KEYFRAMES keyframes.
MAX_KEYFRAMES = 8

def key_frames_for(task: Task) -> list[int]:
    F = max(2, task.frames)
    pts = {0, F - 1, F // 4, F // 2, (3 * F) // 4}
    # Event frames from the task's config / params.
    cfg = task.config or {}
    ev: list[int] = []
    pf = cfg.get("latent_perturb_frame")            # L1: one-shot latent kick
    if cfg.get("latent_perturb_enabled") and isinstance(pf, int) and 0 <= pf < F:
        ev += [pf, min(F - 1, pf + 600)]           # at the kick + a bit after (decay window)
    df = cfg.get("drift_interval")                  # E4: drift re-seeds every df frames
    if cfg.get("drift_enabled") and isinstance(df, int) and df > 0:
        ev.append(min(F - 1, df))                   # first drift-event boundary
    for e in ev:
        pts.add(int(e))
    pts = sorted(p for p in pts if 0 <= p < F)
    if len(pts) > MAX_KEYFRAMES:
        keep = {pts[0], pts[-1]}
        inner = [p for p in pts if p not in keep]
        step = max(1, len(inner) // (MAX_KEYFRAMES - 2))
        keep.update(inner[::step])
        pts = sorted(keep)[:MAX_KEYFRAMES]
    return pts


# ----------------------------------------------------------------------------
# Simulation runner (thread-capped, timeout, budget watchdog).
def run_one(binary: Path, task: Task, max_threads: int, per_run_timeout: float,
            use_gpu: bool = False, pass_gpu_flag: bool = False, headless: bool = True,
            capture_shots: bool = True, screenshot_size: int = 900) -> str:
    """Returns 'ok', 'timeout', or 'error'. Skips if already done.

    When `capture_shots` is set (and this is a gpu build), the sim also renders offscreen PNGs at
    the task's key frames into <task>/screenshots/ (see key_frames_for)."""
    out = RESULTS / task.id
    if is_done(task):
        return "ok"
    out.mkdir(parents=True, exist_ok=True)
    cfg_path = out / "config.json"
    cfg = dict(DEFAULTS)
    cfg.update({"num_particles": _NP.get(task.id), "sampling_interval": task.sampling_interval})
    cfg.update(task.config)
    cfg["seed"] = task.seed
    cfg["frames"] = task.frames
    with open(cfg_path, "w") as f:
        json.dump(cfg, f, indent=2)

    env = dict(os.environ)
    if max_threads and max_threads > 0:
        env["RAYON_NUM_THREADS"] = str(max_threads)

    kf = key_frames_for(task) if capture_shots else None
    cmd = build_run_cmd(binary, cfg_path, task.seed, task.frames, out,
                        use_gpu=use_gpu, headless=headless, pass_gpu_flag=pass_gpu_flag,
                        key_frames=kf, screenshot_size=screenshot_size)
    t0 = time.time()
    try:
        r = subprocess.run(cmd, env=env, timeout=per_run_timeout,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if r.returncode != 0:
            sys.stderr.write(f"[run] {task.id} rc={r.returncode}: "
                             f"{r.stderr.decode(errors='ignore')[-400:]}")
            return "error"
        return "ok"
    except subprocess.TimeoutExpired:
        sys.stderr.write(f"[run] {task.id} TIMEOUT after {per_run_timeout:.0f}s (will retry on rerun)\n")
        return "timeout"
    except Exception as e:  # pragma: no cover
        sys.stderr.write(f"[run] {task.id} exception: {e}\n")
        return "error"


# _NP is a module-level cache of per-task num_particles (filled in main).
_NP: dict[str, int] = {}


# ----------------------------------------------------------------------------
# .pbz parser (full mode). See README binary layout.
def parse_pbz(path: Path) -> dict | None:
    try:
        with gzip.open(path, "rb") as f:
            data = f.read()
    except Exception:
        return None
    if len(data) < 12 or data[:4] != b"PBZ1":
        return None
    off = 0
    magic = data[off:off + 4]; off += 4
    frame, = struct.unpack_from("<I", data, off); off += 4
    n, = struct.unpack_from("<I", data, off); off += 4
    # body: f32[11]*n
    need = n * 11 * 4
    if off + need > len(data):
        return None
    P = np.frombuffer(data, dtype="<f4", count=n * 11, offset=off).reshape(n, 11)
    off += need

    def u32():
        nonlocal off
        v, = struct.unpack_from("<I", data, off); off += 4
        return v

    def f32s(count):
        nonlocal off
        arr = np.frombuffer(data, dtype="<f4", count=count, offset=off)
        off += count * 4
        return arr

    out = {"frame": frame, "P": P, "num_particles": n}
    try:
        slots = u32()
        out["num_brain_slots"] = slots
        out["genome"] = f32s(slots * 1056)
        owners_len = u32()
        out["owners"] = np.frombuffer(data, dtype="<u4", count=owners_len, offset=off); off += owners_len * 4
        # num_motor is not stored directly; infer from config via genome/owners layout.
        # brain_metrics length = slots*8 ; neuron_mods + health follow. We need num_motor:
        #   owners_len = num_sense + num_motor. We recover num_sense from the type bands later;
        #   simpler: pass it in via a side channel (see load_run).
        out["_off_after_owners"] = off
    except Exception:
        return None
    return out


def parse_pbz_full(path: Path, num_motor: int, num_sense: int) -> dict | None:
    """Parse including the trailing brain block, using known num_motor/num_sense."""
    base = parse_pbz(path)
    if base is None:
        return None
    try:
        with gzip.open(path, "rb") as f:
            data = f.read()
    except Exception:
        return None
    off = base["_off_after_owners"]
    slots = base["num_brain_slots"]
    bm = np.frombuffer(data, dtype="<f4", count=slots * 8, offset=off); off += slots * 8 * 4
    nm = np.frombuffer(data, dtype="<f4", count=num_motor, offset=off); off += num_motor * 4
    hl = np.frombuffer(data, dtype="<f4", count=num_motor, offset=off); off += num_motor * 4
    base["brain_metrics"] = bm.reshape(slots, 8)
    base["neuron_mods"] = nm
    base["health"] = hl
    # C8 log flags (disrupt/blockage), appended at the END of the brain block. Present in files
    # written by the current binary; absent in older files -> default to inactive (0.0).
    if off + 8 <= len(data):
        disrupt, blockage = struct.unpack_from("<ff", data, off)
        base["disrupt_log"] = float(disrupt)
        base["blockage_log"] = float(blockage)
    else:
        base["disrupt_log"] = 0.0
        base["blockage_log"] = 0.0
    return base


def load_run(task: Task) -> dict | None:
    """Load all sampled frames of a run into aligned arrays. Returns None on any failure."""
    if np is None:
        return None
    d = RESULTS / task.id
    files = sorted(d.glob("state_*.pbz"))
    if not files:
        return None
    # num_motor/num_sense from the run's config (written at run time).
    cfgp = d / "config.json"
    n_motor, n_sense, n_types, n_brains = 80, 200, 7, 12
    if cfgp.is_file():
        try:
            c = json.load(open(cfgp))
            n_motor = int(c.get("num_neurons", n_motor))
            n_sense = int(c.get("num_sense_neurons", n_sense))
            n_types = int(c.get("num_types", n_types))
            n_brains = int(c.get("num_brains", n_brains))
        except Exception:
            pass
    frames, P_list, mods_list, bm_list, health_list, genome_list = [], [], [], [], [], []
    disrupt_list, blockage_list = [], []
    for fp in files:
        fr = parse_pbz_full(fp, n_motor, n_sense)
        if fr is None:
            continue
        frames.append(fr["frame"])
        P_list.append(fr["P"])
        mods_list.append(fr["neuron_mods"])
        bm_list.append(fr["brain_metrics"])
        health_list.append(fr["health"])
        genome_list.append(fr["genome"])
        disrupt_list.append(fr.get("disrupt_log", 0.0))
        blockage_list.append(fr.get("blockage_log", 0.0))
    if not frames:
        return None
    return {
        "frames": np.array(frames, dtype=np.int64),
        "P": np.stack(P_list),                 # (T, N, 11)
        "mods": np.stack(mods_list),           # (T, num_motor)
        "brain_metrics": np.stack(bm_list),    # (T, slots, 8)
        "health": np.stack(health_list),       # (T, num_motor)
        "disrupt_log": np.array(disrupt_list, dtype=np.float64),   # (T,) C8 disruption flag
        "blockage_log": np.array(blockage_list, dtype=np.float64),  # (T,) C8 blockage flag
        "genome_first": genome_list[0],
        "num_types": n_types, "num_brains": n_brains,
        "urge_radius": task.config.get("urge_radius", 45.0),
    }


# ----------------------------------------------------------------------------
# Compact metric store (metrics.npz). Written by salvage.py so a run stays analyzable AFTER its
# raw state_*.pbz have been pruned. load_metrics_npz returns the SAME keys as compute_metrics()
# output, so analyze_all is unchanged whether data comes from raw files or the compact npz.
_NPZ_KEYS = ["frames", "N", "G", "P", "F", "h", "speed", "momentum", "H",
             "vdiv", "health", "disrupt", "blockage"]


def has_metrics_npz(task: Task) -> bool:
    return (RESULTS / task.id / "metrics.npz").is_file()


def load_metrics_npz(task: Task) -> dict | None:
    """Load a salvaged compact metric series. Returns None if absent/corrupt/incomplete."""
    p = RESULTS / task.id / "metrics.npz"
    if not p.is_file():
        return None
    try:
        z = np.load(str(p))
    except Exception:
        return None
    out = {}
    for k in _NPZ_KEYS:
        if k not in z:
            return None
        out[k] = np.array(z[k])
    out["frames"] = out["frames"].astype(np.int64)
    # sanity: per-frame series must share the frame axis length
    n = out["frames"].shape[0]
    for k in ("N", "G", "P", "F", "speed"):
        if out[k].shape[0] != n:
            return None
    return out


# ----------------------------------------------------------------------------
# Metric extraction.
def _per_color_stats(Pframe, num_types):
    """Per matter-color: count, centroid (x,y), mean velocity (vx,vy)."""
    mat = Pframe[Pframe[:, 4] < num_types]
    stats = {}
    for c in range(num_types):
        m = mat[mat[:, 4] == c]
        if m.shape[0] == 0:
            stats[c] = (0, np.zeros(2), np.zeros(2))
            continue
        stats[c] = (m.shape[0], m[:, :2].mean(axis=0), m[:, 2:4].mean(axis=0))
    return stats


def compute_metrics(run: dict) -> dict:
    """Compute N, G, P, F, h per sampled frame. Defensive: returns what it can."""
    T = run["frames"].shape[0]
    nt, nb = run["num_types"], run["num_brains"]
    urge_r = float(run.get("urge_radius", 45.0))
    GxG = EXP["entropy_grid"]
    w = EXP["novelty_window"]
    tauP = EXP["p_threshold"]

    N_arr = np.zeros(T); P_arr = np.full(T, np.nan); G_arr = np.full(T, np.nan)
    F_arr = np.zeros(T); speed_arr = np.zeros(T); mom_arr = np.zeros(T)
    vdiv_arr = np.full(T, np.nan)   # D2 repertoire proxy: velocity-direction entropy
    H_arr = np.zeros(T)

    for t in range(T):
        Pf = run["P"][t]
        mat = Pf[Pf[:, 4] < nt]
        # mean speed + momentum magnitude (P-state surrogates for L2/L4)
        if mat.shape[0]:
            v = mat[:, 2:4]
            speed_arr[t] = float(np.linalg.norm(v, axis=1).mean())
            mom_arr[t] = float(np.linalg.norm(v.sum(axis=0)))
            # D2 repertoire proxy: normalized velocity-direction entropy (higher = more diverse motion)
            sp = np.hypot(v[:, 0], v[:, 1]); mv = v[sp > 1e-6]
            if mv.shape[0] >= 8:
                a2 = np.arctan2(mv[:, 1], mv[:, 0])
                bins = ((a2 + np.pi) / (2 * np.pi) * 24).astype(int) % 24
                _, cc = np.unique(bins, return_counts=True); p = cc / cc.sum()
                vdiv_arr[t] = float(-(p * np.log2(p + 1e-12)).sum()) / np.log2(24)
        # novelty: per-color joint grid entropy
        H = 0.0
        for c in range(nt):
            m = mat[mat[:, 4] == c]
            if m.shape[0] < 2:
                continue
            ix = np.clip((m[:, 0] / Pf[:, 0].max() * GxG).astype(int), 0, GxG - 1) \
                if Pf[:, 0].max() > 0 else np.zeros(m.shape[0], int)
            iy = np.clip((m[:, 1] / max(Pf[:, 1].max(), 1e-9) * GxG).astype(int), 0, GxG - 1)
            cells, cnts = np.unique(ix * GxG + iy, return_counts=True)
            p = cnts / cnts.sum()
            H -= float(np.sum(p * np.log2(p + 1e-12)))
        H_arr[t] = H
        N_arr[t] = abs(H_arr[t] - H_arr[max(0, t - w)])

        # P(t): homeostatic efficiency from brain_metrics vs genome setpoint/scale
        bm = run["brain_metrics"][t]           # (slots,8)
        g = run["genome_first"]                 # use first-frame genome for setpoints (slow-changing)
        ok = []
        for b in range(nb):
            base = b * 1056
            for k in range(8):
                sp = g[base + k * 4 + 1]; sc = max(g[base + k * 4 + 2], 0.1)
                met = bm[b, k]
                err = (met - sp) / sc
                ok.append(abs(err) < tauP)
        if ok:
            P_arr[t] = float(np.mean(ok))

        # F(t): free-energy proxy = sum of squared clamped drive error
        fsum = 0.0
        for b in range(nb):
            base = b * 1056
            for k in range(8):
                sp = g[base + k * 4 + 1]; sc = max(g[base + k * 4 + 2], 0.1)
                err = float(np.clip((bm[b, k] - sp) / sc, -1.0, 1.0))
                fsum += err * err
        F_arr[t] = fsum

        # G(t): intention-execution gap (target-color centroid alignment)
        cstats = _per_color_stats(Pf, nt)
        gaps = []
        for b in range(nb):
            bt = nt + b
            brow = Pf[Pf[:, 4] == bt]
            if brow.shape[0] == 0:
                continue
            bx, by = float(brow[0, 0]), float(brow[0, 1])
            base = b * 1056
            for k in range(8):
                target = int(g[base + k * 4 + 0])
                cnt, centroid, meanv = cstats.get(target, (0, np.zeros(2), np.zeros(2)))
                if cnt < 3:
                    continue
                u = centroid - np.array([bx, by])
                nu = float(np.linalg.norm(u))
                nv = float(np.linalg.norm(meanv))
                if nu < 1e-9 or nv < 1e-9:
                    continue
                cos = float(np.dot(u / nu, meanv / nv))
                gaps.append(1.0 - abs(cos))
        if gaps:
            G_arr[t] = float(np.mean(gaps))

    return {
        "frames": run["frames"], "N": N_arr, "P": P_arr, "G": G_arr, "F": F_arr,
        "h": run["mods"], "speed": speed_arr, "momentum": mom_arr, "H": H_arr,
        "vdiv": vdiv_arr,
        "health": run["health"],
        # C8 per-frame event flags (disruption / blockage) — 0.0 for older files without them.
        "disrupt": np.asarray(run.get("disrupt_log", [0.0] * len(N_arr)), float),
        "blockage": np.asarray(run.get("blockage_log", [0.0] * len(N_arr)), float),
    }


# ----------------------------------------------------------------------------
# Statistics helpers.
def steady(m: dict, key: str, warmup_frac: float = EXP["warmup_frac"]):
    a = m[key]
    wu = int(a.shape[0] * warmup_frac)
    seg = a[wu:]
    seg = seg[~np.isnan(seg)]
    return float(np.mean(seg)) if seg.size else float("nan")


def inverted_u(x, y):
    """Fit quadratic; report whether it is an interior-peaked inverted-U."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    mask = ~np.isnan(y)
    if mask.sum() < 4:
        return None
    x, y = x[mask], y[mask]
    a2, a1, a0 = np.polyfit(x, y, 2)
    resid = y - np.polyval([a2, a1, a0], x)
    ss_res = float(np.sum(resid ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2)) + 1e-15
    r2 = 1.0 - ss_res / ss_tot
    interior_peak = False; peak_x = float("nan")
    if a2 < 0:
        xv = -a1 / (2 * a2)
        if x.min() < xv < x.max():
            interior_peak = True; peak_x = float(xv)
    return {"a": float(a2), "b": float(a1), "c": float(a0), "r2": float(r2),
            "interior_peak": bool(interior_peak), "peak_x": peak_x,
            "is_inverted_u": bool(interior_peak and r2 > 0.3)}


def pearson(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    m = ~(np.isnan(x) | np.isnan(y))
    if m.sum() < 3:
        return float("nan")
    return float(np.corrcoef(x[m], y[m])[0, 1])


def permutation_null(h: np.ndarray, g: np.ndarray, nperm: int = 2000, seed=0):
    """A2: is corr(mean|h| or h-summary, G) above a temporal-shuffle null?"""
    rng = np.random.default_rng(seed)
    T = min(h.shape[0], g.shape[0])
    hsum = np.nanmean(h[:T], axis=1) if h.ndim > 1 else h[:T]
    gv = g[:T]
    m = ~(np.isnan(hsum) | np.isnan(gv))
    if m.sum() < 5:
        return {"true_r": float("nan"), "p": float("nan"), "nperm": nperm}
    true_r = pearson(hsum, gv)
    nulls = []
    for _ in range(nperm):
        shift = int(rng.integers(1, T))
        hsh = np.roll(hsum, shift)
        nulls.append(pearson(hsh, gv))
    nulls = np.array([r for r in nulls if not np.isnan(r)])
    p = float(np.mean(np.abs(nulls) >= abs(true_r))) if nulls.size else float("nan")
    return {"true_r": true_r, "p": p, "nperm": nperm}


def linear_probe_R2(h: np.ndarray, y: np.ndarray, lam=1e-3):
    """L0: ridge regression h -> y; report R^2."""
    T = min(h.shape[0], y.shape[0])
    X = h[:T]; yy = y[:T]
    m = ~(np.isnan(X).any(axis=1) | np.isnan(yy))
    if m.sum() < 10 or X.shape[1] == 0:
        return float("nan")
    X, yy = X[m], yy[m]
    Xc = X - X.mean(axis=0); yc = yy - yy.mean()
    d = X.shape[1]
    A = Xc.T @ Xc + lam * np.eye(d)
    beta = np.linalg.solve(A, Xc.T @ yc)
    pred = Xc @ beta
    ss_res = float(np.sum((yc - pred) ** 2)); ss_tot = float(np.sum(yc ** 2)) + 1e-15
    return 1.0 - ss_res / ss_tot


def welch_psd(x, nperseg=64):
    x = np.asarray(x, float)
    x = x - np.nanmean(x)
    if x.shape[0] < nperseg * 2:
        nperseg = max(16, x.shape[0] // 4)
    segs = [x[i:i + nperseg] for i in range(0, x.shape[0] - nperseg + 1, nperseg // 2)]
    if not segs:
        return None
    win = np.hanning(nperseg)
    psds = []
    for s in segs:
        w = s * win
        F = np.fft.rfft(w)
        psds.append((F * np.conj(F)).real)
    P = np.mean(psds, axis=0)
    return P / (np.sum(win ** 2) + 1e-30)


def spectral_similarity(a, b):
    pa, pb = welch_psd(a), welch_psd(b)
    if pa is None or pb is None:
        return float("nan")
    n = min(pa.shape[0], pb.shape[0])
    la, lb = np.log(pa[:n] + 1e-20), np.log(pb[:n] + 1e-20)
    return pearson(la, lb)


def lyapunov_rozenstein(x, delay=None, dim=5, max_tau_frac=0.4, seed=0):
    """Rosenstein estimate of the largest Lyapunov exponent from a 1-D series.

    Robust to smooth / low-structure signals: the ACF-derived delay is capped so the delay
    embedding always fits inside the series (this was the cause of lambda_Pstate=NaN on the
    smooth mean-speed aggregate), and dim/max_tau are sized for ~3-8k samples. Needs >=200
    non-NaN samples with non-zero variance, else returns NaN.
    """
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    if x.shape[0] < 200:
        return float("nan")
    if x.std() < 1e-12:
        return float("nan")
    x = (x - x.mean()) / (x.std() + 1e-30)
    n = x.shape[0]
    if delay is None:
        ac = np.correlate(x, x, mode="full")[n - 1:]
        ac = ac / (ac[0] + 1e-30)
        delay = max(1, int(np.argmin(ac[1:min(n // 2, len(ac) - 1)])) + 1)
    # Cap the delay so the embedding fits: require n >= delay*dim + 20.
    delay = min(delay, max(1, (n - 10) // dim))
    m = dim
    if n < delay * m + 20:
        return float("nan")
    X = np.column_stack([x[i:i + n - delay * m] for i in range(0, delay * m)])
    N = X.shape[0]
    max_tau = max(5, int(N * max_tau_frac))
    logd = np.zeros(max_tau); count = np.zeros(max_tau)
    rng = np.random.default_rng(seed)
    idx = rng.choice(N, size=min(N, 400), replace=False)
    for a in idx:
        da = X[a]
        d2 = np.sum((X - da) ** 2, axis=1); d2[a] = np.inf
        for j in range(max(0, a - delay), min(N, a + delay + 1)):
            d2[j] = np.inf
        nb = int(np.argmin(d2))
        if not np.isfinite(d2[nb]):
            continue
        db = X[nb]
        for tau in range(1, max_tau + 1):
            logd[tau - 1] += math.log(float(np.linalg.norm(da[tau:] - db[tau:])) + 1e-30)
            count[tau - 1] += 1
    valid = count > 0
    if valid.sum() < 5:
        return float("nan")
    with np.errstate(divide="ignore", invalid="ignore"):
        mean_logd = logd / count
    t = np.arange(1, max_tau + 1)
    tv = t[valid]; yv = mean_logd[tv - 1]
    k = max(3, int(0.4 * len(tv)))
    coef = np.polyfit(tv[:k], yv[:k], 1)
    return float(coef[0])


# ----------------------------------------------------------------------------
# Per-experiment analysis -> verdicts.
def analyze_all(tasks, args):
    """Parse every non-gated done task, compute metrics, run tests, build summary."""
    METRICS.mkdir(parents=True, exist_ok=True)
    PLOTS.mkdir(parents=True, exist_ok=True)
    per_task = {}
    for t in tasks:
        # Analyzable iff it has raw state files (is_done) OR a salvaged metrics.npz (post-prune).
        if t.gated or not (is_done(t) or has_metrics_npz(t)):
            continue
        m = None
        if has_metrics_npz(t):
            m = load_metrics_npz(t)          # compact path: no raw state files needed
        else:
            run = load_run(t)
            if run is not None:
                m = compute_metrics(run)
        if m is None:
            per_task[t.id] = {"status": "parse_failed"}
            continue
        # persist metric series
        csvp = METRICS / f"{t.id}.csv"
        with open(csvp, "w") as f:
            f.write("frame,N,G,P,F,speed,momentum\n")
            for i in range(m["frames"].shape[0]):
                f.write(f"{m['frames'][i]},{m['N'][i]:.6g},{m['G'][i]:.6g},{m['P'][i]:.6g},"
                        f"{m['F'][i]:.6g},{m['speed'][i]:.6g},{m['momentum'][i]:.6g}\n")
        per_task[t.id] = {"status": "ok", "metrics": m, "task": t}

    summary = {"verdicts": {}, "per_task_status": {k: v.get("status") for k, v in per_task.items()},
               "gated": [t.id for t in tasks if t.gated],
               "single_substrate_caveat": (
                   "All runs are one computation. Positive results are NECESSARY evidence for the "
                   "structural dynamics; NO result here can establish consciousness (theory §17).")}

    def group(exp):
        return [v["metrics"] for v in per_task.values()
                if v.get("status") == "ok" and v["task"].exp == exp]

    # ---- E1/H1: inverted-U novelty vs authority -----------------------------
    e1 = [(v["task"].params["authority"], steady(v["metrics"], "N")) for v in per_task.values()
          if v.get("status") == "ok" and v["task"].exp == "e1"]
    if len(e1) >= 4:
        xs = [a for a, _ in e1]; ys = [n for _, n in e1]
        fit = inverted_u(xs, ys)
        summary["verdicts"]["H1_inverted_u_authority"] = {
            "fit": fit, "n_points": len(e1),
            "pass": bool(fit and fit["is_inverted_u"]),
            "note": "NOT distinctive (edge-of-chaos also predicts this). Distinctive content is H2/D/J."
        }
        _plot("h1_authority_sweep", xs, ys, "authority a=urge_force*brain_gain", "steady-state novelty N")

    # ---- E2/H2: trade-off triangle ------------------------------------------
    e2 = [(v["task"].params["authority"], steady(v["metrics"], "N"), steady(v["metrics"], "G"),
           steady(v["metrics"], "P")) for v in per_task.values()
          if v.get("status") == "ok" and v["task"].exp in ("e1", "base")]
    if len(e2) >= 4:
        Ns = np.array([r[1] for r in e2]); Gs = np.array([r[2] for r in e2]); Ps = np.array([r[3] for r in e2])
        rNG = pearson(Ns, Gs); rPG = pearson(Ps, Gs)
        # partial corr of N given G (does P do independent work?) -> use residualization
        def partial(x, y, z):
            def resid(a, b):
                if np.std(b) < 1e-12:
                    return a - a.mean()
                coef = np.polyfit(b, a, 1); return a - np.polyval(coef, b)
            return pearson(resid(x, z), resid(y, z))
        rNP_given_G = partial(Ns, Ps, Gs)
        summary["verdicts"]["H2_tradeoff_triangle"] = {
            "corr_N_G": rNG, "corr_P_G": rPG, "partial_corr_N_P_given_G": rNP_given_G,
            "pass": bool((rNG > 0.2) and (rPG < -0.2) and (abs(rNP_given_G) > 0.15)),
            "note": "Pass needs N up with G, P down with G, AND N not fully explained by G alone."
        }
        _scatter3("h2_triangle", Gs, Ps, Ns)

    # ---- E3/H3: body autonomy ablation --------------------------------------
    e3 = sorted([(v["task"].params["force_factor"], steady(v["metrics"], "N")) for v in per_task.values()
                 if v.get("status") == "ok" and v["task"].exp == "e3"], key=lambda r: r[0])
    if len(e3) >= 2:
        # e3 is sorted ASCENDING by force_factor, so e3[0] = zeroed matrix (lowest N),
        # e3[-1] = full matrix (highest N). (Bug fix: these were swapped, giving collapse_ratio=nan.)
        n_zero = e3[0][1]; n_full = e3[-1][1]
        summary["verdicts"]["H3_body_autonomy"] = {
            "N_by_forcefactor": e3, "collapse_ratio": (n_zero / n_full) if n_full else float("nan"),
            "pass": bool(n_full and (n_zero / max(n_full, 1e-9) < 0.5)),
            "note": "Pass if novelty collapses as matrix forces -> 0.",
        }
        _plot("h3_autonomy", [r[0] for r in e3], [r[1] for r in e3], "force_factor", "steady N")

    # ---- E4/H4: drift sustains novelty (TEMPORAL readout; steps 3+7) ----------
    # Use the LATE window of N(t) (last 30%) so we see static DECAY vs drift SUSTAIN over time,
    # and overlay full trajectories. Honest null: if particle life stays generative even when
    # static, the specific "static decays to ~0" prediction FAILS (a real finding, not an error).
    e4 = sorted([(v["task"].params["drift_strength"], late_mean(v["metrics"], "N")) for v in per_task.values()
                 if v.get("status") == "ok" and v["task"].exp == "e4"], key=lambda r: r[0])
    if len(e4) >= 3:
        n_static = e4[0][1]; ns = [r[1] for r in e4]
        drift_means = [r[1] for r in e4 if r[0] > 0]
        sustained = bool(n_static and all(n >= 0.8 * n_static for n in ns[1:]) and max(ns) > n_static)
        decayed = bool(n_static and drift_means and n_static < 0.5 * float(np.mean(drift_means)))
        summary["verdicts"]["H4_environmental_generativity"] = {
            "N_by_drift_late": e4, "static_decayed": decayed, "drift_sustained": sustained,
            "pass": bool(sustained and decayed),
            "note": ("Pass ONLY if static late-N decays AND drifting sustains above it. If static does not "
                     "decay (particle life stays generative) this FAILS -> null finding: intrinsic dynamics "
                     "already sustain novelty."),
        }
        _plot("h4_drift_late", [r[0] for r in e4], ns, "drift_strength", "late-window N")
        _timeseries("h4_drift_trajectories",
                   {f"drift={v['task'].params['drift_strength']}": v["metrics"]["N"]
                    for v in per_task.values() if v.get("status") == "ok" and v["task"].exp == "e4"},
                   "sampled frame", "novelty N(t)")

    # ---- E5/H5: damage -> graceful + creative bump (step 7: split sub-metrics) ----
    e5 = [(v["task"].params["damage_p"], v["metrics"]) for v in per_task.values()
          if v.get("status") == "ok" and v["task"].exp == "e5"]
    h5 = None
    for dp, m in e5:
        if dp == 0.0:
            continue
        # Longer post-event window; SEPARATE graceful (P recovers) from creative (N bumps).
        dmg = (m["health"] < 0.5).any(axis=1)
        events = _event_spans(dmg)
        bumps = []; recoveries = []
        baseN = steady(m, "N"); post_win = 100
        for (s2, e2) in events:
            post = m["N"][e2:e2 + post_win]; post = post[~np.isnan(post)]
            if post.size:
                bumps.append(float(post.mean()))
            preP = m["P"][max(0, s2 - 40):s2]; preP = preP[~np.isnan(preP)]
            postP = m["P"][e2:min(e2 + 200, m["P"].shape[0])]
            if preP.size and postP.size:
                baseP = float(np.mean(preP))
                rec = [t for t, pv in enumerate(postP) if not np.isnan(pv) and pv >= 0.9 * baseP]
                recoveries.append(1.0 if rec else 0.0)
        if bumps:
            h5 = {"damage_p": dp, "baseline_N": baseN, "post_event_mean_N": float(np.mean(bumps)),
                  "n_events": len(events), "post_window": post_win,
                  "graceful_frac": (float(np.mean(recoveries)) if recoveries else float("nan"))}
    if h5 is not None:
        creative = bool(h5["post_event_mean_N"] > h5["baseline_N"])
        graceful = (not np.isnan(h5.get("graceful_frac", float("nan")))) and h5["graceful_frac"] >= 0.6
        summary["verdicts"]["H5_coupling_plasticity"] = {
            **h5, "creative": creative, "graceful": graceful,
            "pass": bool(creative and graceful),
            "note": ("Pass if BOTH: (graceful) P recovers to >=90% of pre-event baseline after damage, AND "
                     "(creative) post-damage novelty bumps above baseline. Separated so a crash-without-"
                     "recovery or flat response is not mistaken for plasticity."),
        }

    # ---- E6/H6: learning sustains growth (TEMPORAL readout; step 3) ------------
    e6 = sorted([(v["task"].params["learn_rate"], late_mean(v["metrics"], "N")) for v in per_task.values()
                 if v.get("status") == "ok" and v["task"].exp == "e6"], key=lambda r: r[0])
    if len(e6) >= 2:
        n_frozen = e6[0][1]; n_learn = max(r[1] for r in e6[1:])
        summary["verdicts"]["H6_learning_sustains"] = {
            "N_by_learnrate_late": e6, "pass": bool(n_learn > n_frozen * 1.1),
            "note": ("Pass if learning sustains late-run N above frozen at equal authority (protocol "
                     "timescale: long_frames run)."),
        }
        _timeseries("h6_learning_trajectories",
                   {f"lr={v['task'].params['learn_rate']}": v["metrics"]["N"]
                    for v in per_task.values() if v.get("status") == "ok" and v["task"].exp == "e6"},
                   "sampled frame", "novelty N(t)")

    # ---- J1: free-energy inverted-U -----------------------------------------
    j1pts = []
    for v in per_task.values():
        if v.get("status") != "ok" or v["task"].exp not in ("e1", "base", "j1"):
            continue
        m = v["metrics"]
        Fv = m["F"][~np.isnan(m["F"])]; Nv = m["N"][~np.isnan(m["N"])]
        if Fv.size < 20:
            continue
        # bin by F quantiles, mean N per bin
        qs = np.quantile(Fv, [0, .25, .5, .75, 1.])
        bins = np.digitize(Fv, qs[1:-1]); 
        for b in range(4):
            sel = bins == b
            if sel.sum() > 5:
                j1pts.append((float(np.mean(Fv[sel])), float(np.mean(Nv[sel]))))
    if len(j1pts) >= 3:
        j1pts.sort()
        fit = inverted_u([p[0] for p in j1pts], [p[1] for p in j1pts])
        summary["verdicts"]["J1_free_energy_inverted_u"] = {
            "N_by_F": j1pts, "fit": fit, "pass": bool(fit and fit["is_inverted_u"]),
            "note": "Pass if N peaks at intermediate F (distinctive vs H1).",
        }

    # ---- J2: reflexivity floor (multi-seed; step 4) ----------------------------
    j2_by_gain = {}
    for v in per_task.values():
        if v.get("status") != "ok" or v["task"].exp != "j2":
            continue
        m = v["metrics"]; Gv = m["G"][~np.isnan(m["G"])]
        if Gv.size < 30:
            continue
        tail = Gv[int(0.7 * Gv.size):]
        j2_by_gain.setdefault(v["task"].params["brain_gain"], []).append(float(np.mean(tail)))
    j2 = sorted((g, float(np.mean(vals)), float(np.std(vals) if len(vals) > 1 else 0.0), len(vals))
                for g, vals in j2_by_gain.items())
    if len(j2) >= 2:
        gvals = [r[1] for r in j2]
        summary["verdicts"]["J2_reflexivity_floor"] = {
            "G_asymptote_by_gain_mean_std_nseeds": j2, "pass": bool(min(gvals) > 0.05),
            "note": ("Pass if G plateaus above 0 even at max authority (gap does not close). Multi-seed: "
                     "mean asymptote per gain across seeds (std = seed variance)."),
        }

    # ---- A2: report correlates with dynamics more than null (multi-seed; step 4) -
    a2_seeds = []
    for v in per_task.values():
        if v.get("status") != "ok" or v["task"].exp != "base":
            continue
        m = v["metrics"]
        r = permutation_null(m["h"], m["G"], nperm=args.nperm, seed=1 + (v["task"].seed % 97))
        a2_seeds.append({"seed": v["task"].seed, "true_r": r["true_r"], "p": r["p"]})
    if a2_seeds:
        rs = [a["true_r"] for a in a2_seeds if not np.isnan(a["true_r"])]
        sig_same = [a for a in a2_seeds if not np.isnan(a["p"]) and a["p"] < 0.01]
        n_sig = len(sig_same)
        sign_consistent = bool(rs and len(set(np.sign(rs))) <= 1)
        majority = n_sig >= max(1, int(0.6 * len(a2_seeds)))
        mean_r = float(np.mean(rs)) if rs else float("nan")
        summary["verdicts"]["A2_report_correlates"] = {
            "per_seed": a2_seeds, "mean_true_r": mean_r, "n_significant": n_sig,
            "n_seeds": len(a2_seeds), "pass": bool(majority and sign_consistent),
            "note": ("Pass if a majority of seeds show |corr(h,G)| above the shuffle null at p<0.01 with "
                     "consistent sign (multi-seed; was single-seed)."),
        }

    # ---- L0: linear probe latent -> physics ---------------------------------
    l0 = {}
    for v in per_task.values():
        if v.get("status") != "ok" or v["task"].exp != "base":
            continue
        m = v["metrics"]
        l0 = {"mean_speed_R2": linear_probe_R2(m["h"], m["speed"]),
              "momentum_R2": linear_probe_R2(m["h"], m["momentum"]),
              "entropy_R2": linear_probe_R2(m["h"], m["H"])}
        break
    if l0:
        best = max([x for x in l0.values() if not np.isnan(x)], default=float("nan"))
        summary["verdicts"]["L0_linear_probe"] = {
            **l0, "pass": bool(best > 0.3),
            "note": "Level-0 evidence: is any P-state variable linearly readable from h(t)?",
        }

    # ---- L2: latent dynamics (spectral + Lyapunov; step 6) ---------------------
    l2 = None
    for v in per_task.values():
        if v.get("status") != "ok" or v["task"].exp != "base":
            continue
        m = v["metrics"]
        h1 = np.nanmean(m["h"], axis=1)          # 1-D latent summary series
        # structured P-state surrogates, best first; pick the first with a finite lambda.
        pstate_cands = {"momentum": m["momentum"], "entropy": m["H"], "speed": m["speed"]}
        lam_p = float("nan"); pstate_name = None
        for name, cand in pstate_cands.items():
            lp = lyapunov_rozenstein(cand)
            if not np.isnan(lp):
                lam_p = lp; pstate_name = name; break
        spec = spectral_similarity(h1, m["speed"])
        lam_h = lyapunov_rozenstein(h1)
        l2 = {"spectral_corr": spec, "lambda_latent": lam_h, "lambda_Pstate": lam_p,
              "pstate_surrogate": pstate_name,
              "lambda_ratio": (lam_h / lam_p) if (not np.isnan(lam_p) and lam_p != 0) else float("nan")}
        break
    if l2 is not None:
        summary["verdicts"]["L2_latent_dynamics"] = {
            **l2,
            "pass": bool((not np.isnan(l2["spectral_corr"]) and l2["spectral_corr"] > 0.5)
                         or (not np.isnan(l2.get("lambda_ratio", float("nan")))
                             and 0.3 < l2["lambda_ratio"] < 3.0)),
            "note": ("Strongest single test: does latent h(t) share the spectrum / Lyapunov of P? Now uses "
                     "a structured P-state surrogate + delay-capped Rosenstein on ~4k samples."),
        }

    # ---- L4: OOD generalization ---------------------------------------------
    l4 = sorted([(v["task"].params["ood_delta"], steady(v["metrics"], "N")) for v in per_task.values()
                 if v.get("status") == "ok" and v["task"].exp == "l4"], key=lambda r: r[0])
    if len(l4) >= 3:
        d = [r[0] for r in l4]; n = [r[1] for r in l4]
        # degradation vs delta: is it smooth/monotonic (law) or abrupt (memorization)?
        diffs = np.diff(n)
        monotone = bool(np.all(diffs <= 0.25 * max(abs(x) for x in diffs) + 1e-9)) if diffs.size else False
        r2deg = None
        if len(d) >= 3:
            coef = np.polyfit(d, n, 1); pred = np.polyval(coef, d)
            ss_res = float(np.sum((n - pred) ** 2)); ss_tot = float(np.sum((np.array(n) - np.mean(n)) ** 2)) + 1e-15
            r2deg = 1.0 - ss_res / ss_tot
        summary["verdicts"]["L4_ood_generalization"] = {
            "N_by_delta": l4, "linear_fit_r2": r2deg,
            "pass": bool(r2deg is not None and r2deg > 0.5),
            "note": ("Pass if behavior degrades smoothly/predictably with physics perturbation "
                     "(learned the law). Abrupt collapse => memorized the trajectory."),
        }
        _plot("l4_ood", d, n, "physics perturbation delta", "steady N")

    # ---- Gated: report as skipped ------------------------------------------ 
    for t in tasks:
        if t.gated:
            summary["verdicts"][f"{t.exp.upper()}_{t.id}"] = {
                "status": "SKIPPED (gated)", "note": t.note,
                "pass": None, "action_needed": "add code hook C7/C8/C9 to particle-brain"
            }

    # Self-modeling tests D1/A1/A3/D2/L1 (C7/C8/C9 implemented; read C8 event flags).
    try:
        summary["verdicts"].update(_sm.run_selfmodel(per_task))
    except Exception as _e:
        summary["verdicts"]["SELFMODEL_ERROR"] = {"error": str(_e), "pass": None}

    return summary


def late_mean(m: dict, key: str, frac: float = 0.30):
    """Mean of the last `frac` of a series (ignoring NaN). For temporal readouts where we care
    about LATE behaviour (H4 convergence/decay, H6 sustained growth) rather than the whole run."""
    a = np.asarray(m[key], float)
    seg = a[int((1.0 - frac) * a.shape[0]):]
    seg = seg[~np.isnan(seg)]
    return float(np.mean(seg)) if seg.size else float("nan")


def t_reengage(P: np.ndarray, active: np.ndarray, pre_win=40, recov_frac=0.9, max_wait=None):
    """D1: mean re-engagement time after an event window ends.

    For each maximal span where `active` is True (an event/perturbation), measure how many
    sampled frames elapse until P(t) returns to >= recov_frac * (pre-event baseline). The
    pre-event baseline is the mean of the `pre_win` samples before the span started.
    Returns (mean_T, n_events, list_of_Ts). NaN if no events or no recoveries.
    """
    P = np.asarray(P, float); active = np.asarray(active, float)
    T = min(P.shape[0], active.shape[0])
    P, active = P[:T], (active[:T] > 0.5)
    if max_wait is None:
        max_wait = int(0.25 * T)
    ts = []
    for (s, e) in _event_spans(active):
        pre = P[max(0, s - pre_win):s]
        pre = pre[~np.isnan(pre)]
        if not pre.size:
            continue
        base = float(np.mean(pre))
        if not np.isfinite(base) or abs(base) < 1e-9:
            continue
        rec = None
        for t in range(e, min(T, e + max_wait)):
            pv = P[t]
            if not np.isnan(pv) and pv >= recov_frac * base:
                rec = t - e
                break
        if rec is not None:
            ts.append(rec)
    if not ts:
        return float("nan"), 0, []
    return float(np.mean(ts)), len(ts), ts


def repertoire_diversity(P: np.ndarray, n_clusters=6, min_cluster_frac=0.05):
    """D2/C9: behavioural repertoire diversity = number of STABLE clusters in matter velocity.

    Takes a (T, N, 11) position/velocity array and a window of frames; gathers the matter
    velocity vectors (columns 2,3), runs k-means with `n_clusters`, and returns the count of
    clusters holding >= min_cluster_frac of the points (a 'stable' repertoire element). A higher
    count = more distinct action strategies in use.
    """
    P = np.asarray(P, float)
    T, N, _ = P.shape
    vx = P[:, :, 2]; vy = P[:, :, 3]
    # Matter particles are those whose type (col 4) is an integer in [0, num_types).
    # We approximate 'matter' as the first block; use a robust subset: all rows with finite v.
    vecs = np.concatenate([vx.reshape(-1, 1), vy.reshape(-1, 1)], axis=1)
    vecs = vecs[np.isfinite(vecs).all(axis=1)]
    if vecs.shape[0] < max(30, n_clusters * 5):
        return float("nan")
    rng = np.random.default_rng(0)
    # simple deterministic k-means (no sklearn dependency)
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
    stable = int((counts >= min_cluster_frac).sum())
    return float(stable)


def _event_spans(mask):
    spans = []
    s = None
    for i, v in enumerate(mask):
        if v and s is None:
            s = i
        elif not v and s is not None:
            spans.append((s, i)); s = None
    if s is not None:
        spans.append((s, len(mask)))
    return spans


# ----------------------------------------------------------------------------
# Plotting (optional).


def _timeseries(name, series_dict, xl, yl):
    """Overlay multiple time series (dict: label -> 1-D array) for temporal readouts (H4/H6)."""
    if not HAVE_MPL or not series_dict:
        return
    try:
        fig, ax = plt.subplots(figsize=(7, 4))
        for label, arr in series_dict.items():
            a = np.asarray(arr, float); t = np.arange(a.shape[0])
            if a.shape[0] > 300:
                idx = np.linspace(0, a.shape[0] - 1, 300).astype(int)
                ax.plot(t[idx], a[idx], label=label)
            else:
                ax.plot(t, a, label=label)
        ax.set_xlabel(xl); ax.set_ylabel(yl); ax.set_title(name); ax.legend(fontsize=8)
        fig.tight_layout(); fig.savefig(PLOTS / f"{name}.png", dpi=110); plt.close(fig)
    except Exception:
        pass


def _plot(name, x, y, xl, yl):
    if not HAVE_MPL:
        return
    try:
        fig, ax = plt.subplots(figsize=(6, 4))
        ax.plot(x, y, "o-")
        ax.set_xlabel(xl); ax.set_ylabel(yl); ax.set_title(name)
        fig.tight_layout(); fig.savefig(PLOTS / f"{name}.png", dpi=110); plt.close(fig)
    except Exception:
        pass


def _scatter3(name, x, y, z):
    if not HAVE_MPL:
        return
    try:
        from mpl_toolkits.mplot3d import Axes3D  # noqa
        fig = plt.figure(figsize=(6, 5)); ax = fig.add_subplot(111, projection="3d")
        ax.scatter(x, y, z)
        ax.set_xlabel("G (gap)"); ax.set_ylabel("P (homeostasis)"); ax.set_zlabel("N (novelty)")
        ax.set_title(name); fig.tight_layout(); fig.savefig(PLOTS / f"{name}.png", dpi=110); plt.close(fig)
    except Exception:
        pass


# ----------------------------------------------------------------------------
# Summary writers.
def write_summary(summary: dict, args):
    RESULTS.mkdir(parents=True, exist_ok=True)
    with open(RESULTS / "summary.json", "w") as f:
        json.dump(summary, f, indent=2, default=str)
    lines = ["# Somatic Coupling — Experiment Results", "",
             "> " + summary["single_substrate_caveat"], ""]
    lines += ["| Test | Pass? | Key numbers | Note |", "|------|-------|-------------|------|"]
    for k, v in summary.get("verdicts", {}).items():
        p = v.get("pass")
        ps = {True: "PASS", False: "FAIL", None: "SKIPPED"}[p] if isinstance(p, bool) else ("GATED" if p is None else str(p))
        nums = ", ".join(f"{kk}={vv:.3g}" for kk, vv in v.items()
                         if isinstance(vv, float) and not isinstance(vv, bool))[:120]
        note = str(v.get("note", ""))[:120]
        lines.append(f"| {k} | {ps} | {nums} | {note} |")
    with open(RESULTS / "summary.md", "w") as f:
        f.write("\n".join(lines) + "\n")


# ----------------------------------------------------------------------------
# Calibration / estimate.
def estimate(binary: Path, tasks, max_threads, args, use_gpu: bool = False,
            pass_gpu_flag: bool = False, headless: bool = True):
    probe = RESULTS / "_calib"
    probe.mkdir(parents=True, exist_ok=True)
    cfg = dict(DEFAULTS); cfg.update({"num_particles": args.num_particles,
                                      "sampling_interval": args.sampling}); cfg.update({"frames": 600})
    cfg["seed"] = 1
    cp = probe / "config.json"
    json.dump(cfg, open(cp, "w"))
    env = dict(os.environ)
    if max_threads:
        env["RAYON_NUM_THREADS"] = str(max_threads)
    t0 = time.time()
    r = subprocess.run(build_run_cmd(binary, cp, 1, 600, probe,
                                     use_gpu=use_gpu, headless=headless, pass_gpu_flag=pass_gpu_flag),
                       env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    dt = time.time() - t0
    if r.returncode != 0:
        sys.stderr.write(f"calibration failed: {r.stderr.decode(errors='ignore')[-300:]}")
        return None
    fps = 600.0 / max(dt, 1e-6)
    total_frames = sum(t.frames for t in tasks if not t.gated)
    sim_s = total_frames / max(fps, 1e-6)
    # crude analysis overhead: ~ (sampled frames * particles) reads; estimate 0.5 s per 1200 samples
    ana_s = sum(t.frames // t.sampling_interval for t in tasks if not t.gated) * 0.0004
    par = max(1, getattr(args, "parallel", 1))   # v2: concurrent sims overlap the GPU-bound sim time
    return {"fps": fps, "n_tasks": len([t for t in tasks if not t.gated]),
            "total_frames": total_frames, "est_sim_min": sim_s / 60 / par,
            "est_analysis_min": ana_s / 60, "est_total_min": (sim_s / par + ana_s) / 60}


# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Somatic coupling experiment harness")
    ap.add_argument("--binary", default=None, help="path to particle-brain binary")
    ap.add_argument("--backend", choices=["gpu", "cpu"], default="gpu",
                    help="run backend: gpu uses `particle-brain run --gpu` (M-G4), cpu uses the rayon path")
    ap.add_argument("--build", action="store_true",
                    help="build the release binary first (with --features gpu for the gpu backend)")
    ap.add_argument("--estimate", action="store_true", help="print cost estimate and exit")
    ap.add_argument("--analyze-only", action="store_true", help="skip simulation; analyze existing results")
    ap.add_argument("--only", default="", help="comma list of exps to run (e1,e2,j1,...)")
    ap.add_argument("--seeds", type=int, default=EXP["seeds"], help="number of seeds per condition (multi-seed variance for A2/H2/J2)")
    ap.add_argument("--seed0", type=int, default=7)
    ap.add_argument("--time-budget-min", type=float, default=360.0)
    ap.add_argument("--max-threads", type=int, default=None,
                    help="PER-SIM RAYON_NUM_THREADS cap. Default: (cores//2)//parallel so N concurrent "
                         "sims share the CPU without oversubscribing.")
    ap.add_argument("--per-run-timeout-s", type=float, default=1800.0)
    # ---- v2 additions -------------------------------------------------------
    ap.add_argument("--parallel", type=int, default=2,
                    help="number of simulations to run concurrently (default 2; use 1 for strictly sequential)")
    ap.add_argument("--screenshot-size", type=int, default=900,
                    help="square PNG size in px for key-frame screenshots")
    ap.add_argument("--no-screenshots", action="store_true",
                    help="disable key-frame PNG capture (data files only) - faster, no images")
    ap.add_argument("--status", action="store_true",
                    help="print a per-experiment completion table (done/total + missing ids) and exit; run nothing")
    ap.add_argument("--num-particles", type=int, default=EXP["num_particles"])
    ap.add_argument("--sampling", type=int, default=EXP["sampling_interval"])
    ap.add_argument("--frames", type=int, default=EXP["frames"], help="standard per-run frames (H1-H5, J2-except, L4, ...)")
    ap.add_argument("--long-frames", type=int, default=EXP["long_frames"], help="frames for asymptote runs (E6/J2/D1)")
    ap.add_argument("--nperm", type=int, default=2000, help="permutations for A2 null")
    ap.add_argument("--headless", action=argparse.BooleanOptionalAction, default=True,
                    help="default ON (long data runs). Use --no-headless to open the live render window for debugging one run.")
    ap.add_argument("--with-metabolic", action="store_true",
                    help="Enable M-family (metabolic complexity × brain size) tasks. Requires stomachs-and-plants binary support.")
    args = ap.parse_args()

    if np is None and not args.estimate:
        sys.stderr.write("numpy is required for analysis: pip install numpy\n"); return 2

    tasks = build_tasks(args)
    LONG_EXPS = {"e4", "e6", "j2", "d1", "d2", "a1", "l1"}   # protocol-timescale (>=50k) runs
    for t in tasks:
        _NP[t.id] = args.num_particles
        t.sampling_interval = args.sampling
        t.frames = args.long_frames if t.exp in LONG_EXPS else args.frames

    # ---- v2: resolve per-sim RAYON thread cap (auto-divide by --parallel) ----
    if args.max_threads is None:
        base = max(1, (os.cpu_count() or 8) // 2)
        per_sim_threads = max(1, base // max(1, args.parallel))
    else:
        per_sim_threads = max(1, args.max_threads)

    # ---- v2: --status prints a completion table and exits (no sim, no analyze) ----
    if args.status:
        _print_status(tasks)
        return 0

    use_gpu = args.backend == "gpu"
    binary = find_binary(args.binary)

    # Build + verify for any path that actually runs the sim (estimate or simulate).
    if not args.analyze_only:
        if binary is None and args.build:
            build_binary(use_gpu)
            binary = find_binary(args.binary)
        if binary is None:
            feat = "--features gpu" if use_gpu else ""
            sys.stderr.write("particle-brain binary not found. Build it first:\n"
                             f"  cd particle-brain && cargo build --release {feat}\n"
                             "or pass --binary / $PB_BINARY (or use --build).\n"); return 3
        # Current CLI builds make GPU the default run mode and no longer take a `--gpu` flag; only
        # older binaries do. Pass it only when supported — either way the gpu-feature binary runs
        # on the GPU. (No hard error here: a missing flag is normal for current builds.)
        pass_gpu_flag = use_gpu and binary_supports_gpu(binary)
        if use_gpu and not pass_gpu_flag:
            sys.stderr.write("\nnote: this binary has no `--gpu` flag (current CLI makes GPU the default).\n"
                             "Running on the GPU build's default path.\n")

    if args.estimate:
        if binary is None:
            sys.stderr.write("cannot estimate without the binary (need a calibration run).\n"); return 3
        e = estimate(binary, tasks, per_sim_threads, args, use_gpu=use_gpu,
                     pass_gpu_flag=pass_gpu_flag, headless=True)
        if e:
            print(json.dumps(e, indent=2))
            under_week = e["est_total_min"] < 7 * 24 * 60
            print(f"\nEstimated total: {e['est_total_min']:.1f} min "
                  f"({e['est_sim_min']:.1f} sim + {e['est_analysis_min']:.1f} analysis), "
                  f"{e['n_tasks']} runs @ {e['fps']:.0f} fps.")
            print(f"Under one week: {under_week}. Budget set to {args.time_budget_min:.0f} min.")
        return 0

    # ---- simulate (resumable, budget-bounded, PARALLEL, MISSING-FIRST) ------
    if not args.analyze_only:
        import concurrent.futures as _cf
        RESULTS.mkdir(parents=True, exist_ok=True)
        start = time.time()
        budget_s = args.time_budget_min * 60
        lock = threading.Lock()
        results = {"ok": 0, "skipped_done": 0, "timeout": 0, "error": 0, "budget": 0}

        runnable = [t for t in tasks if not t.gated]
        # MISSING-FIRST: incomplete tasks before complete ones (deterministic order within each).
        missing = sorted((t for t in runnable if not is_done(t)), key=lambda t: (t.exp, t.id))
        done_rest = sorted((t for t in runnable if is_done(t)), key=lambda t: (t.exp, t.id))
        ordered = missing + done_rest
        print(f"\n[sim] {len(missing)} task(s) to run (missing-first), {len(done_rest)} already complete; "
              f"parallel={args.parallel}, per-sim RAYON threads={per_sim_threads}, "
              f"screenshots={'off' if args.no_screenshots else 'on'}\n", flush=True)

        def _worker(t: Task) -> str:
            with lock:
                if (time.time() - start) > budget_s:
                    results["budget"] += 1
                    return "budget"
            st = run_one(binary, t, per_sim_threads, args.per_run_timeout_s,
                         use_gpu=use_gpu, pass_gpu_flag=pass_gpu_flag, headless=args.headless,
                         capture_shots=(not args.no_screenshots), screenshot_size=args.screenshot_size)
            with lock:
                results[st] = results.get(st, 0) + 1
                done = is_done(t)
                print(f"[{time.time()-start:7.0f}s] {t.id:24s} -> {st}{' (complete)' if done else ''}", flush=True)
            return st

        with _cf.ThreadPoolExecutor(max_workers=max(1, args.parallel)) as ex:
            list(ex.map(_worker, ordered))
        print("\nsimulation phase:", json.dumps(results))

    # ---- analyze ------------------------------------------------------------
    summary = analyze_all(tasks, args)
    write_summary(summary, args)
    print(f"\nwrote {RESULTS/'summary.md'} and {RESULTS/'summary.json'}")
    for k, v in summary["verdicts"].items():
        p = v.get("pass")
        tag = {True: "PASS", False: "FAIL"}[p] if isinstance(p, bool) else ("GATED" if p is None else "?")
        print(f"  {tag:10s} {k}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
