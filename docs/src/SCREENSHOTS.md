# Somatic Coupling — Experiment Screenshots (2026-12-01)

Every key-frame screenshot captured during the Dec 1 experiment pass, with per-frame metric context from each task's compact record (`metrics.npz`, sampling interval 5).

**Also see:** [screenshots.html](./screenshots.html) — interactive gallery (filter by family, click-to-zoom) · [screenshots_highlights.html](./screenshots_highlights.html) — the interesting frames as a standalone HTML page · [SCREENSHOTS_HIGHLIGHTS.md](./SCREENSHOTS_HIGHLIGHTS.md) — same highlights in markdown · [REPORT_2026-12-01.md](./REPORT_2026-12-01.md) — full report.

## How to read these images

- Each image is a 900 px render of the full 1000×1000 world at one frame; runs are 20,000 frames
  (standard) or 50,000 frames (a1/d1/d2 long runs), so screenshots span the whole trajectory.
- **Matter particles** (~20k, 7 colors) make up the particle-life body. Over time they organize
  into dense halos and filaments around the brains — this organization is what the novelty metric
  N (spatial entropy change) measures.
- **Brains** (12 per world) are the ring-shaped objects: a pink/red urge core, an orange ring of
  captured motor neurons, and purple/green sense-neuron halos. Brains *emerge* — free-drifting
  neurons get captured within `neuron_radius` over the first ~2000 frames, so frame-0 images show
  diffuse matter and later images show distinct brain objects.
- Small isolated bright dots are stray/unattached particles; dense multicolor aggregates (e.g.
  the cyan blob in some late frames) mark merge/clone events.
- **Metric columns** (values at that exact frame from the compact record):
  N = novelty (spatial entropy change), G = intention–execution gap, P = homeostatic efficiency,
  speed = mean particle speed. `stale*` = frame lies beyond the compact record's coverage (see
  §5 data-integrity notes in `REPORT_2026-12-01.md`).
- **This is a snapshot.** The j1 family was still running when this document was written; its
  sections may be incomplete and its metric columns will fill in once the runs are salvaged.


## Tasks

### `base_s10` (seed 10)

Control run — no perturbations. 20k frames, 20,000 matter particles (7 colors), 12 brains, standard physics (force_factor=1.0). This is the reference world: particle-life dynamics with neuron-clumped brains riding on top.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![base_s10@0](base_s10/screenshots/frame_000000.png) | 0.000 | — | 0.010 | 0.0 |
| 5000 | ![base_s10@5000](base_s10/screenshots/frame_005000.png) | 1.000 | 0.392 | 0.104 | 17.9 |
| 10000 | ![base_s10@10000](base_s10/screenshots/frame_010000.png) | 1.422 | 0.218 | 0.094 | 193.9 |
| 15000 | ![base_s10@15000](base_s10/screenshots/frame_015000.png) | 2.702 | 0.402 | 0.083 | 97.7 |
| 19999 | ![base_s10@19999](base_s10/screenshots/frame_019999.png) | 0.181 | 0.324 | 0.104 | 265.1 |

### `base_s11` (seed 11)

Control run — no perturbations. 20k frames, 20,000 matter particles (7 colors), 12 brains, standard physics (force_factor=1.0). This is the reference world: particle-life dynamics with neuron-clumped brains riding on top.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![base_s11@0](base_s11/screenshots/frame_000000.png) | 0.000 | — | 0.010 | 0.0 |
| 5000 | ![base_s11@5000](base_s11/screenshots/frame_005000.png) | 0.775 | 0.473 | 0.031 | 733.7 |
| 10000 | ![base_s11@10000](base_s11/screenshots/frame_010000.png) | 3.399 | 0.546 | 0.042 | 784.3 |
| 15000 | ![base_s11@15000](base_s11/screenshots/frame_015000.png) | 0.564 | 0.195 | 0.010 | 758.1 |
| 19999 | ![base_s11@19999](base_s11/screenshots/frame_019999.png) | 2.084 | 0.287 | 0.000 | 803.9 |

### `base_s7` (seed 7)

Control run — no perturbations. 20k frames, 20,000 matter particles (7 colors), 12 brains, standard physics (force_factor=1.0). This is the reference world: particle-life dynamics with neuron-clumped brains riding on top.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![base_s7@0](base_s7/screenshots/frame_000000.png) | 0.000 | — | 0.000 | 0.0 |
| 5000 | ![base_s7@5000](base_s7/screenshots/frame_005000.png) | 0.799 | 0.320 | 0.052 | 368.0 |
| 10000 | ![base_s7@10000](base_s7/screenshots/frame_010000.png) | 1.339 | 0.437 | 0.073 | 353.5 |
| 15000 | ![base_s7@15000](base_s7/screenshots/frame_015000.png) | 1.042 | 0.410 | 0.156 | 362.5 |
| 19999 | ![base_s7@19999](base_s7/screenshots/frame_019999.png) | 0.374 | 0.243 | 0.042 | 370.6 |

### `base_s8` (seed 8)

Control run — no perturbations. 20k frames, 20,000 matter particles (7 colors), 12 brains, standard physics (force_factor=1.0). This is the reference world: particle-life dynamics with neuron-clumped brains riding on top.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![base_s8@0](base_s8/screenshots/frame_000000.png) | 0.000 | — | 0.021 | 0.0 |
| 5000 | ![base_s8@5000](base_s8/screenshots/frame_005000.png) | 0.577 | 0.373 | 0.052 | 5.5 |
| 10000 | ![base_s8@10000](base_s8/screenshots/frame_010000.png) | 1.298 | 0.555 | 0.042 | 137.1 |
| 15000 | ![base_s8@15000](base_s8/screenshots/frame_015000.png) | 1.068 | 0.516 | 0.010 | 138.0 |
| 19999 | ![base_s8@19999](base_s8/screenshots/frame_019999.png) | 0.882 | 0.300 | 0.010 | 135.1 |

