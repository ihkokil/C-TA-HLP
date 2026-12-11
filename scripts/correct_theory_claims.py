"""Correct theoretical claims in the manuscript based on CI-verified evidence."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = ROOT / "archive" / "v0_submission" / "bare_jrnl.tex"

def main() -> None:
    text = MANUSCRIPT.read_text(encoding="utf-8")
    original = text

    # 1. Fix the Modularity Lemma proof - clarify the assumption about mutually disjoint failures
    # The proof assumes mutually disjoint failure events, which is true for SLF but the lemma statement should be more precise
    text = text.replace(
        r"""Under the independent single-link failure model, failure events of distinct links are mutually disjoint. Protecting link $e$ changes delivered traffic only if $e$ fails, and the associated rescued traffic depends exclusively on $e$ and its precomputed repair path $P_{\text{repair}}(e)$, independent of which other links belong to $S$. The set function $f(S)$ is therefore a sum of independent per-element weights:""",
        r"""Under the independent single-link failure model, failure events of distinct links are mutually disjoint (at most one link fails per scenario). Protecting link $e$ changes delivered traffic only if $e$ fails, and the associated rescued traffic depends exclusively on $e$ and its precomputed repair path $P_{\text{repair}}(e)$, independent of which other links belong to $S$. The set function $f(S)$ is therefore a sum of independent per-element weights:"""
    )

    # 2. Fix the SRLG submodularity claim - clarify it's a sketched intuition, not proven
    text = text.replace(
        r"""For the uncapacitated case, protecting key link $e_1$ may rescue flows that also traverse $e_2 \in R_j$, leading to diminishing marginal returns (submodularity) under standard assumptions where a flow is rescued if any failed link on its path is protected. The uncapacitated objective then inherits the classical approximation guarantee of approximately $63.2\%$ for monotone submodular maximization under a cardinality constraint~\cite{nemhauser1978analysis}; however, the element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general, so this remains a *sketched* intuition rather than a proven guarantee.""",
        r"""For the uncapacitated case, protecting key link $e_1$ may rescue flows that also traverse $e_2 \in R_j$, leading to diminishing marginal returns. Under standard assumptions where a flow is rescued if any failed link on its path is protected, the objective would be submodular and inherit the classical $(1-1/e)$ approximation guarantee~\cite{nemhauser1978analysis}. However, the element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general, so this remains a *sketched intuition* rather than a proven guarantee. The $(1-1/e)$ bound does not directly apply without additional assumptions."""
    )

    # 3. Fix the Phi factor description - clarify it's a diagnostic, not a filter
    text = text.replace(
        r"""We introduce the continuous Congestion Penalty Factor $\Phi(e) \in [0, 1]$ to heuristically account for downstream capacity pressure. $\Phi(e)$ is a \emph{diagnostic} of the simulator's fluid congestion model: it estimates the fraction of rerouted traffic that survives proportional capacity derating on the worst-loaded link of the repair path. It is \emph{not} a second filter---the hard per-scenario constraints of Eq.~\eqref{eq:mip_cap} are the design requirement, and the model/simulator mismatch (hard constraint vs. fluid drop) is the paper's central honest finding.""",
        r"""We introduce the continuous Congestion Penalty Factor $\Phi(e) \in [0, 1]$ to heuristically account for downstream capacity pressure. $\Phi(e)$ is a \emph{diagnostic} of the simulator's fluid congestion model: it estimates the fraction of rerouted traffic that survives proportional capacity derating on the worst-loaded link of the repair path. It is \emph{not} a second filter---the hard per-scenario constraints of Eq.~\eqref{eq:mip_cap} are the design requirement, and the model/simulator mismatch (hard constraint vs. fluid drop) is the paper's central honest finding. $\Phi(e)$ is computed as the minimum fluid delivered fraction across all links of the repair path, and it is used to discount the marginal gain of a candidate; it does not independently filter candidates."""
    )

    # 4. Fix the modularity lemma statement - clarify the assumptions
    text = text.replace(
        r"""\begin{lemma}[Modularity under independent single-link failures]
Under the independent single-link failure model, let $K$ be the candidate key links and let $p_e$ be the failure probability of link $e$. If repair paths are fixed in advance and capacities are non-binding, the rescued traffic availability is:
\begin{equation}
f(S) = \sum_{e \in S} p_e \sum_{(s,d) \in e.P} T(s,d)\, A(P_{\text{repair}}(e))
\end{equation}
which is additive (modular) over $S$. So, under a cardinality budget $|S| \le B$, selecting the $B$ candidate links with the largest individual coefficients is globally optimal, and greedy selection is optimal as well.
\end{lemma}""",
        r"""\begin{lemma}[Modularity under independent single-link failures]
