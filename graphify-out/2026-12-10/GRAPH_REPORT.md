# Graph Report - hybrid-link-protection  (2026-12-08)

## Corpus Check
- 98 files · ~89,302 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 37 file(s) not represented in the graph (top: .csv 20, .tex 8, .ipynb 5)
- WARNING: 37 of 135 files seen (27%) have no supported extractor and are missing from this graph entirely. It may look complete while representing only part of the codebase.

## Summary
- 817 nodes · 2174 edges · 56 communities (26 shown, 30 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 82 edges (avg confidence: 0.85)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `18018f08`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Statistical Testing and CLI
- Base-Paper Reproduction Diagnostics
- Unified Flow Evaluator
- Compute-Time Benchmarking
- Scenario Capacity Accounting
- SRLG Evaluator Core
- SRLG Campaign Table Generators
- Headroom Sweep Diagnostics
- Consistency Verification Script
- Budget Sweep Runner
- CI Workflow Configuration
- Rocketfuel Topology Loader
- Node Iteration Helpers
- Path and Network Availability
- Comprehensive Campaign Runner
- TCAM and Path Metrics
- SRLG Candidate Generation
- SRLG Definition Loader
- Estimand Validation Tests
- GitHub Actions CI Workflow
- Audit Claims and Remaining Work
- Reporting Rules and Statistical Policy
- Base HLP Paper Summary
- Manuscript Topology Benchmarks
- Manuscript Theory and MIP
- README Claims and Overclaims
- Superseded Draft
- Superseded Drafts and Audit Status
- Abilene Topology and Key Links
- Max-Traffic Baseline and Traffic Demands
- Synthetic Topologies and Rocketfuel
- Base Paper Delta Definition
- Base Paper Target Availability
- Base Paper Topology Set
- Topological Availability Metric
- TCAM and Source Routing
- Programmable Dataplane FRR
- CASA Congestion-Aware FRR
- Unified Routing Protection
- Traffic Matrix Estimation
- IP Fast Reroute Family
- Not-Via Addresses
- Remote LFA Standard
- MRT-FRR Standard
- Micro-Loop Prevention RFC
- OSPF Segment Routing Extensions
- IS-IS Segment Routing Extensions
- Traffic Engineering Estimation
- Few-Tunnel Resiliency
- Smart Node Selection TE

## God Nodes (most connected - your core abstractions)
1. `normalize_edge()` - 48 edges
2. `C-TA-HLP` - 42 edges
3. `dijkstra()` - 34 edges
4. `simulate_failures()` - 29 edges
5. `compute_lfc()` - 27 edges
6. `build_primary_paths()` - 27 edges
7. `build_srlg_topology_data()` - 24 edges
8. `build_topology_data()` - 23 edges
9. `ensure_dir()` - 23 edges
10. `NetworkTopology` - 21 edges

## Surprising Connections (you probably didn't know these)
- `Congestion Penalty Factor Phi(e)` --semantically_similar_to--> `Continuous Congestion Penalty Phi(e)`  [INFERRED] [semantically similar]
  latex/bare_jrnl.tex → README.md
- `Congestion Penalty Factor Phi(e)` --semantically_similar_to--> `Traffic-Adaptive Gain Delta_T(e)`  [INFERRED] [semantically similar]
  latex/bare_jrnl.tex → README.md
- `OD demand skew (SNDlib static demand matrices)` --semantically_similar_to--> `HLP traffic blindness (unweighted reachability ranking)`  [INFERRED] [semantically similar]
  latex/bare_jrnl.tex → README.md
- `C-TA-HLP` --conceptually_related_to--> `Superseded TA-HLP draft with stale topology sizes and results`  [AMBIGUOUS]
  latex/bare_jrnl.tex → docx/Adaptive_HLP_Paper.md
- `Bonferroni family-wise correction (m=16)` --semantically_similar_to--> `Bonferroni-corrected significance testing (README results summary)`  [INFERRED] [semantically similar]
  latex/bare_jrnl.tex → README.md

## Import Cycles
- None detected.

## Communities (56 total, 30 thin omitted)

### Community 0 - "Statistical Testing and CLI"
Cohesion: 0.04
Nodes (61): ExperimentResult, NeverUnderperformsCheck, StatisticalComparison, _ensure_method_order(), capture_environment_metadata(), _bh_adjust(), cli(), compute_statistics() (+53 more)

### Community 1 - "Base-Paper Reproduction Diagnostics"
Cohesion: 0.06
Nodes (35): SimulationOutcome, run_table3(), run_table4(), _hop_counts_from_pred(), get_primary_next_hops(), reconstruct_path(), shortest_path(), shortest_path_in_graph_minus_edge() (+27 more)

### Community 10 - "Unified Flow Evaluator"
Cohesion: 0.14
Nodes (13): CandidateTunnel, build_srlg_topology_data(), build_topology_data(), check_tunnel_feasibility(), compute_all_next_hops(), compute_baseline_loads(), compute_key_links_and_candidates(), compute_primary_paths_all_pairs() (+5 more)

### Community 13 - "Compute-Time Benchmarking"
Cohesion: 0.15
Nodes (7): NetworkTopology, run_bpp_vs_availability(), run_compute_time(), cli(), _measure_compute_time(), run_replicate(), ensure_dir()

### Community 15 - "Scenario Capacity Accounting"
Cohesion: 0.18
Nodes (8): FailureScenario, ScenarioResult, TopologyData, evaluate_scenario(), apply_capacity_constraints(), compute_delivered_per_flow(), compute_scenario_loads(), get_forwarding_path()

### Community 3 - "SRLG Evaluator Core"
Cohesion: 0.08
Nodes (25): SimulationResult, SRLGCandidateTunnel, SRLGScenario, SRLGTopologyData, evaluate_scenario_srlg(), compute_congestion_penalty(), compute_delivered_per_flow_srlg(), compute_estimands_srlg() (+17 more)

### Community 7 - "SRLG Campaign Table Generators"
Cohesion: 0.11
Nodes (14): ExperimentConfig, generate_baseline_comparison_table(), generate_headroom_sensitivity_table(), generate_statistical_table(), generate_traffic_uncertainty_stats(), main(), run_srlg_campaign(), run_srlg_campaign_per_topo() (+6 more)

### Community 9 - "Headroom Sweep Diagnostics"
Cohesion: 0.15
Nodes (13): ProtectionResult, run_baseline_and_optimality_campaign(), run_headroom_sensitivity(), compute_hlp(), compute_lfc_scheme(), compute_max_traffic_hlp(), compute_optimal_milp(), compute_random_hlp() (+5 more)

### Community 11 - "Consistency Verification Script"
Cohesion: 0.12
Nodes (10): load_table_data(), check_cohens_d_consistency(), check_family_size_consistency(), check_jaccard_formula(), check_nobel_eu_significance(), check_opt_ratio_le_100(), check_optimal_ratio_claim(), check_test_direction_consistency() (+2 more)

### Community 12 - "Budget Sweep Runner"
Cohesion: 0.13
Nodes (9): run_sweep(), _summarize_results(), cli(), _resolve_topo_path(), cli(), main(), perturbed_traffic_matrix(), gravity_traffic_matrix() (+1 more)

### Community 6 - "CI Workflow Configuration"
Cohesion: 0.08
Nodes (24): generate_baseline_table(), generate_headroom_table(), generate_set_overlap_table(), generate_statistical_table(), generate_uncertainty_table(), get_canonical(), get_headroom(), get_perturbed() (+16 more)

### Community 16 - "Rocketfuel Topology Loader"
Cohesion: 0.23
Nodes (6): _extract_backbone_core(), load_rocketfuel(), _parse_cch(), _parse_edgelist(), _synthetic_match(), _annotate()

### Community 2 - "Path and Network Availability"
Cohesion: 0.07
Nodes (29): _walk_pred(), _walk_path(), _enumerate_paths(), dfs(), exact_end_to_end_availability(), link_availability(), network_availability(), path_availability() (+21 more)

### Community 5 - "Comprehensive Campaign Runner"
Cohesion: 0.11
Nodes (7): get_logger(), run_traffic_uncertainty_campaign(), randomized_traffic_matrix(), uniform_traffic_matrix(), load_sndlib(), _safe_number(), set_seed()

### Community 14 - "TCAM and Path Metrics"
Cohesion: 0.16
Nodes (10): average_path_availability(), average_path_stretch(), backup_overhead_ratio(), compute_msd_distribution(), compute_tcam_footprint(), expected_protected_fraction(), test_msd_distribution_cycle(), test_path_stretch_exact_shortest() (+2 more)

### Community 22 - "SRLG Candidate Generation"
Cohesion: 0.29
Nodes (3): compute_ibf_candidate_tunnels(), compute_srlg_candidate_tunnels(), generate_synthetic_srlgs()

### Community 8 - "Estimand Validation Tests"
Cohesion: 0.09
Nodes (15): compute_estimands(), run_all_validation_tests(), select_cta_hlp(), select_hlp_2020(), select_lfc_only(), select_max_traffic(), select_optimal_ilp(), select_random() (+7 more)

### Community 4 - "GitHub Actions CI Workflow"
Cohesion: 0.06
Nodes (44): name, needs, runs-on, steps, timeout-minutes, GITHUB_TOKEN, jobs, baseline-comparison (+36 more)

### Community 17 - "Audit Claims and Remaining Work"
Cohesion: 0.07
Nodes (27): Baseline: LFC Only, Baseline: Random Selection, Topology: synthetic_500 (BA), Traffic Availability T_A, Chiesa et al. 2021 - Survey of Fast-Recovery Mechanisms, Nemhauser, Wolsey & Fisher 1978 - Submodular maximization (1-1/e), RFC 8402 - Segment Routing Architecture, RFC 9855 - Topology Independent Fast Reroute using SR (+19 more)

### Community 18 - "Reporting Rules and Statistical Policy"
Cohesion: 0.11
Nodes (14): Bonferroni family-wise correction (m=16), Campaign A: results/evaluator_srlg/, Campaign B: results/evaluator_srlg2/, Common Random Numbers (CRN), SRLG evaluator (src/evaluator_srlg.py), Ergenc et al. 2021 - Service-Based Resilience / SRLG, Multi-matrix traffic uncertainty campaign, Flow-level evaluator and simulation methodology (+6 more)

### Community 19 - "Base HLP Paper Summary"
Cohesion: 0.21
Nodes (12): Base paper BPP: sort key links by Delta(e) until A(G) >= R, Base paper: A Hybrid Link Protection Scheme (Geng 2020), Base paper MNP-e via i-SPF with edge-weight inversion, Backup Path Protection (BPP), HLP (Geng 2020), Loop-Free Criterion (LFC), MNP-e, Geng et al. 2020 - HLP (JCN 22(1):46-60) (+4 more)

### Community 20 - "Manuscript Topology Benchmarks"
Cohesion: 0.29
Nodes (5): Baseline: Optimal-ILP (HiGHS), MIP Optimality Ratio (Opt. Ratio), Martello & Toth 1990 - Knapsack Problems, HiGHS branch-and-cut solver in SciPy, scipy>=1.10,<2.0 (HiGHS solver backend)

### Community 24 - "Superseded Draft"
Cohesion: 0.28
Nodes (7): OD demand skew (SNDlib static demand matrices), Topology: GEANT, Orlowski et al. 2010 - SNDlib 1.0, SNDlib carrier topologies and empirical demand matrices, Engineering Egress with Edge Fabric: Steering Oceans of Content to the World, Routing Perturbation for Traffic Matrix Evaluation in a Segment Routing Network, SNDlib carrier datasets (Abilene, GEANT, Germany50, Nobel-EU) with NetFlow demand matrices

### Community 30 - "Synthetic Topologies and Rocketfuel"
Cohesion: 0.83
Nodes (4): Topology: synthetic_1000 (BA), Spring et al. 2002 - Rocketfuel ISP Topology Measurement, Synthetic Barabasi-Albert ISP topologies, CAIDA Rocketfuel trace directory / ISP topology data

### Community 41 - "Programmable Dataplane FRR"
Cohesion: 0.50
Nodes (4): Chiesa et al. 2021 - Fast ReRoute on Programmable Switches, Programmable-dataplane fast rerouting (P4 switches, Plinko), P4Neighbor: Efficient Link Failure Recovery With Programmable Switches, Plinko: Building Provably Resilient Forwarding Tables

### Community 45 - "IP Fast Reroute Family"
Cohesion: 0.50
Nodes (4): RFC 5714 - IP Fast Reroute Framework, IP Fast Reroute (IP-FRR), InFaRR: In-Network Fast ReRouting, Robust LFA Protection for Software-Defined Networks (RoLPS)

## Ambiguous Edges - Review These
- `C-TA-HLP` → `Superseded TA-HLP draft with stale topology sizes and results`  [AMBIGUOUS]
  docx/Adaptive_HLP_Paper.md · relation: conceptually_related_to
- `C-TA-HLP` → `Campaign C: results/ top-level (single-link)`  [AMBIGUOUS]
  latex/bare_jrnl.tex · relation: conceptually_related_to
- `README Theorem 2: monotone submodularity with (1-1/e) guarantee` → `A Threshold of ln n for Approximating Set Cover`  [AMBIGUOUS]
  README.md · relation: conceptually_related_to
- `Artifact: submitted PDF (older revision)` → `Campaign C: results/ top-level (single-link)`  [AMBIGUOUS]
  latex/bare_jrnl.tex · relation: conceptually_related_to
- `Campaign C: results/ top-level (single-link)` → `Audit claim: repository internally consistent, claims match code`  [AMBIGUOUS]
  docx/Q1_Review_Audit_and_Roadmap.md · relation: conceptually_related_to
- `Multi-matrix traffic uncertainty campaign` → `Traffic uncertainty campaign (n=19 perturbed demand matrices)`  [AMBIGUOUS]
  latex/bare_jrnl.tex · relation: semantically_similar_to
- `Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing` → `Bonferroni-corrected significance testing (README results summary)`  [AMBIGUOUS]
  README.md · relation: conceptually_related_to

## Knowledge Gaps
- **42 isolated node(s):** `Ergenc et al. 2021 - Service-Based Resilience / SRLG`, `Base paper BPP: sort key links by Delta(e) until A(G) >= R`, `Base paper MNP-e via i-SPF with edge-weight inversion`, `Artifact: submitted PDF (older revision)`, `Base paper key link definition: |N_v(d)| = 1` (+37 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 339 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **30 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `jobs` connect `GitHub Actions CI Workflow` to `CI Workflow Configuration`?**
  _High betweenness centrality (0.079) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `C-TA-HLP` (e.g. with `C-TA-BPP (capacity-constrained traffic-adaptive backup path protection)` and `C-TA-HLP project overview (README)`) actually correct?**
  _`C-TA-HLP` has 2 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Ergenc et al. 2021 - Service-Based Resilience / SRLG`, `Base paper BPP: sort key links by Delta(e) until A(G) >= R`, `Base paper MNP-e via i-SPF with edge-weight inversion` to the rest of the system?**
  _42 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Statistical Testing and CLI` be split into smaller, more focused modules?**
  _Cohesion score 0.043201754385964915 - nodes in this community are weakly interconnected._
- **Why does `normalize_edge()` connect `Unified Flow Evaluator` to `Base-Paper Reproduction Diagnostics`, `Path and Network Availability`, `SRLG Evaluator Core`, `Comprehensive Campaign Runner`, `Headroom Sweep Diagnostics`, `Scenario Capacity Accounting`, `SRLG Candidate Generation`?**
  _High betweenness centrality (0.031) - this node is a cross-community bridge._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `C-TA-HLP` and `Superseded TA-HLP draft with stale topology sizes and results`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._
- **What is the exact relationship between `C-TA-HLP` and `Campaign C: results/ top-level (single-link)`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._