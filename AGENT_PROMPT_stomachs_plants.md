# Agent Prompt: Implement Stomachs & Plants for M-Family Experiment

## Your Task

Implement the **stomachs-and-plants metabolic cycle** in `particle-brain` so that the
M-family experiment (metabolic behavioral-diversity × morphological constraint) can run.

The design spec is at: `sandbox/particle-brain/docs/stomachs-and-plants.md`
The experiment design is at: `sandbox/experiments/METABOLIC_COMPLEXITY_EXPERIMENT.md`

**You are implementing the binary side.** The Python harness (`run_experiments.py`) is already
wired — it passes config fields like `stomachs_enabled=true`, `num_stomachs=8`, etc. via JSON.
The analysis code (`selfmodel_analysis.py::analyze_m`) is also done. You just need the simulation
to accept and execute the metabolic cycle.

---

## What's Already Done (don't redo)

| Component | Status | Location |
|-----------|--------|----------|
| Config fields (all 25 stomach/plant params) | ✅ Added with defaults | `src/config.rs` |
| `total_particles()` includes stomachs+plants when enabled | ✅ Updated | `src/config.rs` |
| Stub module with function signatures + TODO comments | ✅ Created | `src/stomach_plant.rs` |
| Module declared in lib.rs | ✅ Done | `src/lib.rs` |
| Harness task definitions (M-family, 60 runs) | ✅ Done | `run_experiments.py` |
| Analysis code (interaction test, N-collapse) | ✅ Done | `selfmodel_analysis.py` |
| Experiment design doc with predictions | ✅ Done | `METABOLIC_COMPLEXITY_EXPERIMENT.md` |

**The stub compiles.** Run `cargo check` to verify before you start.

---

## What You Need to Implement (in order)

### Step 1: Particle initialization for stomachs & plants

In `Sim::new()` (`src/sim.rs`), after the existing particle init loop (matter, brains, motors,
sense, clone pool), add initialization for stomachs and plants when `cfg.stomachs_enabled`:

```rust
// After clone pool init:
if cfg.stomachs_enabled {
    let matter_count = cfg.num_particles as usize;
    let brain_count = (cfg.num_brains + cfg.num_clone_pool) as usize;
    let motor_count = cfg.num_neurons as usize;
    let sense_count = cfg.num_sense_neurons as usize;
    let clone_count = cfg.num_clone_pool as usize;
    let stomach_base = matter_count + brain_count + motor_count + sense_count + clone_count;
    
    for i in 0..cfg.num_stomachs as usize {
        let idx = stomach_base + i;
        particles[idx].particle_type = (bands.dormant_type() + 1 + i as u32) as f32;
        particles[idx].control = 0.5; // initial hunger
    }
    for i in 0..cfg.num_plants as usize {
        let idx = stomach_base + cfg.num_stomachs as usize + i;
        particles[idx].particle_type = (bands.dormant_type() + 1 + cfg.num_stomachs + i as u32) as f32;
        // Plants get fixed positions (corners + center for 5):
        let pos = match i {
            0 => (100.0, 100.0),
            1 => (500.0, 100.0),
            2 => (300.0, 300.0),
            3 => (100.0, 500.0),
            _ => (500.0, 500.0),
        };
        particles[idx].x = pos.0;
        particles[idx].y = pos.1;
    }
}
```

Also instantiate `StomachPlantState::new(&cfg)` and store it in the `Sim` struct (add a field).

### Step 2: Force computation

Implement `compute_metabolic_forces` in `src/stomach_plant.rs`. The spec is in
`docs/stomachs-and-plants.md` §4. Key points:

- All forces are **weak** (0.05–0.15 magnitude, vs matrix peaks of ±1.0).
- Use the spatial grid (`Binned`) for neighbor queries — same pattern as `physics::compute_forces`.
- Gate food forces on `eaten[i] == 0.0`.
- Brain↔stomach is a two-regime force: repel < 12 units, attract (sin bump) 12–55 units.