### `base_s9` (seed 9)

Control run — no perturbations. 20k frames, 20,000 matter particles (7 colors), 12 brains, standard physics (force_factor=1.0). This is the reference world: particle-life dynamics with neuron-clumped brains riding on top.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![base_s9@0](base_s9/screenshots/frame_000000.png) | 0.000 | — | 0.021 | 0.0 |
| 5000 | ![base_s9@5000](base_s9/screenshots/frame_005000.png) | 1.241 | 0.339 | 0.021 | 165.5 |
| 10000 | ![base_s9@10000](base_s9/screenshots/frame_010000.png) | 2.574 | 0.400 | 0.062 | 362.7 |
| 15000 | ![base_s9@15000](base_s9/screenshots/frame_015000.png) | 0.842 | 0.192 | 0.021 | 363.8 |
| 19999 | ![base_s9@19999](base_s9/screenshots/frame_019999.png) | 1.769 | 0.230 | 0.042 | 345.6 |

### `a1_s10` (seed 10)

Self-model disruption (A1/A3 test): Gaussian noise injected into the brain's latent output (p=0.05, 50-frame windows, magnitude 0.5), 50k frames. Compares against `base` to ask whether the internal *report* degrades more than *behavior* does (A1 PASS: report coupling degrades ~21% vs behavior ~17%).

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![a1_s10@0](a1_s10/screenshots/frame_000000.png) | 0.000 | — | 0.010 | 0.0 |
| 12500 | ![a1_s10@12500](a1_s10/screenshots/frame_012500.png) | 0.546 | 0.273 | 0.052 | 244.9 |
| 25000 | ![a1_s10@25000](a1_s10/screenshots/frame_025000.png) | 1.027 | 0.389 | 0.062 | 179.0 |
| 37500 | ![a1_s10@37500](a1_s10/screenshots/frame_037500.png) | 0.490 | 0.542 | 0.062 | 211.4 |
| 49999 | ![a1_s10@49999](a1_s10/screenshots/frame_049999.png) | 1.415 | 0.379 | 0.073 | 125.7 |

### `a1_s11` (seed 11)

Self-model disruption (A1/A3 test): Gaussian noise injected into the brain's latent output (p=0.05, 50-frame windows, magnitude 0.5), 50k frames. Compares against `base` to ask whether the internal *report* degrades more than *behavior* does (A1 PASS: report coupling degrades ~21% vs behavior ~17%).

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![a1_s11@0](a1_s11/screenshots/frame_000000.png) | 0.000 | — | 0.010 | 0.0 |
| 12500 | ![a1_s11@12500](a1_s11/screenshots/frame_012500.png) | 2.620 | 0.422 | 0.031 | 786.7 |
| 25000 | ![a1_s11@25000](a1_s11/screenshots/frame_025000.png) | 0.224 | 0.311 | 0.010 | 793.0 |
| 37500 | ![a1_s11@37500](a1_s11/screenshots/frame_037500.png) | 0.220 | 0.617 | 0.031 | 759.8 |

### `a1_s7` (seed 7)

Self-model disruption (A1/A3 test): Gaussian noise injected into the brain's latent output (p=0.05, 50-frame windows, magnitude 0.5), 50k frames. Compares against `base` to ask whether the internal *report* degrades more than *behavior* does (A1 PASS: report coupling degrades ~21% vs behavior ~17%).

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![a1_s7@0](a1_s7/screenshots/frame_000000.png) | 0.000 | — | 0.000 | 0.0 |
| 12500 | ![a1_s7@12500](a1_s7/screenshots/frame_012500.png) | 0.835 | 0.323 | 0.135 | 311.8 |
| 25000 | ![a1_s7@25000](a1_s7/screenshots/frame_025000.png) | 1.051 | 0.344 | 0.062 | 306.6 |
| 37500 | ![a1_s7@37500](a1_s7/screenshots/frame_037500.png) | 0.296 | 0.275 | 0.083 | 296.1 |
| 49999 | ![a1_s7@49999](a1_s7/screenshots/frame_049999.png) | 0.025 | 0.234 | 0.083 | 299.5 |

### `a1_s8` (seed 8)

Self-model disruption (A1/A3 test): Gaussian noise injected into the brain's latent output (p=0.05, 50-frame windows, magnitude 0.5), 50k frames. Compares against `base` to ask whether the internal *report* degrades more than *behavior* does (A1 PASS: report coupling degrades ~21% vs behavior ~17%).

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![a1_s8@0](a1_s8/screenshots/frame_000000.png) | 0.000 | — | 0.021 | 0.0 |
| 12500 | ![a1_s8@12500](a1_s8/screenshots/frame_012500.png) | 1.106 | 0.295 | 0.021 | 2.1 |
| 25000 | ![a1_s8@25000](a1_s8/screenshots/frame_025000.png) | 2.206 | 0.247 | 0.052 | 40.0 |
| 37500 | ![a1_s8@37500](a1_s8/screenshots/frame_037500.png) | 0.019 | 0.372 | 0.031 | 40.5 |
| 49999 | ![a1_s8@49999](a1_s8/screenshots/frame_049999.png) | 0.467 | 0.370 | 0.031 | 39.6 |

