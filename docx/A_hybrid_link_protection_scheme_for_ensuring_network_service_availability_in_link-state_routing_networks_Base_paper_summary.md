# Detailed Summary: "A Hybrid Link Protection Scheme for Ensuring Network Service Availability in Link-state Routing Networks"

> **Purpose of this file:** a self-contained, detailed briefing of the paper so an AI agent (or person) can understand the whole work without reading the PDF. It covers motivation, background, every algorithm and theorem, the loop-freeness arguments, the experimental setup, all reported numbers, comparisons with other schemes, and a list of caveats/inconsistencies spotted in the paper.

---

## 0. Metadata

| Item | Value |
|---|---|
| Title | A Hybrid Link Protection Scheme for Ensuring Network Service Availability in Link-state Routing Networks |
| Authors | Haijun Geng, Han Zhang, Xingang Shi, Zhiliang Wang (corresponding), Xia Yin, Ju Zhang, Zhiguo Hu, Yong Wu |
| Affiliations | Shanxi University; Beihang University; Tsinghua University (Institute for Network Sciences and Cyberspace; Dept. of Computer Science) |
| Venue | *Journal of Communications and Networks (JCN)*, Vol. 22, No. 1, Feb 2020, pp. 46–60 |
| DOI | 10.1109/JCN.2019.000056 |
| License | CC BY-NC |
| Scheme name | **HLP** (Hybrid Link Protection) |
| Key sub-algorithms | **MNP** (Multiple Next-hop Protection), **MNP-e** (extension of MNP), **BPP** (Backup Path Protection) |
| Index terms | Incremental shortest path first (i-SPF), loop-free, multipath routing, network availability, network link failure |

---

## 1. One-paragraph TL;DR

Intra-domain link-state protocols (OSPF, IS-IS) recover from link failures by flooding link-state advertisements and recomputing routes, causing outages. IP Fast Reroute (IPFRR) precomputes backups. The widely-deployed **Loop-Free Criterion (LFC / LFA)** is simple and cooperation-free but leaves many failure scenarios unprotected (~40% of links per cited work) and is expensive because it needs one shortest-path tree (SPT) per neighbor. The paper proposes **HLP**, a two-stage scheme: **Stage 1 (MNP-e)** finds *all* LFC next-hops using incremental SPF (i-SPF) with a negative-weight trick, achieving the same protection as LFC with computation time at or below a single Dijkstra SPT; **Stage 2 (BPP)** greedily selects the *minimum* set of remaining unprotected "key links" that must be protected by multi-hop backup paths (using special headers such as not-via addresses) to reach a target network availability `R`. Experiments on Abilene, Rocketfuel ISP topologies and BRITE synthetic topologies show MNP-e matches LFC's availability at roughly OSPF-level compute cost, and HLP achieves up to 99.99% availability using only ≈10% of the computation time of "full protection" with multi-hop backup paths.

---

## 2. Problem and Motivation

- Real-time/mission-critical apps (VoIP, video streaming) demand high network availability.
- OSPF/IS-IS react to a failure with global LSA flooding + route recomputation → forwarding discontinuity/outage.
- Two families of fixes:
  1. **Reactive**: tune protocol timers/parameters to speed convergence. Risk: instability, especially with frequent momentary failures.
  2. **Proactive**: precompute backups so packets can be rerouted immediately on failure detection. Sub-divided into:
     - **Cooperation-free** (hop-by-hop; multiple next-hops per destination; each router independently picks one; must guarantee loop-freeness). Pros: no signaling, load balancing, high throughput. Cons: can protect only a limited number of links (e.g., ~40% of links not protected by LFA per Francois & Bonaventure [11]).
     - **Cooperation-required** (multi-hop repair path agreed by all routers on it; needs special signaling / packet headers, e.g., not-via addresses, tunnels, multi-topology routing). Pros: can reach full coverage. Cons: more computation + cooperation cost.
- Goal of the paper: get *full* (or requirement-level) protection **without** significant overhead, by combining both families and using the expensive family only where necessary.

---

## 3. Background Concepts

- **IPFRR**: IETF framework; the node adjacent to a failed link (failure detecting node, **FDN**) immediately switches to a precomputed backup.
- **LFA / LFC (RFC 5286)**: criteria for selecting a safe alternate next-hop:
  - **LFC** (loop-free criterion): neighbor `x` of `c` is a safe next-hop for destination `v` if `Cx(v) < Cx(c) + Cc(v)` (i.e., x's shortest path to v doesn't come back through c).
  - **NPC** (node protection condition) and **DC** (downstream criterion) are other LFA criteria mentioned.