**Integration:** Call this from `Sim::step()` after the existing `compute_forces` call, adding
to the same force accumulators. OR: add it as a separate pass that writes to `self.scratch`.

The simplest approach: after step 7 (compute_forces) in `Sim::step`, add:
```rust
// 7b. Metabolic forces (stomach/plant/food)
if self.stomach_plant.enabled() {
    // You'll need per-particle force accumulators here.
    // The cleanest way: create temp fx/fy arrays, call compute_metabolic_forces,
    // then add to scratch before the copy in step 8.
}
```

### Step 3: Eating + seeding pass

Implement `eat_and_seed` in `src/stomach_plant.rs`. The spec is §6. Key points:

- Called after `advance` (step 9), before lifecycle (step 11).
- Iterate stomachs in index order for determinism.
- "Nearest food" = min dist², tiebreak by lower particle index.
- When a stomach eats: set `eaten[i] = 1.0`, zero the food's velocity, reset hunger to 1.0.
- When a plant seeds: find a held (eaten) food particle, set `eaten[i] = 0.0`, give it a small
  random velocity kick (`rng.gauss() * 1.0`).

**Integration in `Sim::step`:**
```rust
// 10. Metabolic pass (eat + seed)
if self.stomach_plant.enabled() {
    stomach_plant::eat_and_seed(
        &mut self.particles, &self.bands, &self.cfg,
        &mut self.stomach_plant, &mut self.rng,
    );
}
```

### Step 4: Brain adjacency effects

Implement `brain_adjacency_effects` in `src/stomach_plant.rs`. The spec is §7. Key points:

- Returns per-brain `(attention, gain_mult, sense_mult)` tuples.
- Called from `brain::step` before the forward pass.
- The attention boost multiplies food-color sense inputs: `x[j] *= 1.0 + attention`.
- The gain mult scales motor output: `drive = neuron_mods[m] * brain_gain * gain_mult`.
- The sense mult scales all sense signals: `signal *= sense_mult`.

**Integration in `brain::step`:** After gathering `x[]` from owned senses, apply the attention
boost to food-color channels. For motor gain and sense sensitivity, you can either pass the
multipliers into the force pass or apply them where the relevant values are computed.

The simplest approach for v1: just do the attention boost (one multiplication per food-color
sense input). Skip motor gain and sense sensitivity initially — they're secondary effects.

### Step 5: Plant friction override

In `physics::advance`, use `stomach_plant::effective_friction` instead of the uniform friction
for plant particles. This makes plants quasi-static (95% velocity decay per frame).

### Step 6: .pbz output extension

The writer needs to serialize the `eaten[]` array and stomach/plant state so the Python harness
can read them. Add after the existing brain block in the .pbz format:

```
u32  num_stomachs_plants   # = num_stomachs + num_plants (0 if disabled)
f32  metabolic_state[num_stomachs_plants * 4]  # hunger/stored, timer, cooldown, reserved
u32  eaten_len             # = num_particles
f32  eaten_flags[eaten_len] # 0=active, 1=eaten
```