### `a1_s9` (seed 9)

Self-model disruption (A1/A3 test): Gaussian noise injected into the brain's latent output (p=0.05, 50-frame windows, magnitude 0.5), 50k frames. Compares against `base` to ask whether the internal *report* degrades more than *behavior* does (A1 PASS: report coupling degrades ~21% vs behavior ~17%).

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![a1_s9@0](a1_s9/screenshots/frame_000000.png) | 0.000 | — | 0.021 | 0.0 |
| 12500 | ![a1_s9@12500](a1_s9/screenshots/frame_012500.png) | 1.495 | 0.257 | 0.052 | 383.7 |
| 25000 | ![a1_s9@25000](a1_s9/screenshots/frame_025000.png) | 1.447 | 0.493 | 0.010 | 322.9 |
| 37500 | ![a1_s9@37500](a1_s9/screenshots/frame_037500.png) | 0.065 | 0.414 | 0.021 | 0.9 |
| 49999 | ![a1_s9@49999](a1_s9/screenshots/frame_049999.png) | 0.523 | 0.432 | 0.052 | 2.1 |

### `d1_ctrl_s10` (seed 10)

D1 drive-persistence control: neuron damage only (p=0.005, 200-frame events), no self-model disruption, 50k frames. Baseline for T_reengage after damage.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d1_ctrl_s10@0](d1_ctrl_s10/screenshots/frame_000000.png) | 0.000 | — | 0.010 | 0.0 |
| 12500 | ![d1_ctrl_s10@12500](d1_ctrl_s10/screenshots/frame_012500.png) | 0.952 | 0.290 | 0.115 | 17.6 |
| 25000 | ![d1_ctrl_s10@25000](d1_ctrl_s10/screenshots/frame_025000.png) | 0.245 | 0.448 | 0.073 | 316.6 |
| 37500 | ![d1_ctrl_s10@37500](d1_ctrl_s10/screenshots/frame_037500.png) | 0.657 | 0.412 | 0.083 | 38.3 |
| 49999 | ![d1_ctrl_s10@49999](d1_ctrl_s10/screenshots/frame_049999.png) | 0.415 | 0.383 | 0.094 | 93.7 |

### `d1_ctrl_s11` (seed 11)

D1 drive-persistence control: neuron damage only (p=0.005, 200-frame events), no self-model disruption, 50k frames. Baseline for T_reengage after damage.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d1_ctrl_s11@0](d1_ctrl_s11/screenshots/frame_000000.png) | 0.000 | — | 0.010 | 0.0 |
| 12500 | ![d1_ctrl_s11@12500](d1_ctrl_s11/screenshots/frame_012500.png) | 0.854 | 0.280 | 0.000 | 801.1 |
| 25000 | ![d1_ctrl_s11@25000](d1_ctrl_s11/screenshots/frame_025000.png) | 1.501 | 0.317 | 0.042 | 687.7 |
| 37500 | ![d1_ctrl_s11@37500](d1_ctrl_s11/screenshots/frame_037500.png) | 4.519 | 0.360 | 0.000 | 718.1 |

### `d1_ctrl_s7` (seed 7)

D1 drive-persistence control: neuron damage only (p=0.005, 200-frame events), no self-model disruption, 50k frames. Baseline for T_reengage after damage.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d1_ctrl_s7@0](d1_ctrl_s7/screenshots/frame_000000.png) | 0.000 | 0.399 | 0.323 | 8.5 |
| 12500 | ![d1_ctrl_s7@12500](d1_ctrl_s7/screenshots/frame_012500.png) | stale* | stale* | stale* | stale* |
| 25000 | ![d1_ctrl_s7@25000](d1_ctrl_s7/screenshots/frame_025000.png) | stale* | stale* | stale* | stale* |
| 37500 | ![d1_ctrl_s7@37500](d1_ctrl_s7/screenshots/frame_037500.png) | stale* | stale* | stale* | stale* |
| 49999 | ![d1_ctrl_s7@49999](d1_ctrl_s7/screenshots/frame_049999.png) | stale* | stale* | stale* | stale* |

### `d1_ctrl_s8` (seed 8)

D1 drive-persistence control: neuron damage only (p=0.005, 200-frame events), no self-model disruption, 50k frames. Baseline for T_reengage after damage.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d1_ctrl_s8@0](d1_ctrl_s8/screenshots/frame_000000.png) | 0.000 | — | 0.021 | 0.0 |
| 12500 | ![d1_ctrl_s8@12500](d1_ctrl_s8/screenshots/frame_012500.png) | 0.017 | 0.387 | 0.062 | 4.4 |
| 25000 | ![d1_ctrl_s8@25000](d1_ctrl_s8/screenshots/frame_025000.png) | 0.839 | 0.301 | 0.073 | 7.1 |
| 37500 | ![d1_ctrl_s8@37500](d1_ctrl_s8/screenshots/frame_037500.png) | 0.459 | 0.334 | 0.031 | 3.6 |
| 49999 | ![d1_ctrl_s8@49999](d1_ctrl_s8/screenshots/frame_049999.png) | 0.534 | 0.195 | 0.125 | 7.2 |

### `d1_ctrl_s9` (seed 9)

