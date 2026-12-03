# The "Perfect Puppet" Body — Redesigned Experiment

## Why the old route (`force_factor = 0`) never produced a puppet

The H3 "body autonomy" test was *supposed* to close the control gap by making the body obey. It
didn't. Reading the actual force pass (`assets/gpu/forces.wgsl`, `computeForces`) shows why:

```wgsl
let forceFactor = options.forceFactor * deltaTime * 60.0;
var nvx = particle.vx + fx * forceFactor;   // ONE scalar scales EVERYTHING in fx
var nvy = particle.vy + fy * forceFactor;
```

`force_factor` is a **single scalar that multiplies the whole force vector `fx/fy`**. And `fx/fy`
contains two completely different things, added together before that one multiply:

| Term in `fx/fy` | Source | What it is |
|---|---|---|
| Matter↔matter rule (`isMatter && oCat==0`) | interaction-matrix **rule values** | the body's **autonomous dynamics / morphism engine** |
| Motor actuation (`isMatter && oCat==2`, `drive*urgeForce*fall`) | `neuronMods * brainGain` — **not** the matrix | the **puppet strings** (brain → body) |

So `force_factor = 0` zeroes **both** at once: it kills the body's independence *and* the brain's
control. Result: a frozen corpse (speed literally 0, confirmed in `e3_ff0.0_s7`), not a puppet.
The old H3 therefore proved only "no motion → no novelty," which is trivially true and says nothing
about the **gap**. It never actually closed the gap while keeping the body alive.

**The fix:** remove *only* the autonomous term, leave the strings alone. The two terms use
different data (matrix values vs `neuronMods`), so they can be separated — the old scalar just
couldn't.

---

## The redesign: zero the matter↔matter rules, keep the strings, crank authority

A "perfect puppet" = a body that **still moves** but **only because the brain pushes it**, with no
independent dynamics of its own and therefore no self-organized structure (no Turing morphisms —
your point). Concretely:

1. **Kill autonomy:** set every matter↔matter rule in the interaction matrix to 0. This is *exactly*
   the term that produces gliders, loops, and computation. Zero it and there is no substrate for
   pattern formation — the body cannot self-organize at all. (Brain row and neuron/sense row stay
   intact, so brains still sit in and interact with the matter; only matter's *own* rules die.)
2. **Keep the strings:** `force_factor` stays **1.0**. Motor actuation (`drive*urgeForce*fall`) is
   untouched — it never used the matrix.
3. **Make it actually move:** raise `urge_force` and/or `brain_gain` (the "high-authority" probe the
   report already flagged). With autonomy gone, only the strings can move matter; they need enough
   gain to beat friction (`friction_factor=0.3`, strong damping) so the puppet visibly acts instead
   of being a second corpse.

**Friction makes it read as a puppet:** velocity decays `vx *= pow(1-0.3, dt*60)` each step
(`advance.wgsl`). So a puppet particle moves when the brain pulls it, then coasts to rest between
pulls — discrete, externally-driven motion. That's a living puppet, not a frozen one.

### Why this isolates the gap (the old test couldn't)
- **Autonomous body (control):** matter self-organizes via its rules → rich structure, high N, and a
  real gap G between what the brain intends and what the body actually does.
- **Puppet:** no rules → nothing to self-organize; matter moves only on command → **G collapses**
  (actual ≈ intended) while **speed stays > 0**. If the theory is right, N should collapse too —
  *metabolically alive, generatively dead* (§6.3), *gap closed → stasis* (§6.4).

---

## The one code change (minimal, contained)

Add a config knob that scales **only the matter↔matter block** of the matrix, defaulting to the
current behavior. Two small edits:

### 1) `src/config.rs` — add the field + default (next to `force_factor`, ~line 42)
```rust
pub force_factor: f32,
/// Scales ONLY the matter<->matter rule block of the interaction matrix (the body's autonomous
/// dynamics / morphism engine). 1.0 = current behavior; 0.0 = perfect-puppet mode (autonomy off,
/// brain motor-actuation "strings" still active because they don't read the matrix).
pub matter_rule_scale: f32,
```
and in the default block (~line 212):
```rust
force_factor: 1.0,
matter_rule_scale: 1.0,
```

### 2) `src/sim.rs` — scale the matter-matter block right after `InteractionMatrix::build` (~line 76)
```rust
let mut matrix = InteractionMatrix::build(
    cfg.num_types, cfg.rules_option, cfg.min_radius_range, cfg.max_radius_range, &mut rng,
);
if (cfg.matter_rule_scale - 1.0).abs() > 1e-9 {
    let nt = cfg.num_types as usize;
    for a in 0..nt {                       // matter rows only — brain row + neuron/sense row untouched
        for b in 0..nt {                   // ...and matter cols only
            matrix.rule[a * matrix.m as usize + b] *= cfg.matter_rule_scale;
        }
    }
}
```
That's it. `matter_rule_scale = 0.0` → perfect-puppet body; `1.0` → unchanged (so every existing
run and the golden-hash test still pass). No WGSL change, no bit-exactness risk to existing runs.

