# Somatic Coupling — Experiment Results

> All runs are one computation. Positive results are NECESSARY evidence for the structural dynamics; NO result here can establish consciousness (theory §17).

| Test | Pass? | Key numbers | Note |
|------|-------|-------------|------|
| H1_inverted_u_authority | FAIL |  | NOT distinctive (edge-of-chaos also predicts this). Distinctive content is H2/D/J. |
| H2_tradeoff_triangle | FAIL | corr_N_G=-0.719, corr_P_G=0.628, partial_corr_N_P_given_G=-0.384 | Pass needs N up with G, P down with G, AND N not fully explained by G alone. |
| H3_body_autonomy | PASS | collapse_ratio=0 | Pass if novelty collapses as matrix forces -> 0. |
| H4_environmental_generativity | FAIL |  | Pass ONLY if static late-N decays AND drifting sustains above it. If static does not decay (particle life stays generati |
| H5_coupling_plasticity | FAIL | damage_p=0.005, baseline_N=1.14, post_event_mean_N=1.05, graceful_frac=0.9 | Pass if BOTH: (graceful) P recovers to >=90% of pre-event baseline after damage, AND (creative) post-damage novelty bump |
| H6_learning_sustains | FAIL |  | Pass if learning sustains late-run N above frozen at equal authority (protocol timescale: long_frames run). |
| J1_free_energy_inverted_u | FAIL |  | Pass if N peaks at intermediate F (distinctive vs H1). |
| J2_reflexivity_floor | PASS |  | Pass if G plateaus above 0 even at max authority (gap does not close). Multi-seed: mean asymptote per gain across seeds  |
| A2_report_correlates | FAIL | mean_true_r=-0.0342 | Pass if a majority of seeds show |corr(h,G)| above the shuffle null at p<0.01 with consistent sign (multi-seed; was sing |
| L0_linear_probe | PASS | mean_speed_R2=0.989, momentum_R2=0.99, entropy_R2=0.93 | Level-0 evidence: is any P-state variable linearly readable from h(t)? |
| L2_latent_dynamics | PASS | spectral_corr=0.799, lambda_latent=nan, lambda_Pstate=nan, lambda_ratio=nan | Strongest single test: does latent h(t) share the spectrum / Lyapunov of P? Now uses a structured P-state surrogate + de |
| L4_ood_generalization | PASS | linear_fit_r2=0.97 | Pass if behavior degrades smoothly/predictably with physics perturbation (learned the law). Abrupt collapse => memorized |
| D1_drive_persistence | FAIL |  | Pass if T_reengage after damage RISES monotonically with disruption level (self-model amplifies drive persistence). Seco |
| A1_report_not_dynamics | PASS | coupling_control=0.345, coupling_disrupted=0.273, behavior_control=0.0585, behavior_disrupted=0.0487, report_degradation | Pass if report-dynamics coupling degrades MORE than behavior (dissociation). If both collapse together the self-model an |
| A3_overreport_quiet | FAIL | lowG_report_ctrl=0.334, lowG_report_disrupt=0.364, highG_report_ctrl=0.3, highG_report_disrupt=0.374, inflation_lowG=1.0 | Pass if the disrupted report inflates MORE in quiet (low-G) domains than active ones (asymmetric over-reporting, §8.3).  |
| D2_flexibility_blockage | FAIL | R_intact=0.857, R_disrupted=0.784 | Pass if behavioural repertoire diversity is HIGHER with an intact self-model after blockage (flexibility); lower when di |
| L1_causal_intervention | FAIL | mean_decay_frac=-3.52 | Pass if the latent kick's effect on dynamics decays (self-corrected) within ~60 frames. If it persists, the net has no c |
