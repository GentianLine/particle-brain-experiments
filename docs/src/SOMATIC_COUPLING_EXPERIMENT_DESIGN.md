# Somatic Coupling — Experiment Design & Protocol

**Goal:** run a bounded, rerunnable set of experiments on the headless `particle-brain` CLI to test the
falsifiable claims in `docs/theory/somatic-coupling-final-v2.md` (Part IV) **and** the latent-space
battery in `docs/thought-experiment-stabilization-latent-space.md`.

This document is the *design*. The executable is `SandboxScience/experiments/run_experiments.py`.
Everything here is written to match the CLI as documented in `particle-brain/README.md` (the "final
version" of the tool). Where a theory claim cannot be produced by that CLI, it is marked **GATED** and
the gap is stated explicitly.

---

## 0. What the CLI gives us (source of truth)

A run = `Config` + `seed` → bit-identical outputs in `<out>/`:

| File | Content | Used for |
|------|---------|----------|
| `manifest.json` | full config + seed + git hash + version | idempotency check, provenance |
| `state_XXXXXX.pbz` | one gzipped frame every `sampling_interval` frames | **all** per-frame metrics (positions, velocities, latent codes, drive error) |
| `telemetry.csv` | `frame, matter_count, alive_brains, mean_speed, entropy, total_drive, clone_pool_left` | cheap novelty/entropy signal, sanity checks |

`.pbz` **full** mode, per frame (little-endian):
```
u32 magic "PBZ1" ; u32 frame ; u32 num_particles(=total slots)
f32[11] * num_particles   # x,y,vx,vy,type,control,signal,goalB,driveTarget,driveScale,driveGain
u32 num_brain_slots ; f32 genome[num_brain_slots*1056]
u32 owners_len ; u32 owners[owners_len]
f32 brain_metrics[num_brain_slots*8] ; f32 neuron_mods[num_motor] ; f32 health[num_motor]
```

**Key latent-space fact:** `neuron_mods` (length = `num_neurons`, the motor count) is written every
sampled frame. This *is* B[]'s latent code `h(t)` — the object the thought experiment's battery probes.
`brain_metrics` + `genome` setpoints/scales give the per-need drive error, hence the free-energy proxy
`F(t)`. `health[num_motor] < 0.5` marks a damaged (non-actuating) motor each frame, so damage windows are
detectable **post-hoc** without any extra logging.

Type bands: `[0,num_types)` matter · `[num_types, +num_brains+pool)` brain slots · then motor neurons ·
then sense neurons · last = dormant sentinel. So matter vs. brains vs. motors are separable by the `type`
field inside the `f32[11]` block.

---

## 1. Measurable quantities (all computed post-hoc in Python from `.pbz`)

| Symbol | Name | Definition (operational) | Feeds |
|--------|------|--------------------------|-------|
| `N(t)` | novelty rate | abs of H(t) minus H(t-w), where H = per-color joint Shannon entropy of a GxG matter grid (or the tool's own telemetry.entropy delta) | H1,H2,H3,H4,H5,H6,J1 |
| `P(t)` | homeostatic efficiency | fraction of (brain,need) with abs((metric-setpoint)/scale) < tau_P (tau_P=0.5) | H2, D1 |
| `G(t)` | intention-execution gap | per alive brain: 1 - abs(cos(u_hat, v_hat)) where u_hat = unit vector from brain to its target-color centroid, v_hat = mean velocity of that color's matter within urge_radius; averaged over brains | H2,J2,A2 |
| `F(t)` | free-energy proxy | sum over b,k of ((setpoint_bk - metric_bk)/scale_bk)^2 (clamped error, squared) | J1 |
| `h(t)` | latent code | neuron_mods vector per frame (concatenated over brains) | A2, thought L0/L2 |
| `T_reengage` | re-engagement time | frames after a perturbation until P(t) returns to >=90% of pre-event baseline | D1 (gated comparison) |
| `R` | repertoire diversity | number of stable k-means clusters on matter velocity vectors in a post-perturbation window | D2 (gated comparison) |

**Gap operationalization note (G):** the theory's C2 defines G via "sign of drive x direction to target
centroid" vs. actual regional matter velocity. We use target-color-centroid alignment, which is the same
object computed from saved positions/velocities. It is a faithful proxy but not a byte-for-byte
reimplementation of a GPU pass — flagged as an approximation.

---

## 2. Hypothesis to experiment map

Legend: RUN = runnable with the documented CLI · GATED = needs a code change the CLI does not expose.

### Structural core (H1-H6) — all RUN

| ID | Claim | Manipulation (config knobs) | Readout | Prediction / disconfirmation |
|----|-------|------------------------------|---------|------------------------------|
| **E1/H1** | inverted-U novelty vs authority | urge_force x brain_gain grid; all else fixed | mean N in steady state vs authority a=urge_force*brain_gain | peak at intermediate a, collapse at both ends. Fail if monotonic or flat |
| **E2/H2** | trade-off *triangle* | reuse E1 runs | corr(N,G), corr(P,G), and partial corr of N given (G,P) | N up with G, P down with G, and N not fully explained by G alone (P does independent work). Fail if N perpendicular to P given G |
| **E3/H3** | body autonomy is constitutive | force_factor in {full, 0.2x, 0} at fixed authority | mean N vs matrix strength | N collapses as forces go to 0. Fail if N survives (gap is controller-side) |
| **E4/H4** | environmental generativity | drift_enabled x drift_strength in {0,0.02,0.05,0.1} | N(t) trajectory: static decays vs drift sustained | static decays to ~0; drift sustains, scaling with sigma until incoherence. Fail if flat across sigma |
| **E5/H5** | coupling plasticity | damage_enabled, neuron_damage_probability in {0,0.001,0.005}, duration=200 | N(t),P(t) around damage windows (from health) | graceful dip+recover AND post-damage N bump above baseline. Fail if monotonic decline or crash |
| **E6/H6** | learning sustains growth | brain_learn_rate in {0, 0.001, 0.01}, long runs | late-window mean N vs early | learning keeps N up longer than frozen. Fail if no difference |

### Bridge tests (J1-J2) — RUN

| ID | Claim | Manipulation | Readout | Prediction / disconfirmation |
|----|-------|--------------|---------|------------------------------|
| **J1** | free-energy inverted-U | reuse E1 + a dedicated authority spread | N binned by F(t) level | N peaks at intermediate F, low near F to 0 and F to max. Fail if monotonic in F or perpendicular to F while proportional to authority |
| **J2** | reflexivity floor | brain_gain in {3,5,10}, urge_force=max, long runs | asymptote of G(t) | G plateaus at G*>0, not to 0. Fail if G to 0 (downgrade section 6.6 to engineering limit). Fit a noise-only null floor and compare |

### Self-modeling (D1-D2) — GATED on C7/C8/C9

The theory's "self-model analog" is the recurrent net; disrupting it requires **C7** (zero the RNN hidden
state for M frames at probability p_rnn), which the documented CLI does **not** expose as a config knob.
Therefore:

| ID | Claim | Why gated | Runnable-now part |
|----|-------|-----------|-------------------|
| **D1** | self-model amplifies drive *persistence* | needs RNN-intact vs RNN-disrupted T_reengage comparison (C7+C8) | T_reengage is computed for damage/drift runs; the *disruption comparison* waits on C7 |
| **D2** | self-model amplifies *flexibility under blockage* | needs a blockage event (C9: zero top-3 active motors 50 frames) + repertoire R | R (repertoire diversity) is computed over time; the post-blockage comparison waits on C9 |

### AST / report tests (A1-A3) — mixed

| ID | Claim | Status | Note |
|----|-------|--------|------|
| **A2** | report correlates with dynamics more than null | RUN | Pearson(h(t), G(t)) vs 10k temporal-shuffle null. Fully computable from existing data |
| **A1** | disruption changes report not dynamics | GATED (C7) | needs RNN-disruption condition |
| **A3** | disruption to over-reporting in quiet domains | GATED (C7) | needs RNN-disruption condition |

### Thought-experiment latent battery — mixed

| Level | Test | Status | How |
|-------|------|--------|-----|
| **L0** | linear probe: h(t) to P's state vars | RUN | ridge/OLS from neuron_mods to {mean_speed, abs momentum, entropy}; report R2 |
| **L1** | causal intervention (perturb h, unroll) | GATED | CLI cannot inject a latent perturbation mid-run; needs a code hook |
| **L2** | latent dynamics: power-spectrum match + largest Lyapunov of h(t) vs P's state | RUN | Welch PSD of h channels vs matter velocity/entropy series (correlation of spectra); Rosenstein/nearest-neighbor lambda_max for h-series and for a P-state surrogate; compare. This is the thought experiment's "strongest single test" and it runs from data alone |
| **L3** | symmetry/group covariance | weak | particle life has only torus translation/rotation invariance; no gauge group. Optional, low priority — documented as limited value |
| **L4** | OOD generalization to P-prime | RUN | same seed means identical starting genomes; vary "physics" (force_factor or a matrix rules_option) by small delta; place B[] without retraining; measure degradation vs delta. Degrades smoothly and predictably means learned the *law*; collapses means memorized the trajectory |

---

## 3. What is actually runnable in one bounded pass (default scope)

**Runnable now:** E1, E2, E3, E4, E5, E6, J1, J2, A2, L0, L2, L4.
**Gated (script is ready, blocked on a code change):** D1, D2, A1, A3, L1.

The script runs the runnable set end-to-end and *emits* the gated analyses as soon as the corresponding
fields exist; until then it reports them as `SKIPPED (gated: C7/C8/C9)` rather than failing.

---

## 4. Budget & resource plan (target: hours, hard cap under 1 week)

- **Determinism:** same seed + config means identical outputs, so every run is reproducible and idempotent.
- **Idempotency / rerun-safe:** a task is *done* iff `manifest.json` exists AND `telemetry.csv` has the
  expected row count AND the expected number of `state_*.pbz` exist. Reruns skip done tasks and resume
  the rest — so a crash or timeout never loses completed work.
- **Thread cap (the "50% usage" ask):** the script sets `RAYON_NUM_THREADS = max_threads` before each
  launch (default = half of physical cores). Override with `--max-threads`.
- **Calibration:** one short probe run measures frames/sec; the script prints an *estimated total wall
  time* for the full task list before committing, and a watchdog stops starting new tasks once the
  budget (`--time-budget-min`, default 6 h) is reached. In-flight runs finish (or hit `--per-run-timeout-s`).
- **Defaults chosen to land in hours:** `frames=6000`, `sampling_interval=5` (~1200 samples/run, enough
  for spectra/Lyapunov), `num_particles=12000`, `seeds=1` for sweeps (raise with `--seeds` for variance).

Rough task count at defaults is about 45-55 runs. At a conservative 300 frames/s that is about 6 min of
simulation; analysis dominates and is still well under an hour. The budget guard makes the upper bound
explicit either way.

---

## 5. Documented gaps & caveats (honest list)

1. **Gated experiments.** D1, D2, A1, A3, L1 require code changes C7-C10 from theory section 18 that the
   documented CLI does not expose. They are *designed and coded* in the script but cannot execute until
   those hooks exist. This is the largest gap: the theory's **central novel claim** (self-modeling
   amplifies drives, D1/D2) is exactly what is gated.