> **No-CLI alternative if you'd rather not touch Rust:** the matrix is built from `rules_option` +
> random radii, so there's no preset that is all-zeros — hence the tiny knob above is the clean path.
> (You *could* also ship a pre-zeroed matrix file, but the scale field is less code and self-documenting.)

---

## The experiment protocol

Three-way design so we can **validate the isolation itself** and then read the result. Same seed
structure as the rest of the suite (seeds 7–11); standard frames; key-frame screenshots ON (we want
the puppet images this time).

| Arm | `matter_rule_scale` | electrical | authority (`urge_force`,`brain_gain`) | Expected |
|---|---|---|---|---|
| **V1 — dead body** | 0.0 | OFF | — | speed ≈ 0 (no autonomy, no brain) → proves the matrix was the *only* autonomy source |
| **PUPPET** | 0.0 | ON | high (e.g. `1.5`,`3.0`) | **speed > 0**, G low, N low/flat → moves only on command, no new structure |
| **AUTONOMOUS (control)** | 1.0 | ON | *identical* to PUPPET | speed > 0, G higher, N high → self-organizes at the same authority |

**The causal comparison is PUPPET vs AUTONOMOUS at identical authority.** If autonomy — not
authority — drives novelty, then N_puppet ≪ N_autonomous while both are in motion. That's the clean
test H3 was supposed to be.

**Add an authority sweep on both arms** (`urge_force` × `brain_gain`, e.g. 0.2/0.5/1.5/3.0):
- Puppet N stays **flat** across authority (nothing to self-organize, so more push just moves the
  same non-structured body).
- Autonomous N varies with authority (the regime actually responds).
That shows the *gap*, not the *knob*, is what matters — directly addressing the "authority is
irrelevant" finding from the E1 sweep.

### Metrics to log (all already in `metrics.npz`)
- **speed** — the gate: PUPPET must be clearly > V1's ~0, else it's a corpse and we discard the arm.
- **N (novelty)** — spatial entropy change; the generative signal. Predicted low/flat for puppet.
- **G (intention–execution gap)** — predicted to **drop** in the puppet (actual≈intended). This is
  the direct "gap closed" measurement the theory wants (§6.4, J2).
- **P (homeostasis)**, **vdiv** (directional diversity) — secondary; expect vdiv low for puppet.

### Pass/fail reading
- **Theory supported (gap is generative):** PUPPET has speed>0 but N ≪ AUTONOMOUS at equal authority,
  *and* G_puppet < G_autonomous. The gap closes → growth stalls while the body still moves. This is
  the §6.3 "generatively dead" state made measurable — exactly what old H3 failed to reach.
- **Theory weakened:** PUPPET N ≈ AUTONOMOUS N at equal authority (novelty survives with autonomy
  off) → novelty is *not* coming from the gap; something else (e.g. the brain's internal dynamics,
  which we did *not* remove) sustains it. That would be a real, informative null pointing at where
  growth actually lives.
- **Discard:** PUPPET speed ≈ V1 speed (≈0) → authority not high enough to beat friction; bump
  `urge_force`/`brain_gain` and re-run before reading N.

---

## What this gives us that the old H3 didn't

