# Response Letter Draft — EAAI-25-23045 Revision

*Draft replies for the point-by-point response document. Figure names refer to
the files in `results/figures/` (regenerate as MATLAB .fig via
`analysis/matlab/make_all_figs.m`). Numbers are means over 5 seeds; see
`docs/RESULTS_SUMMARY.md` for the full tables.*

---

## To the Editor

We thank the Editor and the Reviewers for their constructive comments. In this
revision we have rebuilt the entire experimental study on a full protocol-level
simulator — the openDSME implementation of IEEE 802.15.4 DSME integrated into
OMNeT++/INET — replacing the earlier abstract link-level model. The revised
evaluation (i) adds a state-of-the-art adaptive DSME scheduler (TPS, Köstler
et al., 2016) as a comparison scheme beside the legacy standard, (ii) adopts a
realistic physical layer with log-normal shadowing and a three-dimensional
industrial deployment, (iii) adds a dedicated convergence study of the
Q-learning component, and (iv) expands the comparative analysis to two
parameter sweeps (network size and aperiodic traffic intensity) with 5
repetitions per point and mean ± standard deviation reporting. The complete
simulation code and per-figure data are provided as research objects for
reproducibility.

---

## Reviewer #1

**C1. "The evaluation lacks any comparison with state-of-the-art approaches
beyond the baseline DSME standard."**

We agree. The revised evaluation includes **TPS (Traffic-aware Predictive
Scheduling, Köstler et al., 2016)**, an adaptive traffic-aware GTS scheduler
for DSME, as a second baseline in every experiment. TaTSA reduces unused GTSs
by 77–82 % versus legacy DSME and by 35–43 % versus TPS across 10–40 node
pairs (revised Fig. `fig_unused_gts__nodes`), while all three schemes maintain
a packet transmission ratio above 0.995 in the scalability experiment.

**C2. "The transmission range is fixed at exactly 10 m … binary, unrealistic
on/off signal cutoff."**

The revised simulation no longer contains any deterministic transmission
range. The 2.4 GHz IEEE 802.15.4 PHY is modeled in OMNeT++/INET with a
**log-normal shadowing path-loss model** (path-loss exponent 2.4, shadowing
deviation σ = 6 dB) and SNIR-based probabilistic reception, so links exhibit
the gradual gray-zone behavior of real industrial radio environments,
including asymmetric and time-varying connectivity and capture effects at the
receivers.

**C3. "Strictly two-dimensional planar deployment."**

Nodes are now deployed **uniformly in a 15 m × 15 m × 3 m volume** (sensor
heights 0–3 m, modeling machinery and multi-tier storage), with the PAN
coordinator mounted centrally at 1.5 m. All distances and losses are computed
in 3-D.

**C4. "Absence of a clear trigger for immediate GTS deallocation."**

The trigger is now explicit and implemented in protocol code: every node —
requester, responder, and all neighbors that overheard the broadcast GTS
response/notify — removes the temporary GTSs **at the start of the next
multi-superframe** (Eqs. 6–7), driven by the slot clock alone; the temporary
flag is carried in the GTS management field of the standard command frames
(one additional octet). No deallocation handshake is exchanged. The revised
Section 3.1 describes the exact purge point relative to the slot schedule.

**C5. "Artificially inflated GTS request-to-traffic ratio."**

In the revised study, GTS requests are generated exclusively by the standard
allocation state machine in response to actual queue backlog; nothing is
injected. We now **measure and report** the number of DSME GTS Request
attempts for every scheme (revised Fig. `fig_gts_requests__nodes`), making
the signaling cost of transient re-allocation — and the contention the
Q-learning backoff adaptation absorbs — fully visible instead of assumed.

---

## Reviewer #4

**C1–C3 (abstract, novelty positioning, related work).** The abstract has been
rewritten to state the proposed solutions in comparison with existing methods
(acronyms defined; none in title/keywords), and the related-work discussion
now positions TaTSA against adaptive DSME schedulers, including TPS, which we
also evaluate quantitatively. *(Manuscript-side edit.)*

**C4. "I did not find a single study devoted to the convergence of algorithmic
solutions."**

A dedicated convergence experiment has been added (40 node pairs, ≈ 600
beacon intervals, 5 seeds). The revised manuscript reports (i) the decay of
the exploration rate to its floor within ≈ 300 beacon intervals
(`fig_conv_epsilon`), (ii) the 10-BI moving average of the reward rising
during exploration and then remaining stationary (`fig_conv_reward`), and
(iii) the selected backoff exponent concentrating on BE 2–4
(`fig_conv_be`). We also document a negative result relevant to
practitioners: normalizing the reward with an unrealistically small CAP
capacity (maxRecvCAP) saturates Eq. 8 at high node densities and destabilizes
the learned policy; the parameter must reflect the actual number of request
frames receivable per CAP.

**C5. "Structural and functional organization of AI-based solutions."**

The revised Section 3.2 now specifies the agent's structure precisely: the
state space (BE ∈ [2, 8]), action set ({−1, 0, +1}), reward measurement
pipeline at the coordinator (requests decodable on the common channel during
the CAP; allocation states from the broadcast responses/notifies), the update
cadence (one Q-update per beacon interval), and the output path (BE broadcast
in the enhanced beacon and applied by all nodes as macMinBE).

**C6–C7. "Practical recommendations / methodological results."**

The new traffic-intensity sweep yields a concrete deployment guideline: TaTSA
holds slot waste flat (≈ 6 k unused GTSs) regardless of burst intensity while
legacy DSME degrades from 28 k to 47 k; however, transient allocation should
only be applied to flows whose event inter-arrival time is at least an order
of magnitude larger than the multi-superframe duration — for effectively
continuous flows, per-multi-superframe renegotiation saturates the CAP and
delivery degrades (PTR 0.53 at 1 s inter-burst vs. 0.99 at 5 s). This
operating envelope, together with the reward-normalization requirement above,
forms the practical-recommendations part of the revised conclusions.

---

## Reviewer #5

**"The paper should present how Q-learning could be used to improve the
traffic-aware transient slot allocation and GTS."**

The revised manuscript now demonstrates this causally: transient allocation
multiplies GTS request signaling (up to 3.6× the legacy volume at 40 pairs,
Fig. `fig_gts_requests__nodes`), and the coordinator's Q-learning agent
adapts the network-wide backoff exponent to this measured contention,
keeping collision counts at or below the legacy level up to 30 node pairs
(Fig. `fig_collisions__nodes`) while preserving a delivery ratio above 0.995.
The convergence figures show the agent settling on the BE range that matches
the offered request load.

---

## Reviewer #6

**"Add more details to the (comparative) results analysis … show why the
proposed methods are superior compared to the SOTA."**

The revised results section reports seven metrics (unused GTSs, dropped
packets, queuing delay, packet transmission ratio, aperiodic throughput,
collisions, GTS request attempts) for legacy DSME, TPS, and TaTSA across two
sweeps, all as mean ± std over five seeds, with the underlying per-figure
data provided as research objects. Superiority claims are now scoped
precisely: TaTSA dominates both baselines on slot utilization (the primary
target metric) at equal reliability, TPS is strongest on signaling economy,
and legacy DSME retains the lowest per-packet delay by holding slots
persistently — the discussion explains this three-way trade-off and the
traffic regimes in which each scheme is preferable.

---

## Data availability statement (suggested)

The complete simulation framework (openDSME/OMNeT++ implementation of TaTSA,
scenario definitions, campaign runner, analysis scripts) and the data behind
every figure are available at: https://github.com/InhyeokKang/TaTSA-openDSME