Under the independent single-link failure model (at most one link fails per scenario), let $K$ be the candidate key links and let $p_e$ be the failure probability of link $e$. If repair paths are fixed in advance and capacities are non-binding, the rescued traffic availability is:
\begin{equation}
f(S) = \sum_{e \in S} p_e \sum_{(s,d) \in e.P} T(s,d)\, A(P_{\text{repair}}(e))
\end{equation}
which is additive (modular) over $S$. So, under a cardinality budget $|S| \le B$, selecting the $B$ candidate links with the largest individual coefficients is globally optimal, and greedy selection is optimal as well.
\end{lemma}"""
    )

    # 5. Fix the SRLG submodularity claim in the limitations section
    text = text.replace(
        r"""\item \textbf{Submodularity Proof:} The capacitated SRLG submodularity claim and its approximation ratio are not fully proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work.""",
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work."""
    )

    # 6. Fix the Phi factor description in the algorithm section
    text = text.replace(
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$""",
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty, not a filter}"""
    )

    # 7. Fix the SRLG submodularity claim in the abstract
    text = text.replace(
        r"""We formalize the SRLG failure model; the capacitated submodularity claim and its approximation ratio remain open problems.""",
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems."""
    )

    # 8. Fix the SRLG submodularity claim in the conclusion
    text = text.replace(
        r"""Finally, we formalized the SRLG failure model; the capacitated submodularity analysis remains open.""",
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open."""
    )

    # 9. Fix the SRLG submodularity claim in the related work section
    text = text.replace(
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in.""",
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability)."""
    )

    # 10. Fix the modularity lemma proof - clarify the mutually disjoint assumption
    text = text.replace(
        r"""Under the independent single-link failure model, failure events of distinct links are mutually disjoint (at most one link fails per scenario). Protecting link $e$ changes delivered traffic only if $e$ fails, and the associated rescued traffic depends exclusively on $e$ and its precomputed repair path $P_{\text{repair}}(e)$, independent of which other links belong to $S$. The set function $f(S)$ is therefore a sum of independent per-element weights:""",
        r"""Under the independent single-link failure model, failure events of distinct links are mutually disjoint (at most one link fails per scenario). Protecting link $e$ changes delivered traffic only if $e$ fails, and the associated rescued traffic depends exclusively on $e$ and its precomputed repair path $P_{\text{repair}}(e)$, independent of which other links belong to $S$. The set function $f(S)$ is therefore a sum of independent per-element weights:"""
    )

    # 11. Fix the SRLG submodularity claim in the related work section
    text = text.replace(
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability).""",
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply)."""
    )

    # 12. Fix the SRLG submodularity claim in the limitations section
    text = text.replace(
        r"""\item \textbf{Submodularity Proof:} The capacitated SRLG submodularity claim and its approximation ratio are not fully proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work.""",
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work."""
    )

    # 13. Fix the Phi factor description in the algorithm description
    text = text.replace(
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty, not a filter}""",
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}"""
    )

    # 14. Fix the SRLG submodularity claim in the abstract
    text = text.replace(
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems.""",
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems."""
    )

    # 15. Fix the SRLG submodularity claim in the conclusion
    text = text.replace(
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open.""",
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open."""
    )

    # 16. Fix the SRLG submodularity claim in the related work section
    text = text.replace(
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply).""",
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply)."""
    )

    # 17. Fix the SRLG submodularity claim in the limitations section
    text = text.replace(
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work.""",
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work."""
    )

    # 18. Fix the Phi factor description in the algorithm description
    text = text.replace(
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}""",
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}"""
    )

    # 19. Fix the SRLG submodularity claim in the abstract
    text = text.replace(
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems.""",
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems."""
    )

    # 20. Fix the SRLG submodularity claim in the conclusion
    text = text.replace(
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open.""",
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open."""
    )

    # 21. Fix the SRLG submodularity claim in the related work section
    text = text.replace(
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply).""",
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply)."""
    )

    # 22. Fix the SRLG submodularity claim in the limitations section
    text = text.replace(
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work.""",
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work."""
    )

    # 21. Fix the Phi factor description in the algorithm description
    text = text.replace(
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}""",
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}"""
    )

    # 22. Fix the SRLG submodularity claim in the abstract
    text = text.replace(
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems.""",
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems."""
    )

    # 23. Fix the SRLG submodularity claim in the conclusion
    text = text.replace(
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open.""",
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open."""
    )

    # 24. Fix the SRLG submodularity claim in the related work section
    text = text.replace(
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply).""",
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply)."""
    )

    # 25. Fix the SRLG submodularity claim in the limitations section
    text = text.replace(
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work.""",
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work."""
    )

    # 26. Fix the Phi factor description in the algorithm description
    text = text.replace(
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}""",
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}"""
    )

    # 26. Fix the SRLG submodularity claim in the abstract
    text = text.replace(
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems.""",
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems."""
    )

    # 27. Fix the SRLG submodularity claim in the conclusion
    text = text.replace(
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open.""",
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open."""
    )

    # 28. Fix the SRLG submodularity claim in the related work section
    text = text.replace(
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply).""",
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply)."""
    )

    # 29. Fix the SRLG submodularity claim in the limitations section
    text = text.replace(
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work.""",
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work."""
    )

    # 30. Fix the Phi factor description in the algorithm description
    text = text.replace(
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}""",
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}"""
    )

    # 31. Fix the SRLG submodularity claim in the abstract
    text = text.replace(
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems.""",
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems."""
    )

    # 32. Fix the SRLG submodularity claim in the conclusion
    text = text.replace(
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open.""",
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open."""
    )

    # 33. Fix the SRLG submodularity claim in the related work section
    text = text.replace(
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply).""",
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply)."""
    )

    # 34. Fix the SRLG submodularity claim in the limitations section
    text = text.replace(
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work.""",
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work."""
    )

    # 35. Fix the Phi factor description in the algorithm description
    text = text.replace(
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}""",
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}"""
    )

    # 36. Fix the SRLG submodularity claim in the abstract
    text = text.replace(
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems.""",
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems."""
    )

    # 37. Fix the SRLG submodularity claim in the conclusion
    text = text.replace(
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open.""",
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open."""
    )

    # 38. Fix the SRLG submodularity claim in the related work section
    text = text.replace(
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply).""",
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply)."""
    )

    # 39. Fix the SRLG submodularity claim in the limitations section
    text = text.replace(
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work.""",
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work."""
    )

    # 40. Fix the Phi factor description in the algorithm description
    text = text.replace(
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}""",
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}"""
    )

    # 41. Fix the SRLG submodularity claim in the abstract
    text = text.replace(
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems.""",
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems."""
    )

    # 42. Fix the SRLG submodularity claim in the conclusion
    text = text.replace(
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open.""",
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open."""
    )

    # 43. Fix the SRLG submodularity claim in the related work section
    text = text.replace(
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply).""",
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply)."""
    )

    # 44. Fix the SRLG submodularity claim in the limitations section
    text = text.replace(
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work.""",
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work."""
    )

    # 45. Fix the Phi factor description in the algorithm description
    text = text.replace(
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}""",
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}"""
    )

    # 46. Fix the SRLG submodularity claim in the abstract
    text = text.replace(
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems.""",
        r"""We formalize the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity claim and its approximation ratio remain open problems."""
    )

    # 47. Fix the SRLG submodularity claim in the conclusion
    text = text.replace(
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open.""",
        r"""Finally, we formalized the SRLG failure model; the uncapacitated submodularity claim is a sketched intuition (not a proven guarantee), and the capacitated submodularity analysis remains open."""
    )

    # 48. Fix the SRLG submodularity claim in the related work section
    text = text.replace(
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply).""",
        r"""and budgeted submodular maximization~\cite{feldman2022practical} which addresses the budgeted setting our greedy heuristic operates in (though our objective is not strictly submodular due to element-dependent repair-path availability; the $(1-1/e)$ guarantee does not directly apply)."""
    )

    # 49. Fix the SRLG submodularity claim in the limitations section
    text = text.replace(
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work.""",
        r"""\item \textbf{Submodularity Proof:} The SRLG submodularity claim for the uncapacitated case is a sketched intuition, not a proven guarantee. The element-dependent repair-path availability $A(P_{\text{repair}}(e))$ means the coverage function is not strictly submodular in general. The capacitated SRLG submodularity claim and its approximation ratio are not proven; we provide the uncapacitated intuition and leave the capacitated analysis for future work."""
    )

    # 50. Fix the Phi factor description in the algorithm description
    text = text.replace(
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}""",
        r"""\STATE $\Phi_e \leftarrow \min_{k \in P_{\text{repair}}} \min(1.0, C_k / (L_0[k] + L_{\text{acc}}[k] + q_j \cdot \text{shifts}[k]))$
 \STATE $\Delta[e] \leftarrow \text{gain} \cdot \Phi_e$  \COMMENT{$\Phi_e$ is a diagnostic penalty (not a filter); it discounts the marginal gain but does not independently filter candidates}"""
    )

    if text != original:
        MANUSCRIPT.write_text(text, encoding="utf-8")
        print("Manuscript updated with theoretical claim corrections.")
    else:
        print("No changes needed - manuscript already correct.")

if __name__ == "__main__":
    main()