D1 drive-persistence control: neuron damage only (p=0.005, 200-frame events), no self-model disruption, 50k frames. Baseline for T_reengage after damage.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d1_ctrl_s9@0](d1_ctrl_s9/screenshots/frame_000000.png) | 0.000 | — | 0.021 | 0.0 |
| 12500 | ![d1_ctrl_s9@12500](d1_ctrl_s9/screenshots/frame_012500.png) | 2.744 | 0.392 | 0.073 | 405.8 |
| 25000 | ![d1_ctrl_s9@25000](d1_ctrl_s9/screenshots/frame_025000.png) | 1.435 | 0.161 | 0.021 | 392.3 |
| 37500 | ![d1_ctrl_s9@37500](d1_ctrl_s9/screenshots/frame_037500.png) | 1.402 | 0.454 | 0.010 | 174.0 |
| 49999 | ![d1_ctrl_s9@49999](d1_ctrl_s9/screenshots/frame_049999.png) | 0.214 | 0.243 | 0.000 | 14.8 |

### `d1_brief_s10` (seed 10)

D1 brief disruption: same damage plus *brief* self-model noise windows (p=0.01, 50 frames). Tests whether disruption level changes how long drives stay engaged after damage (result: no monotone rise — D1 FAIL).

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d1_brief_s10@0](d1_brief_s10/screenshots/frame_000000.png) | 0.000 | — | 0.010 | 0.0 |
| 12500 | ![d1_brief_s10@12500](d1_brief_s10/screenshots/frame_012500.png) | 0.269 | 0.527 | 0.073 | 97.4 |
| 25000 | ![d1_brief_s10@25000](d1_brief_s10/screenshots/frame_025000.png) | 0.916 | 0.332 | 0.052 | 21.3 |
| 37500 | ![d1_brief_s10@37500](d1_brief_s10/screenshots/frame_037500.png) | 0.737 | 0.406 | 0.094 | 243.8 |
| 49999 | ![d1_brief_s10@49999](d1_brief_s10/screenshots/frame_049999.png) | 0.125 | 0.383 | 0.083 | 240.6 |

### `d1_brief_s11` (seed 11)

D1 brief disruption: same damage plus *brief* self-model noise windows (p=0.01, 50 frames). Tests whether disruption level changes how long drives stay engaged after damage (result: no monotone rise — D1 FAIL).

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d1_brief_s11@0](d1_brief_s11/screenshots/frame_000000.png) | 0.000 | — | 0.010 | 0.0 |
| 12500 | ![d1_brief_s11@12500](d1_brief_s11/screenshots/frame_012500.png) | 3.115 | 0.086 | 0.021 | 779.6 |
| 25000 | ![d1_brief_s11@25000](d1_brief_s11/screenshots/frame_025000.png) | 1.680 | 0.287 | 0.052 | 773.9 |
| 37500 | ![d1_brief_s11@37500](d1_brief_s11/screenshots/frame_037500.png) | stale* | stale* | stale* | stale* |
| 49999 | ![d1_brief_s11@49999](d1_brief_s11/screenshots/frame_049999.png) | stale* | stale* | stale* | stale* |

### `d1_brief_s7` (seed 7)

D1 brief disruption: same damage plus *brief* self-model noise windows (p=0.01, 50 frames). Tests whether disruption level changes how long drives stay engaged after damage (result: no monotone rise — D1 FAIL).

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d1_brief_s7@0](d1_brief_s7/screenshots/frame_000000.png) | 0.000 | — | 0.000 | 0.0 |
| 12500 | ![d1_brief_s7@12500](d1_brief_s7/screenshots/frame_012500.png) | 1.584 | 0.460 | 0.073 | 337.2 |
| 25000 | ![d1_brief_s7@25000](d1_brief_s7/screenshots/frame_025000.png) | 1.150 | 0.218 | 0.083 | 307.9 |
| 37500 | ![d1_brief_s7@37500](d1_brief_s7/screenshots/frame_037500.png) | stale* | stale* | stale* | stale* |
| 49999 | ![d1_brief_s7@49999](d1_brief_s7/screenshots/frame_049999.png) | stale* | stale* | stale* | stale* |

### `d1_brief_s8` (seed 8)

D1 brief disruption: same damage plus *brief* self-model noise windows (p=0.01, 50 frames). Tests whether disruption level changes how long drives stay engaged after damage (result: no monotone rise — D1 FAIL).

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d1_brief_s8@0](d1_brief_s8/screenshots/frame_000000.png) | 0.000 | — | 0.021 | 0.0 |
| 12500 | ![d1_brief_s8@12500](d1_brief_s8/screenshots/frame_012500.png) | 0.656 | 0.227 | 0.052 | 147.7 |
| 25000 | ![d1_brief_s8@25000](d1_brief_s8/screenshots/frame_025000.png) | 1.055 | 0.376 | 0.010 | 149.0 |
| 37500 | ![d1_brief_s8@37500](d1_brief_s8/screenshots/frame_037500.png) | 0.794 | 0.081 | 0.000 | 142.3 |
| 49999 | ![d1_brief_s8@49999](d1_brief_s8/screenshots/frame_049999.png) | 2.847 | 0.161 | 0.000 | 155.8 |

### `d1_brief_s9` (seed 9)