2. **Self-model analog mismatch.** The theory maps the "8-unit RNN" to the self-model. The headless brain
   is a feed-forward 2-hidden-layer net with delta-rule learning; there is no separate recurrent hidden
   state to zero out. Even once C7 is added, *what* gets disrupted must be decided (hidden activations vs.
   weight updates). Flagged for implementation.
3. **G(t) is an operational proxy** (section 1 note), not a reimplementation of the original GPU gap pass.
4. **force_factor assumed to scale pairwise matrix forces** (H3 ablation). If it only scales a subset,
   H3's "zeroed" condition must be re-verified against the force model. Flagged.
5. **Single-substrate caveat (theory section 17):** all runs are one CPU/GPU computation. Positive results
   are *necessary* evidence for the structural dynamics; **no result here can establish consciousness**.
   The script's summary states this explicitly and refuses to make that inference.
6. **Statistical power.** Brain counts are small (default 12 brains, 80 motors). Permutation nulls for A2
   and seed-level variance are underpowered at `seeds=1`; raise `--seeds` (3-5) for the headline tests to
   get meaningful error bars. Lyapunov/spectral estimates from ~1200 samples are indicative, not definitive.
7. **H1 is not distinctive** (theory C3): edge-of-chaos also predicts an inverted-U. The script reports
   H1 but labels the *distinctive* content as H2/D1/D2/J1/A — consistent with the theory's own framing.
8. **L3 (symmetry)** has little to bite on in particle life; included only as an optional sanity check.

---

## 6. How to run

    cd SandboxScience/experiments
    # estimate cost first, then run (resumable):
    python3 run_experiments.py --estimate                 # print calibrated total-time estimate, no sim
    python3 run_experiments.py --time-budget-min 360 --max-threads 8
    # analyze-only (after sims already exist):
    python3 run_experiments.py --analyze-only
    # run a single experiment family:
    python3 run_experiments.py --only e1,e2,j1 --seeds 3

Outputs land in `SandboxScience/experiments/results/`:
- `results/<task_id>/` — raw CLI outputs (resumable)
- `results/metrics/*.csv` — per-run metric series
- `results/summary.json` + `results/summary.md` — pass/fail table vs. each prediction
- `results/plots/*.png` — authority sweeps, trade-off triangle, F-inverted-U, spectra, OOD curve
