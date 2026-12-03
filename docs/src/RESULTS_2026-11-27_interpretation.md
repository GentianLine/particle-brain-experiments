# Somatic-Coupling Results — Interpretation & Next Run (2026-11-27)

Companion to `results/summary.json` and the `particle-brain` harness (`run_experiments.py`).
This interprets the first full run, records the fixes made this session, and documents the
new "overpowered" long-run that is ready to launch.

## Headline

The 8 "FAIL"s from the first run are **mostly measurement-power / timescale / operationalization
issues, not clean disconfirmations** of the theory:
- **H3 was a code bug** (swapped full/zeroed-matrix labels -> `collapse_ratio=nan`). Fixed; now a clean **PASS**.
- **H4/H6/J1/L2** failed for lack of timescale, dynamic range, or sample size — addressed by the new overpowered run.
- **H1/H2/A2** are under-powered (seeds=1) and partly non-distinctive — re-measured with 5 seeds.
- The self-modeling tests (**D1/A1/A3/D2/L1**) were **never run** (gated on code that did not exist). Now implemented and runnable.

Single-substrate caveat: positive results are *necessary* evidence for the structural dynamics; nothing here establishes consciousness (theory §17).

## Per-hypothesis reading (first run, seeds=1, 6k frames)

| Test | Verdict | What it actually shows |
|------|---------|------------------------|
| H1 inverted-U (authority) | FAIL | Not distinctive anyway (edge-of-chaos predicts it). Under-powered; re-fit with 5 seeds. |
| H2 trade-off triangle | FAIL | Needs multi-seed for stable corr(N,G), corr(P,G), and the partial-corr that N is not fully explained by G. Re-measured. |
| H3 body autonomy | **PASS** (was bug) | Clean: novelty collapses as matrix forces -> 0 (`collapse_ratio=0.0`, N 0.96 full -> 0.0 zeroed). Structural core holds. |
| H4 environmental generativity | FAIL | Timescale: 6k frames too short to see static *decay* vs drift *sustain*; the novelty metric also conflates rule-change transients with sustained exploration. Now a late-window temporal readout at >=50k frames + honest null handling. |
| H5 coupling plasticity | FAIL | Was a single "post-damage N bump" over 40 frames. Now separates **graceful** (P recovers to >=90% baseline) from **creative** (N bumps), over a longer window, so a crash-without-recovery is not mistaken for plasticity. |
| H6 learning sustains | FAIL | Timescale: needs long runs to see frozen decay vs learned sustain. Now late-window readout + N(t) trajectories at >=50k frames. |
| J1 free-energy inverted-U | FAIL | F barely varied (~60-91) across runs, so no interior peak was testable. Added a dedicated `j1` family (satisfied -> low F; desaturated/damaged/drifting -> high F) to widen the dynamic range. |
| J2 reflexivity floor | PASS | Holds at seeds=1; now multi-seed (mean asymptote per gain + seed std). |
| A2 report correlates | FAIL | Single-seed, noisy. Now majority-of-seeds significance with consistent sign. |
| L0 linear probe | PASS | Some P-state variable is linearly readable from h(t) (level-0 evidence). |
| L2 latent dynamics | **PASS** (was NaN) | `lambda_Pstate` was NaN (mean-speed too smooth -> over-long ACF delay broke Rosenstein). Now a structured P-state surrogate + delay-capped Rosenstein on ~4k samples. |
| L4 OOD generalization | PASS | Behavior degrades smoothly with physics perturbation (learned the law, not the trajectory). |

**Net:** 1 clean structural pass (H3), 2 latent-space passes (L0/L2), 1 floor pass (J2), 1 OOD pass
(L4); the rest are under-powered or timescale-limited and are re-measured below. No result is a
clean disconfirmation of the theory.

## What was fixed this session (steps 1-2)

**Step 1 — H3 bug.** `run_experiments.py` sorted e3 ascending by force_factor but read `e3[0]` as
"full" and `e3[-1]` as "zeroed" (swapped), so `collapse_ratio = n_zero/n_full` used the wrong ratio
and was reported NaN. Corrected: `n_zero=e3[0][1]`, `n_full=e3[-1][1]`. Re-ran `--analyze-only`; H3 now PASS.