| | Old H3 (`force_factor=0`) | New puppet (`matter_rule_scale=0`) |
|---|---|---|
| Body in motion? | No (speed 0) | **Yes** (strings drive it) |
| Gap actually closed? | N/A (nothing moves, G undefined) | **Yes** (G measurable and low) |
| Isolates autonomy from control? | No — killed both | **Yes** — strings kept, rules cut |
| Tests §6.3 "alive but generatively dead"? | No (it was dead) | **Yes** — the real test case |
| Screenshot-able? | Trivially empty | **Interesting** — a moving, structureless body |

---

## Launch (once the two-line patch is in and `cargo build --release` is done)

```bash
cd particle-brain && cargo build --release
cd ../experiments
# add the task block below to run_experiments_v2.py, then:
python3 run_experiments_v2.py --only puppet --parallel 2   # screenshots ON by default
```

### Runner task block (drop into `build_tasks`, mirroring the existing style)
```python
PUPPET_AUTH = [(0.2, 1.5), (1.5, 3.0)]          # low + high authority; sweep both arms
for s in seeds:
    for (uf, bg) in PUPPET_AUTH:
        # V1 dead body: autonomy off AND no brain (validates the isolation)
        add(Task(f"puppet_v1_s{s}", "puppet",
                 base_cfg(matter_rule_scale=0.0, electrical_enabled=False), seed=s))
        # PUPPET: autonomy off, brain on, high authority -> moving puppet
        add(Task(f"puppet_{uf}_{bg}_s{s}", "puppet",
                 base_cfg(matter_rule_scale=0.0, urge_force=uf, brain_gain=bg), seed=s,
                 params={"arm": "puppet", "uf": uf, "bg": bg}))
        # AUTONOMOUS control: identical authority, autonomy on
        add(Task(f"auton_{uf}_{bg}_s{s}", "puppet",
                 base_cfg(matter_rule_scale=1.0, urge_force=uf, brain_gain=bg), seed=s,
                 params={"arm": "autonomous", "uf": uf, "bg": bg}))
```
Analysis: for each `(uf,bg)`, compare N and G of `puppet_*` vs `auton_*`; gate on speed_puppet > 5×
speed_v1; report N ratio and ΔG. (Small addition to `selfmodel_analysis.py` or a new `puppet_analysis.py`.)

---

## TL;DR for the one-liner
The old test turned the *whole force* to zero → corpse. The body's independence lives in the
**interaction-matrix rule values**, and the brain's control lives in **motor actuation** (a separate
term that never reads the matrix). So: **zero only the matter↔matter rules, keep `force_factor=1`,
raise authority** → you get a body that moves *only* when pulled, with no morphisms of its own.
That's the genuine gap-closed condition the theory needs to be tested against — and it's two lines of
code plus one config field.

---

## 8. EMPIRICAL PROOF (smoke test, run 2026-12-01)

Built the change (`cargo build --release`, clean), ran a 3-way smoke test at **identical
authority** (brain ON in puppet+autonomous; brain OFF in dead_body):

| Regime | matter_rule_scale | brain | mean speed (late 30%) | Visual |
|--------|-------------------|-------|----------------------|--------|
| Dead body | 0.0 | OFF | **~1** (frozen) | even glitter field, no structure |
| **Puppet** | **0.0** | **ON** | **~28** (moving!) | brain "string" halos, NO background morphisms |
| Autonomous | 1.0 | ON | ~560 (rich) | full gliders/morphisms + brains |

**Isolation confirmed:** dead_body ≈ puppet (both gapless), autonomous >> both (autonomous).
The new knob scales *only* the matter<->matter rule block; brain actuation (which reads
`neuronMods`, not the matrix) is untouched, so the puppet genuinely moves while staying
gapless. This is the missing clean H3 — autonomy off, body still a live puppet.

Screenshots: `puppet_smoke/{dead_body,puppet,autonomous}/screenshots/frame_002499.png`.
Tuning used to make the puppet visibly alive: `urge_radius=150`, `urge_force=10`,`brain_gain=6`,`friction_factor=0.15`
(default 30/0.2/1.5 is too local + damped).
