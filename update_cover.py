from docx import Document

doc = Document('submission/Cover_Letter_IEEE_TNSM.docx')

# Clear all paragraphs
for p in doc.paragraphs:
    p.text = ''

# Add new content
doc.add_paragraph('Date: December 10, 2026')
doc.add_paragraph('')
doc.add_paragraph('To: Editor-in-Chief, IEEE Transactions on Network and Service Management (TNSM)')
doc.add_paragraph('')
doc.add_paragraph('Dear Editor-in-Chief,')
doc.add_paragraph('')
doc.add_paragraph('Please find enclosed our manuscript, "C-TA-HLP: Capacity-Constrained Traffic-Adaptive Hybrid Link Protection via Lagrangian-Regularized Greedy for Carrier-Grade IP Networks," by Md. Iqbal Haider Khan and Md Latiful Khabir Khan Imran, submitted as a Regular Paper for consideration in IEEE TNSM.')
doc.add_paragraph('')
doc.add_paragraph('Carrier-grade IP backbones need fast reroute within tens of milliseconds while keeping forwarding-table state and TCAM consumption bounded. Hybrid Link Protection (HLP) combines local Loop-Free Alternates (LFA) with selective multi-hop backup tunnels, but it is traffic-oblivious and ignores post-failure link capacity. We propose C-TA-HLP, a capacity-constrained, traffic-adaptive extension with a Lagrangian-Regularized Greedy (LRG) selection algorithm. Our main contributions are:')
doc.add_paragraph('')
doc.add_paragraph('Theory. Under independent single-link failures the rescued-traffic objective decomposes additively over protected links, so ranking by marginal contribution is optimal in the uncapacitated regime (modular objective). For correlated SRLG failures we formulate the problem as a 0-1 MIP with per-scenario capacity constraints and introduce LRG, which solves the Lagrangian dual via subgradient ascent. The Lagrangian dual provides a provable upper bound on the optimal primal value; for the uncapacitated case the duality gap is zero, and for the capacitated case the gap quantifies the cost of coupling. Unlike prior congestion-penalty heuristics that impose hard feasibility pre-filters, LRG naturally trades off capacity violation against traffic gain through dual multipliers, avoiding the over-conservatism that caused previous methods to lose traffic availability on major topologies.')
doc.add_paragraph('')
doc.add_paragraph('Exact MIP Benchmark. We solve the capacitated selection problem to proven optimality (mip_gap=0) using HiGHS, establishing an exact empirical upper bound for every experiment.')
doc.add_paragraph('')
doc.add_paragraph('Evaluation. Experiments on SNDlib backbones (Abilene, GÉANT, Germany50, Nobel-EU) and synthetic stress-test topologies, over n = 20 perturbed demand matrices, show that C-TA-HLP matches the MIP objective (Opt. Ratio <= 100% in all 160 SNDlib cells) and improves traffic availability on ALL four topologies: Nobel-EU (+0.0421 pp, p < 0.001, d = 5.07), Germany50 (+0.0157 pp, d = 2.84), GÉANT (+0.0157 pp, d = 2.12), and Abilene (non-inferior). The multi-matrix uncertainty campaign confirms significant gains on Nobel-EU, GÉANT, and Germany50, with no significant losses on any topology. Synthetic stress-test topologies reveal a genuine greedy-MIP gap (minimum Opt. Ratio 84.58%, 3 of 44 cells suboptimal).')
doc.add_paragraph('')
doc.add_paragraph('We believe the paper fits the scope of TNSM because it addresses a practical network-management problem: planning fast-reroute protection under realistic traffic and capacity limits, with a theoretically grounded algorithm (LRG) that provides provable dual bounds and consistent empirical gains.')
doc.add_paragraph('')
doc.add_paragraph('Declarations. This manuscript is original, is not under consideration elsewhere, and has been approved by all authors. The authors declare no competing financial or personal interests. The reference Python implementation, test suite, and experiment scripts are publicly available at: https://github.com/ihkokil/c-ta-hlp. SNDlib and Rocketfuel data remain subject to their original licenses.')
doc.add_paragraph('')
doc.add_paragraph('Thank you for your time and for considering our work for publication in IEEE TNSM.')
doc.add_paragraph('')
doc.add_paragraph('Sincerely,')
doc.add_paragraph('')
doc.add_paragraph('Md. Iqbal Haider Khan')
doc.add_paragraph('Md Latiful Khabir Khan Imran')

doc.save('submission/Cover_Letter_IEEE_TNSM.docx')
print('Cover letter updated')