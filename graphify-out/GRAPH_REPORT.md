# Graph Report - hybrid-link-protection  (2026-12-10)

## Corpus Check
- 57 files · ~60,633 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 294 file(s) not represented in the graph (top: .gml 282, .csv 8, (none) 4)
- WARNING: 294 of 352 files seen (84%) have no supported extractor and are missing from this graph entirely. It may look complete while representing only part of the codebase.

## Summary
- 846 nodes · 2445 edges · 44 communities (34 shown, 10 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 54 edges (avg confidence: 0.85)
- Token cost: 15,300 input · 11,400 output

## Graph Freshness
- Built from commit: `18018f08`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- run_statistical_experiments.py
- networkx
- build_primary_paths
- normalize_edge
- steps
- utils.py
- failure_model
- run_evaluator_campaign.py
- os
- test_evaluator.py
- evaluator.py
- selection.py
- traffic_matrix.py
- pandas
- TCAM and Path Metrics
- compute_scenario_loads
- build_canonical_tables.py
- c-ta-hlp repository (implementation, runners, results, tests)
- Canonical command: python experiments/run_evaluator_campaign.py
- run_canonical_campaign.py
- simulate_failures
- evaluator_srlg.py
- bpp.py
- load_topology_with_traffic
- SRLGTopologyData
- compute_estimands_srlg
- sndlib.py
- CAIDA Rocketfuel trace directory / ISP topology data
- synthetic.py
- Repository Conventions for AI Agents
- build_canonical_figures.py
- experiments.yml
- with
- release-results
- sndlib-statistical
- srlg-campaign
- Bonferroni-corrected significance testing (README results summary)
- Cohen's d effect size (README results summary)

## God Nodes (most connected - your core abstractions)
1. `normalize_edge()` - 56 edges
2. `build_topology_data()` - 33 edges
3. `build_srlg_topology_data()` - 32 edges
4. `dijkstra()` - 31 edges
5. `simulate_failures()` - 29 edges
6. `build_primary_paths()` - 28 edges
7. `load_topology_with_traffic()` - 27 edges
8. `compute_lfc()` - 25 edges
9. `ensure_dir()` - 23 edges
10. `SRLGTopologyData` - 22 edges

## Surprising Connections (you probably didn't know these)
- `run_srlg_campaign_per_topo()` --uses--> `ExperimentConfig`  [INFERRED]
  experiments/run_evaluator_campaign.py → src/evaluator.py
- `test_srlg_topology_building()` --uses--> `SRLGTopologyData`  [INFERRED]
  tests/test_evaluator_srlg.py → src/evaluator_srlg.py
- `test_sndlib_headroom_calibration()` --calls--> `load_sndlib()`  [EXTRACTED]
  tests/test_metrics.py → src/sndlib.py
- `main()` --uses--> `NetworkTopology`  [INFERRED]
  experiments/run_demo.py → src/topology.py
- `run_compute_time()` --indirect_call--> `compute_lfc()`  [INFERRED]
  experiments/run_compute_time.py → src/lfc.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **README Evaluation Pipeline (flow resolution, capacity derating, estimands, tie-breaking)** — readme_readme_md_pipeline, readme_readme_md_fast_reroute_pipeline, readme_readme_md_capacity_derating, readme_readme_md_dual_estimands, readme_readme_md_deterministic_tie_breaking [EXTRACTED 1.00]

## Communities (44 total, 10 thin omitted)

### Community 0 - "run_statistical_experiments.py"
Cohesion: 0.08
Nodes (21): _bh_adjust(), capture_environment_metadata(), cli(), compute_statistics(), ExperimentResult, _holm_adjust(), NeverUnderperformsCheck, perturbed_traffic_matrix() (+13 more)

### Community 1 - "networkx"
Cohesion: 0.12
Nodes (12): compute_lfc_next_hops(), dijkstra(), get_primary_next_hops(), reconstruct_path(), shortest_path(), shortest_path_in_graph_minus_edge(), compute_tbfh(), test_dijkstra_triangle() (+4 more)

### Community 2 - "build_primary_paths"
Cohesion: 0.17
Nodes (16): bpp(), build_edge_to_sd_index(), find_key_links(), build_primary_paths(), _approx_A_meets(), compute_baseline_loads(), compute_delta_T(), ta_bpp() (+8 more)

### Community 3 - "normalize_edge"
Cohesion: 0.11
Nodes (15): get_forwarding_path_srlg(), select_cta_hlp_srlg(), select_optimal_ilp_srlg(), path_uses_link(), normalize_edge(), run_all_tests(), test_congestion_penalty(), test_forwarding_srlg() (+7 more)

### Community 4 - "steps"
Cohesion: 0.29
Nodes (11): steps, unit-tests, steps, steps, name, run, uses, name (+3 more)

### Community 5 - "utils.py"
Cohesion: 0.12
Nodes (6): _safe_number(), edges_undirected(), get_logger(), node_label_iter(), set_seed(), stable_seed()

### Community 6 - "failure_model"
Cohesion: 0.18
Nodes (11): default, description, options, type, failure_model, on, push, workflow_dispatch (+3 more)

### Community 7 - "run_evaluator_campaign.py"
Cohesion: 0.20
Nodes (7): generate_baseline_comparison_table(), generate_headroom_sensitivity_table(), generate_statistical_table(), generate_traffic_uncertainty_stats(), main(), run_srlg_campaign_per_topo(), generate_synthetic_srlgs()

### Community 8 - "os"
Cohesion: 0.13
Nodes (14): _aggregate(), evaluate_claim(), _filter(), format_value(), load_claims(), resolve(), main(), check_claims() (+6 more)

### Community 9 - "test_evaluator.py"
Cohesion: 0.07
Nodes (31): run_baseline_and_optimality_campaign(), run_headroom_sensitivity(), run_traffic_uncertainty_campaign(), cli(), main(), run_single_configuration(), build_selection_context(), select_cta_hlp() (+23 more)

### Community 10 - "evaluator.py"
Cohesion: 0.08
Nodes (21): lfc_coverage(), build_topology_data(), CandidateTunnel, check_tunnel_feasibility(), clear_topology_cache(), compute_all_next_hops(), compute_baseline_loads(), compute_key_links_and_candidates() (+13 more)

### Community 11 - "selection.py"
Cohesion: 0.07
Nodes (18): build_candidate(), candidate_count_weight(), candidate_overload(), candidate_volume_weight(), candidate_weight(), greedy_select(), GreedyResult, mip_select() (+10 more)

### Community 13 - "pandas"
Cohesion: 0.05
Nodes (29): cli(), _resolve_topo_path(), run_sweep(), _summarize_results(), cli(), _measure_compute_time(), run_bpp_vs_availability(), run_compute_time() (+21 more)

### Community 14 - "TCAM and Path Metrics"
Cohesion: 0.12
Nodes (12): average_path_availability(), average_path_stretch(), compute_msd_distribution(), compute_tcam_footprint(), expected_protected_fraction(), build_all_spt_paths(), links_on_path(), _walk_path() (+4 more)

### Community 15 - "compute_scenario_loads"
Cohesion: 0.13
Nodes (8): apply_capacity_constraints(), compute_delivered_per_flow(), compute_scenario_loads(), evaluate_scenario(), get_forwarding_path(), ScenarioResult, test_capacity_feasibility(), test_forwarding_logic()

### Community 16 - "build_canonical_tables.py"
Cohesion: 0.17
Nodes (16): build_baseline_table(), build_congestion_table(), build_coupling_stress_table(), build_headroom_table(), build_key_link_table(), build_set_overlap_table(), build_statistical_table(), build_topology_table() (+8 more)

### Community 17 - "c-ta-hlp repository (implementation, runners, results, tests)"
Cohesion: 0.07
Nodes (26): Geng et al. 2020 HLP BibTeX citation entry (Journal of Communications and Networks), Khan and Imran 2026 C-TA-HLP BibTeX citation entry (IEEE TNSM, under review), Canonical command: python scripts/build_comprehensive_tables.py, Canonical command: python experiments/run_comprehensive_campaign.py, Canonical command: python main.py --topology data/gml/Abilene.gml --budget 6 --trials 300, Canonical command: pip install -r requirements.txt, Canonical command: python plotting/plot_comprehensive.py, Canonical command: pytest -v (43 tests) (+18 more)

### Community 18 - "Canonical command: python experiments/run_evaluator_campaign.py"
Cohesion: 0.67
Nodes (3): Canonical command: python experiments/run_evaluator_campaign.py, Capacity headroom sensitivity sweep, Traffic uncertainty campaign (n=19 perturbed demand matrices)

### Community 19 - "run_canonical_campaign.py"
Cohesion: 0.14
Nodes (12): attach_optimality_ratio(), bh_adjust(), bonferroni_adjust(), build_statistical_comparisons(), build_traffic_uncertainty_stats(), _cell_key(), environment_metadata(), holm_adjust() (+4 more)

### Community 20 - "simulate_failures"
Cohesion: 0.17
Nodes (12): _run(), compute_lfc(), _protected_set(), _resolve_flow(), simulate_failures(), SimulationOutcome, _ring_with_attributes(), test_simulator_basic_run() (+4 more)

### Community 22 - "evaluator_srlg.py"
Cohesion: 0.14
Nodes (11): build_srlg_topology_data(), compute_delivered_per_flow_srlg(), compute_ibf_candidate_tunnels(), compute_lfc_only_scenario_loads_srlg(), compute_scenario_loads_srlg(), compute_srlg_candidate_tunnels(), enumerate_ibf_scenarios(), enumerate_srlg_scenarios() (+3 more)

### Community 23 - "bpp.py"
Cohesion: 0.16
Nodes (9): _enumerate_paths(), dfs(), exact_end_to_end_availability(), link_availability(), network_availability(), path_availability(), traffic_availability(), compute_delta_e() (+1 more)

### Community 25 - "load_topology_with_traffic"
Cohesion: 0.15
Nodes (9): run_srlg_campaign(), compute_estimands(), ExperimentConfig, load_topology_with_traffic(), run_full_campaign(), run_single_experiment(), run_single_experiment_srlg(), test_crn_reproducibility() (+1 more)

### Community 26 - "SRLGTopologyData"
Cohesion: 0.15
Nodes (9): compute_congestion_penalty(), compute_marginal_gain_with_penalty(), _edge_scenario_index(), select_hlp_2020_srlg(), select_max_traffic_cap_srlg(), select_max_traffic_srlg(), select_random_srlg(), SRLGTopologyData (+1 more)

### Community 27 - "compute_estimands_srlg"
Cohesion: 0.15
Nodes (7): perturb_traffic(), run_cell_slf(), run_cell_srlg(), run_headroom_sweep(), run_main_campaign(), SimulationResult, compute_estimands_srlg()

### Community 29 - "sndlib.py"
Cohesion: 0.21
Nodes (4): calibrate_capacities(), capacity_model_metadata(), compute_baseline_link_loads(), mean_link_load()

### Community 31 - "synthetic.py"
Cohesion: 0.24
Nodes (5): _attach_attributes(), build_synthetic_topology(), grid_graph(), ring_graph(), synthetic_topology_names()

### Community 32 - "Repository Conventions for AI Agents"
Cohesion: 0.17
Nodes (11): Canonical Results, docx/ — The "Junk Drawer", Git Hygiene, LaTeX Source of Truth, PDFs — Compiled on Overleaf, Quick Reference: Claim Resolution, Quick Reference: Rebuild Tables/Figures, Repository Conventions for AI Agents (+3 more)

### Community 34 - "build_canonical_figures.py"
Cohesion: 0.41
Nodes (7): fig_baseline(), fig_coupling(), fig_headroom(), fig_uncertainty(), label(), main(), style()

### Community 35 - "experiments.yml"
Cohesion: 0.20
Nodes (9): name, needs, runs-on, timeout-minutes, jobs, baseline-comparison, name, permissions (+1 more)

### Community 36 - "with"
Cohesion: 0.22
Nodes (9): with, body, cache, files, name, path, python-version, retention-days (+1 more)

### Community 37 - "release-results"
Cohesion: 0.25
Nodes (8): GITHUB_TOKEN, release-results, if, name, needs, runs-on, steps, env

### Community 38 - "sndlib-statistical"
Cohesion: 0.40
Nodes (5): sndlib-statistical, name, needs, runs-on, timeout-minutes

### Community 39 - "srlg-campaign"
Cohesion: 0.40
Nodes (5): srlg-campaign, name, needs, runs-on, timeout-minutes

## Knowledge Gaps
- **13 isolated node(s):** `SNDlib carrier datasets (Abilene, GEANT, Germany50, Nobel-EU) with NetFlow demand matrices`, `CAIDA Rocketfuel trace directory / ISP topology data`, `Dual estimands (unconditional and conditional failure evaluation)`, `Deterministic tie-breaking by node index and link pair tuple`, `Traffic uncertainty campaign (n=19 perturbed demand matrices)` (+8 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 374 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **10 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `jobs` connect `experiments.yml` to `steps`, `release-results`, `sndlib-statistical`, `srlg-campaign`?**
  _High betweenness centrality (0.090) - this node is a cross-community bridge._
- **What connects `SNDlib carrier datasets (Abilene, GEANT, Germany50, Nobel-EU) with NetFlow demand matrices`, `CAIDA Rocketfuel trace directory / ISP topology data`, `Dual estimands (unconditional and conditional failure evaluation)` to the rest of the system?**
  _13 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `run_statistical_experiments.py` be split into smaller, more focused modules?**
  _Cohesion score 0.07610993657505286 - nodes in this community are weakly interconnected._
- **Why does `normalize_edge()` connect `normalize_edge` to `networkx`, `build_primary_paths`, `utils.py`, `run_evaluator_campaign.py`, `test_evaluator.py`, `evaluator.py`, `selection.py`, `TCAM and Path Metrics`, `compute_scenario_loads`, `simulate_failures`, `evaluator_srlg.py`, `bpp.py`, `SRLGTopologyData`, `sndlib.py`?**
  _High betweenness centrality (0.049) - this node is a cross-community bridge._
- **Should `networkx` be split into smaller, more focused modules?**
  _Cohesion score 0.11806543385490754 - nodes in this community are weakly interconnected._
- **Why does `simulate_failures()` connect `simulate_failures` to `run_statistical_experiments.py`, `build_primary_paths`, `normalize_edge`, `utils.py`, `test_evaluator.py`, `pandas`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._
- **Should `normalize_edge` be split into smaller, more focused modules?**
  _Cohesion score 0.11397849462365592 - nodes in this community are weakly interconnected._