- **SPT**: shortest path tree. Naively checking LFC at node `c` requires one SPT rooted at *each* neighbor of c → cost ∝ degree of c.
- **i-SPF (incremental SPF)**: updates an existing SPT after a link-weight change instead of recomputing from scratch; widely used in commercial routers because a topology change rarely alters the SPT much.
- **Not-via addresses (RFC 6981)**: special addresses that let a repair path avoid a specific failed component; used as the signaling mechanism example for BPP.

---

## 4. Contributions Claimed by the Paper

1. **HLP**: a hybrid scheme that can give full network protection efficiently.
2. **MNP**: computes multiple loop-free next-hops using a *single* SPT per router (complexity independent of node degree).
3. **MNP-e**: extension that finds *all* LFC next-hops; claimed complexity *less than* constructing an SPT; proof of correctness given.
4. **BPP**: argues links contribute unequally to availability; protects a *minimal* number of links to meet an availability requirement `A(G) ≥ R`.
5. Unified evaluation on real and synthetic topologies.
6. Positioning as good for traditional telecom and emerging dynamic networks needing failure repair + load balancing.

---

## 5. Related Work (as presented)

**Cooperation-free / hop-by-hop (first IPFRR category)**
- **ECMP** [15]: multipath over equal-cost paths only; limited reliability.
- **LFA** [12]: LFC/NPC/DC; needs one SPT per neighbor.
- **Routing deflection** [16]: relaxes DC using 2-hop info; more complex to implement.
- **TBFH** [17]: faster by tightening DC; still ~2 SPTs.
- **Permutation routing** [18][19]: permutations of routers as resources; each ≈ an SPT.
- **DAG-based** [20]–[22] (e.g., MARA, FIR): a DAG per destination; no guarantee of an alternate for each destination/link. FIR uses incoming-port-specific alternates; only for single-link scenario.
- [23] node virtualization to improve LFA coverage; **FIFR++** [24] progressive link-metric increments; **DMPA-e** [25] uses hop count as additional metric but can't give full single-failure coverage.

**Cooperation / signaling required (second category)**
- **Multi-topology routing** [26][27], **Path splicing** [28], independent DAG/configurations [29] (capability and complexity ∝ number of configurations).
- **FCP** [30]: failures carried in packet headers; heavy overhead to compute new path.
- **Not-via** [14]; segment routing [31]; **LFASDN** [32] (LFA in SDN with augmented fat-tree); **TOD** [4] (tunneling on demand for 1–2 link failures; needs a signaling protocol); static fast failover resiliency [33].
- Comparative studies [11][34] argue not-via gives higher coverage than LFA-type schemes.

**Relation to the authors' earlier work**
- [35] (IPCCC 2014, poster-level): first HLP ideas; stage one resembled [16] with time ∝ node degree.
- [36] (ICC 2015): introduced **MNP** (degree-independent) but MNP cannot find all LFC-feasible next-hops.
- This paper: **MNP-e** (stage one) finds all LFC next-hops with complexity below Dijkstra; full HLP with BPP.

### Table 1 recap (comparison of schemes)

| Algorithm | Key enhancements | Drawbacks | Loop holes (unprotected scenarios)? | Time complexity |
|---|---|---|---|---|
| ECMP | Equal-cost multipath, compatible with protocols, load balancing | Can't handle all single-link failures | Yes | O(\|E\|·lg\|V\|) |
| LFA | Alternate neighbors per LFA, compatible, load balancing, no support from other routers | Can't handle all single-link failures | Yes | D·O(\|E\|·lg\|V\|) (D = avg degree) |
| TBFH | Fast reroute + load balancing, compatible | Can't handle all failures; can't find all LFA next-hops | Yes | 2·O(\|E\|·lg\|V\|) |
| FCP | Eliminates convergence; handles all single link failures | Modifies protocol & packet header; no load balancing | No | Not analyzed |
| Path splicing | Combines multiple trees per destination | Can't handle all failures; no load balancing | Yes | m·O(\|E\|·lg\|V\|) (m = number of slices) |
| TOD | Interface-specific routing; handles all single-link failures | Modifies protocol & header; no load balancing | No | O(\|E\|·\|E\|·lg\|V\|) |
| LFASDN | LFA loop detection in OpenFlow; all single-link failures | SDN only; no load balancing | No | Not analyzed |
| MNP [36] | Majority of LFA next-hops, compatible, load balancing | Can't find all LFA next-hops; not all failures | Yes | O(\|E\|·lg\|V\|) |
| MNP-e | **All** LFA next-hops, compatible, load balancing | Not all single-link failures | Yes | O(\|E\|·lg\|V\|) |
| **HLP** | Combines both categories; compatible; load balancing; **handles all single-link failures** | Needs special address (e.g., not-via) | **No** | O(\|E\|·lg\|V\|) |