D1 brief disruption: same damage plus *brief* self-model noise windows (p=0.01, 50 frames). Tests whether disruption level changes how long drives stay engaged after damage (result: no monotone rise — D1 FAIL).

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d1_brief_s9@0](d1_brief_s9/screenshots/frame_000000.png) | 0.000 | — | 0.021 | 0.0 |
| 12500 | ![d1_brief_s9@12500](d1_brief_s9/screenshots/frame_012500.png) | 2.519 | 0.259 | 0.000 | 326.9 |
| 25000 | ![d1_brief_s9@25000](d1_brief_s9/screenshots/frame_025000.png) | 0.441 | 0.540 | 0.021 | 2.6 |
| 37500 | ![d1_brief_s9@37500](d1_brief_s9/screenshots/frame_037500.png) | 0.286 | 0.246 | 0.010 | 2.1 |
| 49999 | ![d1_brief_s9@49999](d1_brief_s9/screenshots/frame_049999.png) | 0.193 | 0.290 | 0.010 | 1.9 |

### `d1_persist_s10` (seed 10)

D1 persistent disruption: same damage plus *persistent* self-model noise (p=0.05, 200 frames). The strongest-disruption arm of the D1 gradient.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d1_persist_s10@0](d1_persist_s10/screenshots/frame_000000.png) | 0.000 | — | 0.010 | 0.0 |
| 12500 | ![d1_persist_s10@12500](d1_persist_s10/screenshots/frame_012500.png) | 0.164 | 0.335 | 0.115 | 39.4 |
| 25000 | ![d1_persist_s10@25000](d1_persist_s10/screenshots/frame_025000.png) | 0.272 | 0.326 | 0.031 | 189.3 |
| 37500 | ![d1_persist_s10@37500](d1_persist_s10/screenshots/frame_037500.png) | 0.815 | 0.246 | 0.083 | 15.1 |
| 49999 | ![d1_persist_s10@49999](d1_persist_s10/screenshots/frame_049999.png) | 1.155 | 0.360 | 0.062 | 27.5 |

### `d1_persist_s11` (seed 11)

D1 persistent disruption: same damage plus *persistent* self-model noise (p=0.05, 200 frames). The strongest-disruption arm of the D1 gradient.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d1_persist_s11@0](d1_persist_s11/screenshots/frame_000000.png) | 0.000 | — | 0.010 | 0.0 |
| 12500 | ![d1_persist_s11@12500](d1_persist_s11/screenshots/frame_012500.png) | 3.307 | 0.411 | 0.042 | 777.9 |
| 25000 | ![d1_persist_s11@25000](d1_persist_s11/screenshots/frame_025000.png) | 1.851 | 0.131 | 0.000 | 784.8 |
| 37500 | ![d1_persist_s11@37500](d1_persist_s11/screenshots/frame_037500.png) | 0.421 | 0.111 | 0.010 | 760.0 |

### `d1_persist_s7` (seed 7)

D1 persistent disruption: same damage plus *persistent* self-model noise (p=0.05, 200 frames). The strongest-disruption arm of the D1 gradient.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d1_persist_s7@0](d1_persist_s7/screenshots/frame_000000.png) | 0.000 | — | 0.000 | 0.0 |
| 12500 | ![d1_persist_s7@12500](d1_persist_s7/screenshots/frame_012500.png) | stale* | stale* | stale* | stale* |
| 25000 | ![d1_persist_s7@25000](d1_persist_s7/screenshots/frame_025000.png) | stale* | stale* | stale* | stale* |
| 37500 | ![d1_persist_s7@37500](d1_persist_s7/screenshots/frame_037500.png) | stale* | stale* | stale* | stale* |
| 49999 | ![d1_persist_s7@49999](d1_persist_s7/screenshots/frame_049999.png) | stale* | stale* | stale* | stale* |

### `d1_persist_s8` (seed 8)

D1 persistent disruption: same damage plus *persistent* self-model noise (p=0.05, 200 frames). The strongest-disruption arm of the D1 gradient.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d1_persist_s8@0](d1_persist_s8/screenshots/frame_000000.png) | 0.000 | — | 0.021 | 0.0 |
| 12500 | ![d1_persist_s8@12500](d1_persist_s8/screenshots/frame_012500.png) | 0.334 | 0.350 | 0.146 | 3.7 |
| 25000 | ![d1_persist_s8@25000](d1_persist_s8/screenshots/frame_025000.png) | 1.003 | 0.235 | 0.083 | 4.0 |
| 37500 | ![d1_persist_s8@37500](d1_persist_s8/screenshots/frame_037500.png) | 2.285 | 0.285 | 0.104 | 6.5 |
| 49999 | ![d1_persist_s8@49999](d1_persist_s8/screenshots/frame_049999.png) | 0.024 | 0.518 | 0.115 | 1.2 |

### `d1_persist_s9` (seed 9)

D1 persistent disruption: same damage plus *persistent* self-model noise (p=0.05, 200 frames). The strongest-disruption arm of the D1 gradient.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d1_persist_s9@0](d1_persist_s9/screenshots/frame_000000.png) | 0.000 | — | 0.021 | 0.0 |
| 12500 | ![d1_persist_s9@12500](d1_persist_s9/screenshots/frame_012500.png) | 1.175 | 0.655 | 0.021 | 330.7 |
| 25000 | ![d1_persist_s9@25000](d1_persist_s9/screenshots/frame_025000.png) | 0.312 | 0.203 | 0.021 | 275.4 |
| 37500 | ![d1_persist_s9@37500](d1_persist_s9/screenshots/frame_037500.png) | 1.741 | 0.214 | 0.010 | 235.0 |
| 49999 | ![d1_persist_s9@49999](d1_persist_s9/screenshots/frame_049999.png) | 0.556 | 0.212 | 0.104 | 232.9 |

