# M-Family: Metabolic Behavioral-Diversity × Constraint (Morphological Limit Test)

## Hypothesis Under Test

From the N–G anti-correlation finding (r = −0.79): novelty is a **stability indicator**, not an
error signal. The system explores when it's doing well, not when it's struggling.

**Extended hypothesis:** If morphological limits constrain what the body can do, then maintaining
low G (success) under increasing constraint requires more behavioral diversity — more motor/sense
neurons per brain to explore a larger action space. This creates an evolutionary pressure curve:
**morphological limit → selection for neural complexity.**

## Critical Architecture Note: "More Neurons" ≠ "Bigger Brain"

The brain network has a **fixed weight budget** (WEIGHT_BUDGET = 1024 floats). Hidden layer width H
is determined by:

```
H = max integer where S·H + H² + M·H ≤ 1024
```

where S = owned sense inputs, M = owned motor outputs. This means:

| Per-brain | H (hidden) | Interpretation |
|-----------|-----------|----------------|
| 3M + 6S   | 27        | Few options, deep processing |
| 7M + 17S  | 22        | Current baseline |
| 12M + 24S | 18        | More options, slightly shallower |
| 20M + 40S | 13        | Many options, shallow processing |

**The M-family tests "behavioral breadth under constraint," not "computational depth."**
A brain with 20 motors can try 20 different force patterns per frame; a brain with 3 can only try 3.
Under tight food constraints, the 20-motor brain has more strategies to discover. But it processes
each strategy with fewer hidden units.

This is actually a meaningful question: **under morphological constraint, is it better to have
more behavioral options (wider) or deeper reasoning per action (taller)?** The M-family answers
the "wider" side. A future extension could scale WEIGHT_BUDGET to test the "taller" side.

## Neural Clumping: Why Capture Matters

Neurons are free particles that must drift within `neuron_radius` of a brain to be captured.
The "brain size" is not set at init — it **emerges** over the first ~2000 frames as neurons drift
into capture range. To ensure well-defined brain sizes by steady state:

1. **Scale `max_neurons_per_brain` with the target** (so the cap never binds)
2. **Increase `neuron_radius` to 45** (from default 30) → faster spatial clumping
3. **Use steady-state analysis window** (last 70% of frames) → post-capture

With 12 brains in a 600×600 world and ~20 neurons per brain, each neuron needs to drift within
45 units of a brain. At normal diffusion speed (~1-5 units/frame), this takes ~100-500 frames.
By frame 2000 (10% into a 20k-frame run), capture should be complete.

## Experimental Design

### Factorial Structure

| Factor | Levels | Rationale |
|--------|--------|-----------|
| **Neurons per brain** | tiny(3M+6S), std(7M+17S), med(12M+24S), large(20M+40S) | 4 levels from "minimal" to "diverse." The std level matches the current default. |
| **Constraint** (food scarcity) | low, medium, high | Controlled via plant count + seed interval: |

Constraint levels:

| Level | num_plants | seed_interval | food_regen_rate | Expected difficulty |
|-------|-----------|---------------|-----------------|-------------------|
| Low   | 8         | 30            | High (≈1.6/s)   | All brains succeed |
| Medium| 4         | 60            | Medium (≈0.33/s)| Small brains start to fail |
| High  | 2         | 120           | Low (≈0.08/s)   | Only diverse brains succeed |

Fixed parameters:
- num_stomachs = 8, World: 600×600, Matter: 10,000 (num_types=4, food_color=0 → 2,500 food)
- num_brains = 12 (constant; we vary neurons-per-brain, not brain count)
- Frames: 20,000 (≈330 seed cycles at interval=60)

### Total Runs

4 brain sizes × 3 constraint levels × 5 seeds = **60 runs** at 20k frames each.
At ~72 fps: 60 × 20000/72 ≈ **3,700 seconds ≈ 1 hour** on GPU.

### Config per condition