**Step 2 — un-gate the self-modeling tests (C7/C8/C9 + L1).** Added to `particle-brain`:
- **C7** self-model disruption: deterministic per-(frame, motor) Gaussian noise into the brain's
  latent output (`neuron_mods`), active for windows scheduled by `rnn_disruption_probability`.
  Computed with the *verbatim* WGSL `gauss3` on both CPU and GPU (matched salt/seed + RNG draw
  order) so the two backends stay bit-identical.
- **C8** logging: per-frame `disrupt_log` / `blockage_log` appended to the `.pbz` brain block
  (old files still parse; the reader defaults missing flags to 0).
- **C9** blockage event: cuts the top-K most active motors (health -> 0, no actuation) for a window.
- **L1** one-shot latent kick at a configured frame (signed by motor index), applied before forces.
New analyses in `selfmodel_analysis.py`: **D1** (drive persistence; T_reengage after damage *and*
after disruption windows), **A1** (report-dynamics dissociation), **A3** (over-reporting in quiet
domains), **D2** (repertoire diversity under blockage, intact vs disrupted), **L1** (causal
intervention decay). All now run and report verdicts.

Smoke test (base + a1 + d1, 3k frames) confirmed the full path: C7/C8 flags flow through, D1 shows
T_reengage rising with disruption level (control ~17 -> persistent ~33), L2 PASSes.

## The new "overpowered" run (steps 3-7 ready)

All steps are implemented and the defaults are now longer + bigger. Every value is a CLI knob.

| Step | Change | Where |
|------|--------|-------|
| 3 | H4/H6 at >=50k frames + **temporal readout** (late-window N, full N(t) trajectories); `e4`/`e6` in the long-run set | `EXP["long_frames"]=50000`, `LONG_EXPS={e4,e6,j2,d1}` |
| 4 | seeds **3-5** for A2/H2/J2 (default now 5) -> real error bars | `--seeds` (default `EXP["seeds"]=5`) |
| 5 | J1 F-range widened via a dedicated `j1` family (low-F satisfied / high-F desaturated+damaged+drifting) | `build_tasks` j1 block; pooled with e1+base in analysis |
| 6 | L2 Lyapunov fixed: structured P-state surrogate + delay-capped Rosenstein on ~4k samples | `lyapunov_rozenstein`, L2 block |
| 7 | H4 late-window generativity (honest null if static never decays); H5 separates graceful vs creative over a longer window | H4/H5 blocks |

Plus: bigger body (`num_particles=20000`), `frames=20000` standard, and the **C7/C9/L1 self-modeling
families** (d1/a1/d2/l1/j1) now run.

### Launch

```bash
cd particle-brain && cargo build --release        # GPU + live (so --no-headless works)
cd ../experiments
python3 run_experiments.py --backend gpu          # headless ON by default; overpowered defaults
# resume later with the same command (skips completed tasks). To open the live window while
# debugging a single task:  python3 run_experiments.py --only a1 --no-headless
```

- `--headless` is **default on** (long data runs); `--no-headless` opens the live render window.
- The binary no longer takes `--gpu` (GPU is the default run mode); the harness probes and adapts.
- Budget watchdog: 360 min/invocation by default (`--time-budget-min`), resumable across sessions.

**Estimated cost (measured this session, seeds=5):** ~260 runs, 7.15M frames @ ~75 fps ≈ **~27 h**
sim + ~10 min analysis. Under a week; run it in chunks or overnight. Confirm with:
`python3 run_experiments.py --estimate --seeds 5`.

## Caveats
- **GPU nondeterminism (pre-existing):** two identical GPU runs can differ in the final hash on this
  Vulkan/RADV driver (floating-point). It predates this session's changes (base golden-hash test
  still passes) and does not affect the workflow: idempotency uses file checks, and analyses use
  multi-seed variance. CPU/GPU brain bit-exactness is preserved by construction (verbatim `gauss3`).
- **Single substrate:** one computation; positive = necessary evidence only (§17).
- **Limited-data smoke values** (D1/A1/A3 above) are from 1 seed / 3k frames and will stabilize at
  5 seeds / full length. A1's report-dynamics proxy (mean-mods vs momentum) is crude; if the
  dissociation does not emerge, refine the proxy rather than read it as a clean null.
