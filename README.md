# particle-brain — Somatic Coupling Experiments

Experiments on the **particle-brain** system: a particle-life world with 12 emergent brains, where
free-drifting neurons clump into ring-shaped brains over ~2,000 frames and ride on top of a
20,000-particle body. The experiment set tests the **somatic-coupling theory** — does a brain's
internal state *track* its body, what is that tracking made of, and what happens when you damage
it.

> **Single-substrate caveat** (theory §13/§17): all runs are one computation. Positive results are
> *necessary* evidence for the structural dynamics — **no result here establishes consciousness.**

## 🌐 Published site (GitHub Pages)

The full interactive report is served from [`docs/`](./docs/index.html) by the empty-site workflow in
[`.github/workflows/pages-build-deployment.yml`](./.github/workflows/pages-build-deployment.yml):

- **Home** — landing page & site map · **📊 Dec 1 report** (all 17 test verdicts) ·
  **🔦 Screenshot gallery** (filterable, click-to-zoom, per-frame metrics) ·
  **✨ Highlights** (the frames that make the results visible) ·
  **🧪 Design** (M-family + perfect-puppet redesign) · **📈 Analysis timeline** ·
  **🗂️ Data & metrics** (per-task CSV/npz/telemetry/config downloads, plots, `summary.json`)

Live URL: <https://GentianLine.github.io/particle-brain-experiments/>

## Headline results (Dec 1 summary — 6 PASS / 11 FAIL)

- **PASS:** H3 body autonomy · J2 reflexivity floor · A1 report/dynamics dissociation ·
  L0 linear probe (speed R²=0.989) · L2 latent dynamics (spectral corr 0.799) · L4 OOD generalization.
- **FAIL:** H1 authority inverted-U · H2 trade-off triangle · H4 environmental generativity ·
  H5 creative reconfiguration · H6 learning sustains · J1 free-energy minimum · A2/A3/D1/D2/L1
  (all five self-model-amplification tests).
- **The N–G anti-correlation** — `corr(N, G) = −0.719` multi-seed: novelty tracks *success*, not
  error. The most reproducible structural fact in the dataset and the strongest candidate for
  revising the theory's generative claim.

## Repo layout

| Path | What it is |
|------|------------|
| [`docs/`](./docs/) | **The publishable GitHub Pages site** (index + explanations + links to screenshots, analysis & data). Regenerate with `python3 build_pages_site.py`. |
| [`results/`](./results/) | Raw experiment output: per-task `config.json`, `metrics.npz` compact records, `telemetry.csv`, key-frame `screenshots/`, plus `plots/`, `summary.json`, and the dated reports. |
| [`METABOLIC_COMPLEXITY_EXPERIMENT.md`](./METABOLIC_COMPLEXITY_EXPERIMENT.md) | M-family design doc (metabolic complexity × morphological constraint). |
| [`PUPPET_EXPERIMENT_DESIGN.md`](./PUPPET_EXPERIMENT_DESIGN.md) | The "perfect puppet" redesign — why `force_factor=0` failed and the fix. |
| [`ANALYSIS_2026-11-28.md`](./ANALYSIS_2026-11-28.md) · [`RESULTS_2026-11-27_interpretation.md`](./RESULTS_2026-11-27_interpretation.md) | Dated analysis trail (rendered into the site under `docs/analysis/`). |
| [`run_experiments_v2.py`](./run_experiments_v2.py) · [`salvage.py`](./salvage.py) | Runner (resumable, parallel, key-frame screenshots) + disk-bounding salvage/prune tool. |

## Regenerating the site

```bash
python3 build_pages_site.py   # wipes and rebuilds ./docs from results/ (idempotent)
```

Then commit `docs/` and push to `main` — the Pages workflow deploys it automatically.