---

## 6. Network Model and Availability Metric (Section III.A)

- Undirected connected graph `G=(V,E)`. Each link `(u,v)` has cost `L(u,v)` (∞ if not neighbors) and a failure probability `r(u,v)`; failures are statistically independent.
- Notation:
  - `Tc`: shortest path tree rooted at `c`; `D(Tc, x)`: descendants of `x` in `Tc` (x included).
  - `T'c(c,x)`: SPT rooted at `c` after the weight of edge `(c,x) ∈ Tc` is changed to `−L(c,x)`; `D(T'c(c,x), x)`: descendants of x in that tree.
  - `Cc(v)`: cost of shortest path c→v; `Pc(v)`: parent of v in Tc; `Bc(v)`: best (default) next-hop; `Nc(v)`: set of candidate next-hops, with `Bc(v)=Nc(v)[0]`.
- **Path availability** (Eq. 1): `P(Ai) = ∏_{(m,n)∈Pi(s,d)} r(m,n)` (product over links on path i).
- **End-to-end availability** of pair (s,d) with n forwarding paths (Eq. 2, inclusion–exclusion): `A(s,d) = Σ_{k=1..n} (−1)^{k−1} S_k`, where `S_k` is the sum of probabilities that each unique set of k paths simultaneously work = product of `r` over the *union* of links in those paths.
- **Network availability** (Eq. 3): `A(G) = Σ_{s≠d} A(s,d) / (|V|·(|V|−1))` — average over all ordered source–destination pairs.

> Note: the text calls `r` a "failure probability," but Eq. 1 multiplies `r` as if it were the probability the link works. See caveats (§14).

---

## 7. HLP Architecture (Section III.B)

HLP has two stages:

1. **Stage 1 – multiple next-hops via LFC (MNP / MNP-e).** Each router independently computes, for each destination, a set of loop-free next-hops. No signaling needed; loop-freeness guaranteed by LFC.
2. **Stage 2 – BPP.** Links that remain unprotected after stage 1 (called **key links**) are ranked by their contribution to `A(G)`. A *minimum* number are greedily selected until `A(G) ≥ R`, and multi-hop backup paths are computed for them. These use special headers (not-via address, source route, or any signaling).

**Runtime forwarding behavior:**
- The node that detects the failure is the **FDN** (failure detecting node).
- When a packet arrives at the FDN and its default next-hop is down:
  1. FDN checks whether stage 1 gave other next-hops for that destination; if yes, use any feasible one (standard hop-by-hop forwarding).
  2. Otherwise, the FDN puts a **special header** (e.g., not-via address) on the packet and sends it along the BPP multi-hop repair path; downstream nodes forward by that header.
- In parallel, HLP triggers control-plane state synchronization and re-runs stage 1 and BPP after all nodes reach consensus on the new network state.

---

## 8. Stage 1, Part A: LFC and MNP (Section IV.A–B)

### 8.1 Problem statement
At computing node `c` with its SPT `Tc`, compute `Nc(v)` for every destination `v ≠ c` such that:
1. time complexity is **less than** building a shortest path tree;
2. network availability equals that of full LFC.

### 8.2 Theorem 1 (LFC)
Node `c` can forward packets for `v` to neighbor `x` if `Cx(v) < Cx(c) + Cc(v)`. Resulting paths are loop-free and reach the destination. Naive evaluation needs an SPT per neighbor (cost ∝ degree of c).

### 8.3 MNP – Theorem 2 (a slightly stricter sufficient rule)
For nodes `u, v ≠ c` in `Tc`, define
`Dc(v,u) = Cc(u) − Cc(Bc(u)) + L(u,v)`.
If `Dc(v,u) < C_{Bc(u)}(c) + Cc(v)` (Eq. 5), then **u can contribute to v**: add `Bc(u)` to `Nc(v)`. Forwarding to next-hops in `Nc(v)` is loop-free and reaches the destination.

**Proof idea:** `Cc(u) − Cc(Bc(u)) + L(u,v)` is the cost of an actual path Bc(u)→u→v, so it upper-bounds the shortest cost `C_{Bc(u)}(v)`. Therefore `C_{Bc(u)}(v) ≤ Dc(v,u) < C_{Bc(u)}(c) + Cc(v)`, which is exactly LFC (Eq. 4) for neighbor `Bc(u)`.