Update `src/writer.rs` to write these fields. The Python parser in `run_experiments.py` will need
a matching update (but that's a small change — just read the extra bytes).

### Step 7: Update `state_hash()`

Include `eaten[]` and stomach/plant state in the hash so determinism is preserved.

---

## Verification Checklist

After each step, run:
```bash
export RUSTUP_HOME="/home/kaila/.rustup" CARGO_HOME="/home/kaila/.cargo" PATH="/home/kaila/.cargo/bin:$PATH"
cd sandbox/particle-brain
cargo check          # compiles
cargo test           # existing tests still pass (determinism, force shape, etc.)
```

**Full end-to-end test** (after all steps):
```bash
# Run a single M-family task with minimal frames to verify the pipeline:
cd sandbox/experiments
python3 run_experiments.py --only m --with-metabolic --frames 500 --seeds 1 --backend gpu
```

This should produce a .pbz file, parse it, compute metrics, and (if the stomachs are eating)
show non-zero `food_eaten` in the telemetry.

**Determinism check:** Run the same task twice, compare state hashes:
```bash
python3 run_experiments.py --only m --with-metabolic --frames 200 --seeds 1 --backend cpu
# Note the hash from the output. Run again. Hashes must match.
```

---

## Key Files to Read First

| File | Why |
|------|-----|
| `docs/stomachs-and-plants.md` | Full design spec (forces, state encoding, pipeline) |
| `src/sim.rs` (lines 58–256) | Sim::new and Sim::step — where you integrate |
| `src/physics.rs` (compute_forces, advance) | Force pass pattern to follow |
| `src/spatial.rs` (Grid, Binned, build_grid) | Spatial hash for neighbor queries |
| `src/brain.rs` (step, capture) | Brain step integration point for adjacency effects |
| `src/writer.rs` | .pbz serialization format |
| `src/stomach_plant.rs` | Your stub with TODOs — fill these in |

---

## Design Constraints

1. **Determinism is sacred.** All iteration orders must be fixed (index order). All "nearest"
   queries use (dist², index) tiebreak. RNG draws happen at fixed points in the per-frame stream.
   The existing `cargo test` suite includes determinism tests — they must pass.

2. **Weak forces only.** Metabolic forces are 0.05–0.15 magnitude. They shape drift over
   hundreds of frames but never override the matrix forces (which peak at ±1.0 × force_factor).
   If your implementation makes stomachs snap to food instantly, your forces are too strong.

3. **No new particle fields.** The 11-float Particle layout is fixed (WGSL stride). Stomach/plant
   state uses repurposed floats (`control`, `signal`, `goal_b`, `drive_target`, `drive_scale`)
   as documented in the spec §3.

4. **Disabled by default.** When `stomachs_enabled = false` (the default), ALL metabolic code is
   skipped. The existing test suite and all existing experiments must be unaffected.

5. **CPU/GPU parity.** For v1, implement CPU-only. The GPU path can be added later. The harness
   currently runs with `--backend gpu` but the binary falls back to CPU if GPU isn't available
   for the new code paths. Actually: just make sure `cargo build --release` works and the headless
   mode runs. The existing GPU render path doesn't need to handle stomachs/plants yet (they can
   be rendered as colored dots in a later pass).

---

## Scope Control

**Do:**
- All 5 force types (§4.2–4.6)
- Eating pass (§6.1)
- Seeding pass (§6.2)
- Brain attention boost (§7.2) — the core adjacency effect
- Plant friction override (§5.1)
- .pbz output for eaten[] and metabolic state
- state_hash() update

**Don't (yet):**
- Motor gain boost / sense sensitivity boost (§7.4–7.5) — secondary, skip for v1
- Neural damage repair from stomachs (§7.3) — not needed for M-family
- Rendering (stomachs/plants as colored dots) — headless mode doesn't render
- Multiple food colors — single `food_color` is sufficient
- Stomach death / plant growth — lifecycle extensions, not core

---

## After Implementation: Run the Experiment

Once the binary works end-to-end:
```bash
cd sandbox/experiments
# Quick smoke test (1 seed, 500 frames):
python3 run_experiments.py --only m --with-metabolic --frames 500 --seeds 1 --backend gpu

# Full M-family (5 seeds, 20k frames, ~1h on GPU):
python3 run_experiments.py --only m --with-metabolic --frames 20000 --seeds 5 --backend gpu

# Check results:
python3 -c "import json; d=json.load(open('results/summary.json')); print(json.dumps(d['verdicts'].get('M_metabolic_complexity', {}), indent=2))"
```

The verdict should show a G_table (4×3 grid), constraint effects per brain size, and an
interaction_r. If interaction_r < -0.3 with ≥3 valid brain sizes → PASS.