### `d2_intact_s10` (seed 10)

D2 flexibility control: motor blockage events (top-3 most active motors cut for 50 frames at p=0.02), self-model INTACT, 50k frames. Measures post-blockage repertoire diversity R when the brain is undamaged.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d2_intact_s10@0](d2_intact_s10/screenshots/frame_000000.png) | 0.000 | — | 0.010 | 0.0 |
| 12500 | ![d2_intact_s10@12500](d2_intact_s10/screenshots/frame_012500.png) | 0.240 | 0.353 | 0.083 | 156.8 |
| 25000 | ![d2_intact_s10@25000](d2_intact_s10/screenshots/frame_025000.png) | 0.723 | 0.447 | 0.062 | 84.9 |
| 37500 | ![d2_intact_s10@37500](d2_intact_s10/screenshots/frame_037500.png) | 0.587 | 0.336 | 0.083 | 56.8 |
| 49999 | ![d2_intact_s10@49999](d2_intact_s10/screenshots/frame_049999.png) | 0.459 | 0.438 | 0.104 | 73.0 |

### `d2_intact_s11` (seed 11)

D2 flexibility control: motor blockage events (top-3 most active motors cut for 50 frames at p=0.02), self-model INTACT, 50k frames. Measures post-blockage repertoire diversity R when the brain is undamaged.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d2_intact_s11@0](d2_intact_s11/screenshots/frame_000000.png) | 0.000 | — | 0.010 | 0.0 |
| 12500 | ![d2_intact_s11@12500](d2_intact_s11/screenshots/frame_012500.png) | 3.511 | 0.291 | 0.000 | 748.9 |
| 25000 | ![d2_intact_s11@25000](d2_intact_s11/screenshots/frame_025000.png) | 2.004 | 0.235 | 0.000 | 825.1 |
| 37500 | ![d2_intact_s11@37500](d2_intact_s11/screenshots/frame_037500.png) | 0.168 | 0.369 | 0.021 | 768.6 |

### `d2_intact_s7` (seed 7)

D2 flexibility control: motor blockage events (top-3 most active motors cut for 50 frames at p=0.02), self-model INTACT, 50k frames. Measures post-blockage repertoire diversity R when the brain is undamaged.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d2_intact_s7@0](d2_intact_s7/screenshots/frame_000000.png) | 0.000 | — | 0.000 | 0.0 |
| 12500 | ![d2_intact_s7@12500](d2_intact_s7/screenshots/frame_012500.png) | stale* | stale* | stale* | stale* |
| 25000 | ![d2_intact_s7@25000](d2_intact_s7/screenshots/frame_025000.png) | stale* | stale* | stale* | stale* |
| 37500 | ![d2_intact_s7@37500](d2_intact_s7/screenshots/frame_037500.png) | stale* | stale* | stale* | stale* |
| 49999 | ![d2_intact_s7@49999](d2_intact_s7/screenshots/frame_049999.png) | stale* | stale* | stale* | stale* |

### `d2_intact_s8` (seed 8)

D2 flexibility control: motor blockage events (top-3 most active motors cut for 50 frames at p=0.02), self-model INTACT, 50k frames. Measures post-blockage repertoire diversity R when the brain is undamaged.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d2_intact_s8@0](d2_intact_s8/screenshots/frame_000000.png) | 0.000 | — | 0.021 | 0.0 |
| 12500 | ![d2_intact_s8@12500](d2_intact_s8/screenshots/frame_012500.png) | 0.350 | 0.344 | 0.083 | 5.9 |
| 25000 | ![d2_intact_s8@25000](d2_intact_s8/screenshots/frame_025000.png) | 0.502 | 0.568 | 0.052 | 3.5 |
| 37500 | ![d2_intact_s8@37500](d2_intact_s8/screenshots/frame_037500.png) | 1.321 | 0.339 | 0.083 | 8.4 |
| 49999 | ![d2_intact_s8@49999](d2_intact_s8/screenshots/frame_049999.png) | 0.124 | 0.261 | 0.052 | 3.1 |

### `d2_disrupt_s10` (seed 10)

D2 flexibility + disruption: same blockage, but with self-model noise added (p=0.05, 50 frames, mag 0.5). D2 FAIL: disrupted R (0.784) < intact R (0.857) — the self-model does not protect flexibility after blockage.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d2_disrupt_s10@0](d2_disrupt_s10/screenshots/frame_000000.png) | 0.000 | — | 0.010 | 0.0 |
| 12500 | ![d2_disrupt_s10@12500](d2_disrupt_s10/screenshots/frame_012500.png) | 0.764 | 0.235 | 0.083 | 124.5 |
| 25000 | ![d2_disrupt_s10@25000](d2_disrupt_s10/screenshots/frame_025000.png) | 1.975 | 0.341 | 0.156 | 196.8 |
| 37500 | ![d2_disrupt_s10@37500](d2_disrupt_s10/screenshots/frame_037500.png) | 0.962 | 0.374 | 0.083 | 150.8 |
| 49999 | ![d2_disrupt_s10@49999](d2_disrupt_s10/screenshots/frame_049999.png) | 0.617 | 0.337 | 0.146 | 229.1 |

### `d2_disrupt_s11` (seed 11)