**Why it is cheap:** Eq. 5 only needs to be tested between nodes `u` and `v` that are *neighbors* (otherwise `L(u,v)=∞` and the inequality can't hold). During Dijkstra, when a new node is added to the tree, test it against its already-in-tree neighbors only. So a **single SPT** suffices.

**Worked example (Fig. 1):** c→b cost 3, c→a cost 2, b→v 7, a→u 9, u→v 2. `Dc(v,u)=9+2=11`; `C_{Bc(u)}(c)+Cc(v)=2+10=12`; 11<12 ⇒ u contributes its best next-hop `a` to `v`, so `c` can use `a` as a valid next-hop to `v` (as well as the default `b`).

### 8.4 Algorithm 1 (MNP) – Dijkstra-like
- Maintains `visited` flags, a priority queue `Q` of (node, tentative parent, tentative cost), ties broken by node ID.
- Each iteration: extract the min-cost unvisited node `v`; set `Pc(v)`, `Cc(v)`; set `Bc(v)=v` if parent is `c`, else `Bc(v)=Bc(parent)`.
- For each neighbor `u` of `v`: if `u` is unvisited, relax (ENQUEUE/decrease-key); if `u` is visited and `Bc(u) ≠ Bc(v)`, test Eq. 5 in **both directions** (u contributes to v → add `Bc(u)` to `Nc(v)`; v contributes to u → add `Bc(v)` to `Nc(u)`).
- Step-by-step example (Fig. 2): c with neighbors b (cost 2), d (5), a (4) and node e connected to b (3), d (5), a (4). End result: `Nc(b)={b}`, `Nc(d)={d}`, `Nc(a)={a,b}`, `Nc(e)={b,a,d}`.

### 8.5 Theorem 3 – complexity of MNP
`O(|E|·lg|V|)` with a heap-based queue (each node enqueued/extracted once, each link ≤ 1 decrease-key, neighbor-set updates O(1) and at most twice per link). I.e., same as Dijkstra, independent of c's degree.

### 8.6 MNP's drawback (Fig. 3)
MNP only lets a node consider its **neighbors' best next-hops**, so it can miss feasible LFC next-hops. Example: 5 nodes, 6 edges, `Cb(d)=5 < Cc(d)=7`, so `b` is a valid LFC alternate from `c` to `d`, but MNP only finds `Nc(d)={e}` and misses `b`. Hence MNP's availability is lower than LFC's.

---

## 9. Stage 1, Part B: MNP-e (Section IV.C) — the main technical contribution

### 9.1 Idea
Use **i-SPF with a negative-weight trick**: for each neighbor `x` of `c`, temporarily change `L(c,x)` to `−L(c,x)`, run i-SPF to update only the affected part of the SPT, and read off which destinations become descendants of `x`. Those are exactly the destinations for which `x` satisfies LFC (shortest path from x to them doesn't go through c).

### 9.2 i-SPF recap (with the example in Figs. 4–6)
Steps:
1. Find all potentially affected nodes and mark them **floating**; root is **anchored**.
2. For floating nodes, compute potential new distance, parent, and change `Δ = old distance − potential new distance`.
3. Repeatedly select the node with extreme Δ (largest decrease), anchor it **and its whole old subtree** at once.

Example (Fig. 4 → Fig. 5): root A; distances B=7, C=8, E=10, D=11, F=12; weight of (A,C) changes 8→2 ⇒ new distances B=6, C=2, E=7, D=9, F=9.
Special case (Fig. 6): weight of (A,C) changed 8→**−8** ⇒ distances B=−4, C=−8, E=−3, D=−1, F=−1. The paper stresses that Dijkstra can't handle negative weights, but i-SPF correctly builds the new tree when *the single link out of the root* is negated.

### 9.3 Theorems
- **Theorem 4:** For any neighbor `x` of `c`, i-SPF yields the correct new SPT `T'c(c,x)` when `L(c,x)` becomes `−L(c,x)`. Proof: base case — the only queued item is x with cost `−L(c,x)` and change `−2·L(c,x)`, which no other node can beat, so all descendants of x are placed correctly in the first iteration; inductive step defers to Narváez–Siu–Tzeng [39].
- **Theorem 5:** For `v ≠ c, x` (x neighbor of c): if `v ∉ D(Tc,x)` and `v ∈ D(T'c(c,x),x)` then `Cx(v) < Cc(v) + Cc(x)`.
  Intuition: if v becomes a descendant of x only after negating (c,x), then x's shortest path to v doesn't use c (assumes `Cc(x)=L(c,x)`).
  Corollary stated in the text: x→d path avoids c ⇔ d is a descendant of x in the new tree; if x→d path includes c, d is not a descendant of x in the new tree.
- **Theorem 6:** Under the same condition, add `x` to `Nc(v)` (`x` is a viable backup next-hop for `v`), by Theorems 1 and 5.
- **Example (Fig. 7):** topology with c, a, b, d, e. Negating (c,a) puts `e` under `a`; negating (c,b) puts `d` under `b` ⇒ `a` is a backup next-hop for `e`, `b` for `d`.

### 9.4 Algorithm 2 (MNP-e)
For each neighbor `x` of `c`:
1. Reset `visited` flags; copy costs `C'c(v) ← Cc(v)`; mark `c` visited.
2. Save `weight = L(c,x)`; set `L(c,x) ← −L(c,x)`; `Δ = weight − L(c,x)` (= 2·L(c,x)).
3. For all `m ∈ D(Tc,x)`: `C'c(m) ← C'c(m) − Δ`, mark visited (these already go via x).
4. For each such `v`, relax edges to unvisited neighbors `u`; enqueue `u` if `C'c(v)+L(v,u) < C'c(u)`.
5. While queue non-empty: extract min `v`, mark visited, set cost, **add `x` to `Nc(v)`**, relax v's unvisited neighbors similarly.
6. Restore `L(c,x)`.
Return `Nc(v)` for all v. (Only nodes whose path actually switches to go through x are touched, which is why it's cheap.)

### 9.5 Theorem 7 – complexity
MNP-e runs i-SPF `k` times (k = degree of c). With `Ni`, `Mi` = affected nodes/edges for neighbor i: total `Σ Mi·lg Ni ≤ Σ Mi·lg|V| = O(|E|·lg|V|)`. Since `Ni < |V|`, the paper concludes MNP-e's complexity is **less than** a full SPF/Dijkstra run. (Table 1 lists it as O(|E|·lg|V|).)

### 9.6 Theorem 8 – completeness
MNP-e computes **all** next-hops satisfying LFC. Proof by contradiction: if some neighbor `x` satisfies the condition for `v` but isn't in `Nc(v)`, this contradicts Theorem 2/the i-SPF construction.

**Resulting property:** MNP-e's protection = LFC's protection (same availability), at roughly single-SPF (or lower) cost, independent of degree.

---

## 10. Loop-Freeness (Key Points on "Loops")

- **Why loops are a concern:** in cooperation-free schemes each router independently picks a next-hop from `Nc(v)`; unless every allowed next-hop is *guaranteed* not to send the packet back, packets can loop.
- **Guarantee used:** LFC (`Cx(v) < Cx(c) + Cc(v)`) — x's own shortest path to v is strictly shorter than going back via c, so the packet can never return to c.
- **MNP:** Theorem 2 gives a stricter sufficient condition that implies LFC → loop-free by construction.
- **MNP-e:** next-hop added exactly when v is a descendant of x in the negated-weight tree, i.e., x's shortest path to v avoids c → loop-free (Theorems 5–6).
- **"Loop holes" column in Table 1** refers to *protection gaps* (failure scenarios not covered), **not** forwarding loops. LFC/MNP/MNP-e still have such gaps (they can't protect every single-link failure) — this is the motivation for stage 2 (BPP).
- **BPP/backup paths:** packets travel along a special-header path computed as the shortest path in `G\e` (graph without the protected link), so the repair route avoids the failed link by construction.

---

## 11. Stage 2: BPP – Backup Path Protection (Section V)

### 11.1 Problem
Given `G(V,E)` and the next-hop sets from stage 1, find a **minimum-size set of links** `K'` and their multi-hop backup paths such that **`A(G) ≥ R`** (R = required availability chosen by designers/operators). Because multi-hop paths need extra cooperation/signaling, use them as little as possible.

### 11.2 Key link definition
A link `e = (v, Bv(d))` is a **key link** if `|Nv(d)| = 1` — i.e., node `v` has only one next-hop (its default) for destination `d`, so failure of that link can't be handled by stage 1. Each key link `e` has associated forwarding paths `e.P` (here: pairs `(v,d)` for the computing node `v`).

### 11.3 Algorithm 3 (BPP)
1. Each node `v` finds its key links `KeyLinks(v)` and `e.P` entries for each destination `d` with `|Nv(d)|=1`.
2. A central node aggregates `K = ∪ KeyLinks(v)` and **merges** `e.P` for identical links.
3. For each `e ∈ K`, compute contribution `Δ(e)` (Eq. 6).
4. Sort `K` in descending `Δ(e)`.
5. Compute current `A(G)`; while `A(G) < R` and `K` nonempty: pick the top link, `A(G) ← A(G) + Δ(e)/(|V|·(|V|−1))`, move it to `K'`.
6. Distribute `K'` to all nodes; backup paths can be computed locally or distributed by the central node.

### 11.4 Contribution metric (Eq. 6)
`Δ(e) = Σ_{(s,d)∈e.P} [ A*(s,d) − A(s,d) ]`
- `A(s,d)`: current end-to-end availability.
- `A*(s,d)`: availability after protecting `e` with its backup path. Backup path = new shortest path in `G \ e`. To compute `A*`, **add a pseudo-link (s,d)** whose availability is the product of link availabilities along that backup path, forming augmented graph `G*`, and apply the inclusion–exclusion formula (Eq. 2) on `G*`.

### 11.5 Why only paths starting at the computing node
Enumerating all paths through `e` network-wide would be ~|V| times more expensive. Because every term `A*(s,d) − A(s,d)` is non-negative, using only a subset of paths **under-estimates** Δ(e) → conservative. So if BPP concludes `A(G) ≥ R`, the true constraint is indeed satisfied (it may select slightly more links than strictly necessary).

> The selection is **greedy** (by individual contribution), not a proven optimal minimum — the paper calls the result "minimum" but gives no optimality proof.

---

## 12. Evaluation (Section VI)

### 12.1 Goals
(i) Show MNP-e's effectiveness vs. OSPF and cooperation-free schemes (LFC, TBFH, MNP, DMPA-e). (ii) Show HLP's improvement over *full protection* with multi-hop backup paths (computed with incremental OSPF for each link).

### 12.2 Setup
- **Real topology:** Abilene (11 nodes, 14 links).
- **Rocketfuel-inferred ISP topologies [40]:** Exodus (79 nodes, 147 links), Telstra (108, 153), Tiscali (161, 328), Sprint (315, 972).
- **Synthetic (BRITE [41], Waxman model):** N = 20–1000 nodes, HS=1000, LS=100, m = 2–10 (average degree control), random node placement, incremental growth, α=0.35, β=0.65, heavy-tail bandwidth distribution, BwMin=100, BwMax=1024.
- **Failure model:** each link's failure probability drawn randomly from **0 to 0.02**.
- **Hardware:** PC with Intel i5 @ 1.7 GHz, 1.5 GB memory (own computation framework, not a network simulator for most schemes).
- Other schemes from related work were not compared because they are far more complex.

### 12.3 MNP / MNP-e results

**Table 3 – Computation time (µs, averaged over all nodes; lower is better)**

| Network | OSPF | LFC | TBFH | MNP | DMPA-e | MNP-e |
|---|---|---|---|---|---|---|
| Abilene | 6.82 | 7.27 | 6.97 | 6.83 | 6.87 | **6.52** |
| Exodus | 44.36 | 128.29 | 88.76 | 50.23 | 52.67 | **42.34** |
| Telstra | 49.45 | 163.43 | 100.34 | 54.34 | 56.73 | **46.23** |
| Tiscali | 79.45 | 398.34 | 183.56 | 83.45 | 85.67 | **75.34** |
| Sprint | 140.23 | 906.78 | 368.12 | 150.12 | 153.57 | **137.34** |

- MNP-e is the fastest, even below plain OSPF (single SPF). MNP and DMPA-e are close to OSPF. TBFH (~2 SPTs) and LFC (one SPT per neighbor) are ~2× and ~6× slower in Sprint (368 and 907 µs vs. 140 µs).

**Table 4 – Network availability (%)**

| Network | OSPF | LFC | TBFH | MNP | DMPA-e | MNP-e |
|---|---|---|---|---|---|---|
| Abilene | 93.27 | 97.12 | 94.45 | 96.89 | 96.89 | **97.12** |
| Exodus | 84.54 | 91.25 | 86.76 | 90.01 | 90.06 | **91.25** |
| Telstra | 85.34 | 93.23 | 87.34 | 92.11 | 92.57 | **93.23** |
| Tiscali | 82.12 | 92.65 | 84.45 | 90.89 | 91.54 | **92.65** |
| Sprint | 81.76 | 93.25 | 83.45 | 90.13 | 90.97 | **93.25** |

- MNP-e's availability is **identical to LFC's** in every network (confirms Theorem 8) and clearly above OSPF, TBFH, MNP, and DMPA-e.

**Synthetic-topology figures (approximate reading of plots):**
- **Fig. 8** (avg degree 4, size 20→200, log-scale time): all times grow with size; LFC highest (~16→~95 µs), MNP-e lowest (~3→~20 µs), OSPF/MNP/DMPA-e/TBFH in between.
- **Fig. 9** (caption: size 200) and **Fig. 10** (caption: size 1000), avg degree 5→40: LFC time rises steeply with degree (about 500→4000 µs at size 1000), others nearly flat near OSPF. Degree strongly affects LFC, only slightly others.
- **Figs. 11–12** (availability vs. avg degree 2→10; sizes 300 and 800): all schemes improve with density; **MNP-e and LFC curves coincide** (≈0.935→0.97 at size 300; ≈0.927→0.96 at size 800) and are consistently above MNP, TBFH, and OSPF (OSPF lowest, ≈0.865→0.925 at size 300; ≈0.825→0.905 at size 800).
- Claim: for large dense networks (|V|=800, degree 10), LFC and TBFH can be several orders of magnitude slower than MNP-e, DMPA-e, MNP (which stay near OSPF).

### 12.4 HLP results (Figs. 13–18)
- Metric 1 – **normalized computation time** = HLP time / time of full protection with multi-hop backup paths (Figs. 13–15).
- Metric 2 – **backup-links ratio** = (# links protected with multi-hop backup paths) / (# all links) (Figs. 16–18).
- X-axis: required network availability from 0.94 up to 1 (maximum tested 99.99%).
- Headline: **HLP typically needs ≈10% of the computation time of full protection**, while still reaching the availability that full protection provides.
- Approximate trends from plots: normalized time stays within ~0–0.2 across all tested cases; real ISPs (Exodus, Telstra, Tiscali, Sprint) range ≈0.04–0.14 at the highest availability, Sprint lowest. For generated topologies (sizes 300, 800), time and backup-link ratio **drop as average degree grows** (HLP-2 highest, up to ~0.16–0.17; HLP-10 lowest, ~0.02–0.04 at the top availability; HLP-10 needs essentially zero backup links at lower availability targets).
- Explanation given: denser/larger networks give MNP-e more next-hops → fewer key links need BPP → less expensive multi-hop protection. HLP's gain comes from (a) selecting only high-contribution links and (b) using cheap MNP-e in stage 1.

---

## 13. Conclusions and Future Work (as stated)

- HLP = MNP-e + BPP: first compute multiple next-hops, then select a minimum number of links for multi-hop protection to meet the availability requirement without significant overhead.
- Results on real and synthetic networks show high availability at low overhead.
- Future work: design realistic link-failure models (the paper uses a simple random probability model; better prediction would make the approach more fruitful); deploy HLP in hybrid SDN architectures.

---

## 14. Caveats, Inconsistencies and Critical Observations (useful for an agent reviewing or reproducing the work)

1. **Complexity claim:** The formal bound derived for MNP-e is still `O(|E|·lg|V|)` (Table 1 also lists it that way). The "less than SPF" claim relies on `Ni < |V|` (i-SPF only touches affected nodes) and is supported empirically (Table 3), not by a strict asymptotic improvement. The Theorem 7 proof also says the weight is changed "to 0" whereas the algorithm uses `−L(c,x)`.
2. **Naming mix-ups:** Section IV.C.1/C.2 sometimes says "MNP" where "MNP-e" is meant (e.g., "The inputs of the MNP…", "MNP can compute all the backup next-hop set"). Table 1 cites MNP-e as [25] (which is actually DMPA-e's paper).
3. **Figure/text mismatches:** Text says Figs. 9 and 10 are for topology sizes 300 and 800, but captions say 200 and 1000 (Figs. 11–12 are the 300/800 availability plots). Text also says "the five schemes" while six are plotted.
4. **Algorithm 1 typo:** line 15 sets `Bc(v) ← d` where it should be `Bc(v) ← v`.
5. **i-SPF description:** text alternates between selecting the node with "smallest Δ" and "largest Δ" (Δ defined as old minus new distance; the largest decrease is picked).
6. **Probability semantics:** `r(u,v)` is introduced as a link *failure* probability but Eq. 1 multiplies it as the probability that the link *works*; evaluation uses "failure probability 0–0.02". Treat `r` in the formulas as link availability (≈1 − failure probability).
7. **Assumption `Cc(x)=L(c,x)`:** Theorem 5 and Theorem 8 implicitly assume the direct link to neighbor `x` is the shortest c→x path; Theorem 8's proof also states the condition as `Cx(v) < Cc(v)` (a downstream-style condition) rather than the full LFC inequality.
8. **Greedy ≠ provably minimal:** BPP's link selection is a greedy ordering by individual Δ(e); contributions of different links are treated additively and independently, and no optimality proof is given. Using only paths from the computing node makes Δ(e) conservative (safe but possibly over-protective).
9. **Centralization:** BPP aggregates key links at a **central node** and distributes results, and HLP needs control-plane state synchronization/consensus before recomputation — an operational cost not quantified in the evaluation.
10. **Evaluation scope:** single-link failures only; node failures and multi-failure scenarios are not evaluated; link failure probabilities are random uniform in [0, 0.02]; timing is from an in-house framework on a modest PC, not on real router software; the "full protection" baseline is an incremental-OSPF multi-hop backup per link. Dollar/memory/signaling overheads of special headers are not measured.
11. **Inclusion–exclusion cost:** Eq. 2 is exponential in the number of paths in general; the paper doesn't discuss how many paths are enumerated or how it keeps this tractable for large topologies.

---

## 15. Quick Glossary

| Term | Meaning |
|---|---|
| **AS** | Autonomous system |
| **A(G)** | Network availability (average end-to-end availability over all ordered node pairs) |
| **BPP** | Backup Path Protection — stage 2 of HLP; selects key links and multi-hop backup paths |
| **Bc(v)** | Best/default next-hop from c to v (first element of Nc(v)) |
| **Cc(v)** | Shortest-path cost from c to v |
| **DC / NPC / LFC** | LFA criteria: downstream criterion / node-protection condition / loop-free criterion |
| **ECMP** | Equal-cost multipath |
| **FDN** | Failure detecting node (node adjacent to the failed link) |
| **HLP** | Hybrid Link Protection (the full scheme) |
| **i-SPF** | Incremental shortest path first |
| **IPFRR** | IP fast reroute |
| **Key link** | A link `(v, Bv(d))` where `|Nv(d)|=1`, i.e., not protectable by stage 1 for destination d |
| **LFA** | Loop-free alternates (RFC 5286) |
| **MNP / MNP-e** | Multiple Next-hop Protection / its extension that finds all LFC next-hops via i-SPF with negated link weight |
| **Nc(v)** | Candidate next-hop set at c for destination v |
| **Not-via address** | Special address allowing a packet to be tunneled around a failed component |
| **R** | Required network availability threshold for BPP |
| **SPT / Tc** | Shortest path tree / SPT rooted at c |
| **T'c(c,x)** | SPT rooted at c after (c,x)'s weight is set to −L(c,x) |
| **Δ(e)** | Contribution of protecting key link e to network availability (Eq. 6) |

---

## 16. Compact "How It Works" Pipeline (for implementers)

```
For every router c (independently):
  1. Run Dijkstra → Tc, Cc(v), Bc(v)                       # normal OSPF SPF
  2. For each neighbor x of c:                             # MNP-e (stage 1)
       negate L(c,x); run i-SPF on affected part of Tc
       for every v that becomes a descendant of x but wasn't before:
            add x to Nc(v)                                  # x satisfies LFC for v
       restore L(c,x)
  3. Key links: all (c, Bc(d)) where |Nc(d)| == 1          # stage 2 (BPP) input

Centrally (BPP):
  4. Merge key links from all routers into K, merge e.P
  5. For e in K: Δ(e) = Σ_{(s,d)∈e.P} [A*(s,d) − A(s,d)]
       where A* uses a pseudo-link along shortest path in G\e
  6. Sort K by Δ descending; add links to K' until A(G) ≥ R
  7. Distribute K'; each node precomputes shortest path in G\e for e∈K'

At failure time (FDN):
  if |other feasible next-hops in Nc(dest)| > 0 → forward hop-by-hop (loop-free by LFC)
  else if failed link ∈ K' → encapsulate with special header (e.g., not-via) along backup path
  in parallel: sync control-plane state, then recompute stage 1 + BPP
```

---

## 17. Key Takeaways in Five Bullets

- **MNP-e = LFC-equivalent protection at ≈ Dijkstra-or-lower cost** (Table 4 identical to LFC; Table 3 ≤ OSPF in all tested topologies).
- **LFC-style schemes leave coverage gaps**, so HLP adds BPP for the minimum set of links needed to hit a target availability `R`.
- **Greedy selection by availability contribution Δ(e)** keeps the number of cooperation-requiring protected links small (backup-link ratio ~0–0.17 of all links).
- **HLP ≈ 10% of full-protection compute time** while reaching up to 99.99% availability; benefits increase with network size and density.
- **Limitations:** single-link failures, simple random failure model, centralized aggregation, no proof of optimality for BPP, several typos/inconsistencies in the paper.