```python
# For "large" brain + "high" constraint, seed 7:
{
    "num_brains": 12,
    "num_neurons": 240,           # 20 per brain × 12 brains
    "num_sense_neurons": 480,     # 40 per brain × 12 brains
    "max_neurons_per_brain": 40,  # cap = max(20, 40) → not binding
    "neuron_radius": 45.0,        # larger capture radius for faster clumping
    "num_plants": 2,              # high constraint
    "plant_seed_interval": 120,   # slow regeneration
    ... (other stomach/plant params from spec)
}
```

### Metrics (per sampled frame)

| Metric | Source | What it tells us |
|--------|--------|-----------------|
| **G** | Intention-execution gap (food-color need dominates) | Success: how well the brain satisfies its food drive |
| **N** | Novelty (spatial entropy change) | Stability indicator (from N–G finding) |
| **speed** | Mean particle speed | Activity level / metabolic throughput |
| **vdiv** | Velocity-direction entropy | Behavioral diversity in motion |

### Predictions

**If the hypothesis is correct (more behavioral diversity helps under constraint):**

1. **Main effect of constraint:** G rises, N falls as constraint increases (all brain sizes).
2. **Main effect of brain size:** G falls, N rises as neurons-per-brain increases (all constraints).
3. **Interaction (the key test):** The constraint × brain-size interaction on G is significant.
   - At low constraint: all brain sizes have similar G. Brain size doesn't matter.
   - At high constraint: small brains have G ≈ 0.5+, large brains maintain G ≈ 0.2. Gap widens.
4. **N collapse point:** For each brain size, there's a constraint level where N drops sharply.
   Larger brains' collapse point is at higher constraint.
5. **Speed drop:** Under high constraint, small brains slow down more (less food → less activity).

**If the hypothesis is wrong:**
- No interaction: brain size helps equally at all constraint levels (or not at all).
- N doesn't differentiate: even under extreme constraint, all brain sizes maintain similar N.
- G doesn't depend on brain size: the metabolic task is too easy/hard for any brain in this range.

### Analysis Plan

```python
def analyze_m(per_task):
    """Primary test: correlation between brain_size_order and constraint_effect_on_G.
    
    Pass criterion: interaction_r < -0.3 (larger brains have smaller constraint effect)
    AND at least 3 brain sizes with valid data.
    
    Secondary: N_collapse_frac and speed_drop_frac per brain size.
    """
```

## Why "Clumping" Matters for This Test

Without proper clumping (capture), the "brain size" axis is confounded:
- If a "large" brain only captures 5 of its 20 available neurons (because they're too far away),
  it's actually behaving like a "std" brain.
- The `neuron_radius=45` + 20k frame run length ensures capture completes well before the
  analysis window (last 70% = frames 6000-20000).

To verify clumping worked, check: **mean owned neurons per brain** should approach the target
(3/7/12/20) by frame 2000. If it doesn't, increase `neuron_radius` or run longer.

## What This Tests vs. Existing Experiments

| Existing | Limitation | M-family advantage |
|----------|-----------|-------------------|
| E1 (authority) | No genuine goal; N–G is epiphenomenal | Food need creates a *real* G the brain must minimize |
| E4 (disruption) | Tests damage, not constructive capability | Tests what it takes to *succeed* under limits |
| D2 (flexibility) | Random blockage, no goal structure | Metabolic task has learnable spatial/temporal structure |

The M-family is the first experiment where **success is defined by the environment** (eat food)
rather than by an internal metric. G means "am I achieving my goal?" not "am I at my setpoint?"

## Success Criteria for the Full Hypothesis Chain

If the M-family passes, the full inference chain is:

```
N–G anti-correlation (found in base runs)
  → Novelty tracks success, not error
    → System explores when stable to discover new strategies [M-family confirms]
      → Under constraint, more strategies needed → more neurons per brain
        → Evolutionary pressure: morphological limit selects for neural diversity
```

The M-family is the critical middle link. Without it, the chain is speculation. With it,
we have direct evidence that "more behavioral diversity extends the range of constraints
a system can handle" — which IS the evolutionary pressure curve.