D2 flexibility + disruption: same blockage, but with self-model noise added (p=0.05, 50 frames, mag 0.5). D2 FAIL: disrupted R (0.784) < intact R (0.857) — the self-model does not protect flexibility after blockage.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d2_disrupt_s11@0](d2_disrupt_s11/screenshots/frame_000000.png) | 0.000 | — | 0.010 | 0.0 |
| 12500 | ![d2_disrupt_s11@12500](d2_disrupt_s11/screenshots/frame_012500.png) | 1.649 | 0.479 | 0.031 | 712.4 |
| 25000 | ![d2_disrupt_s11@25000](d2_disrupt_s11/screenshots/frame_025000.png) | 0.429 | 0.403 | 0.052 | 733.6 |
| 37500 | ![d2_disrupt_s11@37500](d2_disrupt_s11/screenshots/frame_037500.png) | 0.757 | 0.243 | 0.052 | 766.9 |

### `d2_disrupt_s7` (seed 7)

D2 flexibility + disruption: same blockage, but with self-model noise added (p=0.05, 50 frames, mag 0.5). D2 FAIL: disrupted R (0.784) < intact R (0.857) — the self-model does not protect flexibility after blockage.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d2_disrupt_s7@0](d2_disrupt_s7/screenshots/frame_000000.png) | 0.000 | — | 0.000 | 0.0 |
| 12500 | ![d2_disrupt_s7@12500](d2_disrupt_s7/screenshots/frame_012500.png) | stale* | stale* | stale* | stale* |
| 25000 | ![d2_disrupt_s7@25000](d2_disrupt_s7/screenshots/frame_025000.png) | stale* | stale* | stale* | stale* |
| 37500 | ![d2_disrupt_s7@37500](d2_disrupt_s7/screenshots/frame_037500.png) | stale* | stale* | stale* | stale* |
| 49999 | ![d2_disrupt_s7@49999](d2_disrupt_s7/screenshots/frame_049999.png) | stale* | stale* | stale* | stale* |

### `d2_disrupt_s8` (seed 8)

D2 flexibility + disruption: same blockage, but with self-model noise added (p=0.05, 50 frames, mag 0.5). D2 FAIL: disrupted R (0.784) < intact R (0.857) — the self-model does not protect flexibility after blockage.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d2_disrupt_s8@0](d2_disrupt_s8/screenshots/frame_000000.png) | 0.000 | — | 0.021 | 0.0 |
| 12500 | ![d2_disrupt_s8@12500](d2_disrupt_s8/screenshots/frame_012500.png) | 1.058 | 0.043 | 0.000 | 144.1 |
| 25000 | ![d2_disrupt_s8@25000](d2_disrupt_s8/screenshots/frame_025000.png) | 2.751 | 0.052 | 0.010 | 146.8 |
| 37500 | ![d2_disrupt_s8@37500](d2_disrupt_s8/screenshots/frame_037500.png) | 1.564 | 0.174 | 0.010 | 142.1 |
| 49999 | ![d2_disrupt_s8@49999](d2_disrupt_s8/screenshots/frame_049999.png) | 1.529 | 0.013 | 0.010 | 142.2 |

### `d2_disrupt_s9` (seed 9)

D2 flexibility + disruption: same blockage, but with self-model noise added (p=0.05, 50 frames, mag 0.5). D2 FAIL: disrupted R (0.784) < intact R (0.857) — the self-model does not protect flexibility after blockage.

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![d2_disrupt_s9@0](d2_disrupt_s9/screenshots/frame_000000.png) | 0.000 | — | 0.021 | 0.0 |
| 12500 | ![d2_disrupt_s9@12500](d2_disrupt_s9/screenshots/frame_012500.png) | 1.816 | 0.364 | 0.031 | 422.9 |
| 25000 | ![d2_disrupt_s9@25000](d2_disrupt_s9/screenshots/frame_025000.png) | 1.771 | 0.451 | 0.021 | 399.7 |
| 37500 | ![d2_disrupt_s9@37500](d2_disrupt_s9/screenshots/frame_037500.png) | 0.960 | 0.446 | 0.021 | 1.7 |
| 49999 | ![d2_disrupt_s9@49999](d2_disrupt_s9/screenshots/frame_049999.png) | 0.449 | 0.365 | 0.042 | 3.2 |

### `j1_desat_bg0_s10` (seed 10)

J1 free-energy HIGH regime (still in flight): brain_gain=0 with neuron damage (p=0.05, 200 frames) — the brain can no longer act, so aggregate drive error F should stay high. Pooled with e1/base to test whether N is an inverted-U in F. No compact metrics record yet (not salvaged), so metric columns are unavailable.

_No compact metrics record for this task yet._

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![j1_desat_bg0_s10@0](j1_desat_bg0_s10/screenshots/frame_000000.png) | — | — | — | — |
| 5000 | ![j1_desat_bg0_s10@5000](j1_desat_bg0_s10/screenshots/frame_005000.png) | — | — | — | — |
| 10000 | ![j1_desat_bg0_s10@10000](j1_desat_bg0_s10/screenshots/frame_010000.png) | — | — | — | — |
| 15000 | ![j1_desat_bg0_s10@15000](j1_desat_bg0_s10/screenshots/frame_015000.png) | — | — | — | — |
| 19999 | ![j1_desat_bg0_s10@19999](j1_desat_bg0_s10/screenshots/frame_019999.png) | — | — | — | — |

### `j1_desat_bg0_s11` (seed 11)

J1 free-energy HIGH regime (still in flight): brain_gain=0 with neuron damage (p=0.05, 200 frames) — the brain can no longer act, so aggregate drive error F should stay high. Pooled with e1/base to test whether N is an inverted-U in F. No compact metrics record yet (not salvaged), so metric columns are unavailable.

