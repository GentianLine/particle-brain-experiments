# Somatic Coupling — Screenshots from Interesting Experiments (2026-12-01)

A curated set of the frames that best make the results visible, paired with the finding each one
illustrates. The full gallery (all ~230 frames, filterable by experiment family, click-to-zoom) is in
[`screenshots.html`](./screenshots.html). An HTML version of this page is [`screenshots_highlights.html`](./screenshots_highlights.html).
Verdicts and data-integrity notes are in
[`REPORT_2026-12-01.md`](./REPORT_2026-12-01.md).

> **Reading note.** The single most important result — the **N–G anti-correlation** (novelty tracks
> *success*, not error; corr = −0.719 multi-seed) — is a statistical relationship *across runs* and
> cannot be read off any single frame. Everything below shows the **structural** stories: how brains
> emerge, what a controller-removed world looks like, and how disruption changes the body.

---

## 1. Brain emergence — `base` (control)

The signature image of the whole project. The control run starts as a diffuse field of matter and
self-organizes into distinct ring-shaped brains (pink urge core → orange motor-neuron ring → purple/green
sense halos). This is the structural core made visible: "body" and "mind" are separate components that
co-organize over ~2,000 frames.

| Frame 0 — the blank world | Frame 19,999 — brains emerge |
|---|---|
| ![base f0](base_s7/screenshots/frame_000000.png) | ![base f19999](base_s7/screenshots/frame_019999.png) |

**Why it matters:** the L0/L2 passes (speed R²=0.989, spectral corr 0.799) say the brain *tracks* this
body at level 0 and shares its timescale — but only after these brains have formed. The emergence window
is where the "somatic coupling" structure actually exists.

---

## 2. Controller removed — `j1_desat_bg0` (J1 high-free-energy regime)

In this run **brain_gain = 0 with neuron damage**: the controller can no longer act, so aggregate drive
error F is held high. Compare its late frame to the control above — the morphology is visibly different
(saturated purple/blue cores, cyan halos, red clusters). This is a structural signature of the desaturated
regime that J1 was built to probe.

| Frame 0 | Frame 19,999 — desaturated regime |
|---|---|
| ![j1 f0](j1_desat_bg0_s8/screenshots/frame_000000.png) | ![j1 f19999](j1_desat_bg0_s8/screenshots/frame_019999.png) |

**Why it matters:** J1 tests whether novelty N is an inverted-U in free energy F. The family was still
running when this snapshot was taken (not yet salvaged to `metrics.npz`), so the *verdict* is pending —
but these frames are what the high-F arm looks like, and they already show a distinct regime rather than
a smooth continuation of control.

---

## 3. Flexibility under blockage — `d2_intact` vs `d2_disrupt` (D2)

Motor blockage cuts the top-3 most active motors ("the obvious path"). The question is whether an intact
self-model *protects* behavioral flexibility after the cut.

| Intact self-model (R = 0.857) | Disrupted self-model (R = 0.784) |
|---|---|
| ![d2 intact f49999](d2_intact_s7/screenshots/frame_049999.png) | ![d2 disrupt f49999](d2_disrupt_s7/screenshots/frame_049999.png) |

**Why it matters:** both worlds stay organized after blockage, but the disrupted one loses more repertoire
diversity (0.784 < 0.857, below the 1.1× pass bar). **D2 FAILS** — the self-model does not amplify
flexibility. Side-by-side this is the clearest visual of the result: disruption costs flexibility even when
the body is intact.

---

## 4. Report vs behavior dissociation — `a1` (A1)

Self-model noise is injected into the latent output for the whole run. The world still organizes, but the
internal *report* degrades more than *behavior* does.

| Frame 0 | Frame 49,999 — disruption applied throughout |
|---|---|
| ![a1 f0](a1_s7/screenshots/frame_000000.png) | ![a1 f49999](a1_s7/screenshots/frame_049999.png) |

**Why it matters:** A1 is the cleanest multi-seed **PASS** in the dataset — report–dynamics coupling
degrades ~21% while behavior degrades only ~17%. Combined with L0 (the report linearly reads out speed/
momentum) and A2 (the report does *not* track the gap), this says the brain carries an **activity-level
report**, not a goal-level self-model. The frame shows the body staying coherent while the "inner state"
is being perturbed — the visual face of that dissociation.

---

## What you can't see in a single frame (and where to look instead)

| Finding | Why it's not visible per-frame | Where it lives |
|---|---|---|
| **N–G anti-correlation** (corr −0.719) | A correlation across the whole parameter space, not a local feature | `plots/h2_triangle.png`, §3.2 of the report |
| **Authority saturation** (E1 flat) | 104 near-identical worlds; no single frame is "the" effect | `summary.json` E1 block, report §3.1 |
| **Reflexivity floor** (J2, G ≈ 0.32–0.35) | An asymptote of G(t), a time-series property | `plots/` + J2 verdict in `summary.json` |
| **Body autonomy collapse** (H3) | Requires zeroing the interaction matrix — a config change, not a frame | H3 N-by-force-factor table in `summary.json` |

**Bottom line:** the screenshots document *structure and dynamics* (emergence, regimes, disruption
effects). The generative-mechanism findings (anti-correlation, saturation, the floor) are **aggregate,
cross-run results** — read them in [`REPORT_2026-12-01.md`](./REPORT_2026-12-01.md), not here.

---

*Single-substrate caveat: positive results are necessary evidence for the structural dynamics; no result
here establishes consciousness (theory §13/§17).*