_No compact metrics record for this task yet._

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![j1_desat_bg0_s11@0](j1_desat_bg0_s11/screenshots/frame_000000.png) | — | — | — | — |
| 5000 | ![j1_desat_bg0_s11@5000](j1_desat_bg0_s11/screenshots/frame_005000.png) | — | — | — | — |
| 10000 | ![j1_desat_bg0_s11@10000](j1_desat_bg0_s11/screenshots/frame_010000.png) | — | — | — | — |
| 15000 | ![j1_desat_bg0_s11@15000](j1_desat_bg0_s11/screenshots/frame_015000.png) | — | — | — | — |
| 19999 | ![j1_desat_bg0_s11@19999](j1_desat_bg0_s11/screenshots/frame_019999.png) | — | — | — | — |

### `j1_desat_bg0_s7` (seed 7)

J1 free-energy HIGH regime (still in flight): brain_gain=0 with neuron damage (p=0.05, 200 frames) — the brain can no longer act, so aggregate drive error F should stay high. Pooled with e1/base to test whether N is an inverted-U in F. No compact metrics record yet (not salvaged), so metric columns are unavailable.

_No compact metrics record for this task yet._

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![j1_desat_bg0_s7@0](j1_desat_bg0_s7/screenshots/frame_000000.png) | — | — | — | — |
| 5000 | ![j1_desat_bg0_s7@5000](j1_desat_bg0_s7/screenshots/frame_005000.png) | — | — | — | — |
| 10000 | ![j1_desat_bg0_s7@10000](j1_desat_bg0_s7/screenshots/frame_010000.png) | — | — | — | — |
| 15000 | ![j1_desat_bg0_s7@15000](j1_desat_bg0_s7/screenshots/frame_015000.png) | — | — | — | — |
| 19999 | ![j1_desat_bg0_s7@19999](j1_desat_bg0_s7/screenshots/frame_019999.png) | — | — | — | — |

### `j1_desat_bg0_s8` (seed 8)

J1 free-energy HIGH regime (still in flight): brain_gain=0 with neuron damage (p=0.05, 200 frames) — the brain can no longer act, so aggregate drive error F should stay high. Pooled with e1/base to test whether N is an inverted-U in F. No compact metrics record yet (not salvaged), so metric columns are unavailable.

_No compact metrics record for this task yet._

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![j1_desat_bg0_s8@0](j1_desat_bg0_s8/screenshots/frame_000000.png) | — | — | — | — |
| 5000 | ![j1_desat_bg0_s8@5000](j1_desat_bg0_s8/screenshots/frame_005000.png) | — | — | — | — |
| 10000 | ![j1_desat_bg0_s8@10000](j1_desat_bg0_s8/screenshots/frame_010000.png) | — | — | — | — |
| 15000 | ![j1_desat_bg0_s8@15000](j1_desat_bg0_s8/screenshots/frame_015000.png) | — | — | — | — |
| 19999 | ![j1_desat_bg0_s8@19999](j1_desat_bg0_s8/screenshots/frame_019999.png) | — | — | — | — |

### `j1_desat_bg0_s9` (seed 9)

J1 free-energy HIGH regime (still in flight): brain_gain=0 with neuron damage (p=0.05, 200 frames) — the brain can no longer act, so aggregate drive error F should stay high. Pooled with e1/base to test whether N is an inverted-U in F. No compact metrics record yet (not salvaged), so metric columns are unavailable.

_No compact metrics record for this task yet._

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![j1_desat_bg0_s9@0](j1_desat_bg0_s9/screenshots/frame_000000.png) | — | — | — | — |
| 5000 | ![j1_desat_bg0_s9@5000](j1_desat_bg0_s9/screenshots/frame_005000.png) | — | — | — | — |
| 10000 | ![j1_desat_bg0_s9@10000](j1_desat_bg0_s9/screenshots/frame_010000.png) | — | — | — | — |

### `j1_desat_drift_s10` (seed 10)

J1 free-energy HIGH regime, drift variant (in flight): strong environmental drift (σ=0.1) + high authority — F should be pushed up by a continuously changing rule set rather than by damage. No compact metrics record yet.

_No compact metrics record for this task yet._

| Frame | Image | N (novelty) | G (gap) | P (homeostasis) | speed |
|-------|-------|-------------|---------|-----------------|-------|
| 0 | ![j1_desat_drift_s10@0](j1_desat_drift_s10/screenshots/frame_000000.png) | — | — | — | — |
| 200 | ![j1_desat_drift_s10@200](j1_desat_drift_s10/screenshots/frame_000200.png) | — | — | — | — |
| 5000 | ![j1_desat_drift_s10@5000](j1_desat_drift_s10/screenshots/frame_005000.png) | — | — | — | — |

## Coverage notes

- Screenshots exist for **base** (5 seeds), **a1** (5), **d1_ctrl/brief/persist** (5 each),
  **d2_intact/disrupt** (5 each, long runs at frames 0/12.5k/25k/37.5k/49,999), and the in-flight
  **j1_desat_bg0** (seeds 7–11) and **j1_desat_drift** (seed 10) runs. See "Coverage" above for
  exact per-task frame lists; ~200 PNGs at snapshot time.
- The e1 authority-sweep family (the bulk of the dataset) had no key-frame captures in this pass;
  its results live in `summary.json` and the analysis plots in `plots/`.
- Frames shown per task follow each dir's `keyframes.json`; where a run was interrupted, later
  frames are simply absent.
