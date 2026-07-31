# Reviewer Comment → Simulation Change Map

How this OMNeT++/openDSME study addresses each point raised in the EAAI
review of manuscript EAAI-25-23045.

## Editor summary

| concern | change in this study |
|---|---|
| absence of comparisons with modern DSME / adaptive slot-allocation methods | added **TPS** (Köstler et al., 2016), the adaptive traffic-aware DSME scheduler shipped with openDSME, as a SOTA baseline next to legacy DSME |
| unrealistic / oversimplified simulation assumptions | replaced the MATLAB link-level model with a **full protocol-level simulation** (openDSME on OMNeT++/INET): CSMA/CA with backoff and CCA, complete GTS request/response/notify handshakes, enhanced beacons, association, ACK/retransmission, capture of every frame on a modeled PHY |
| insufficient analysis of convergence and AI-based components | dedicated **TaTSA-Convergence** experiment records the Q-learning reward, selected BE, and exploration rate ε per beacon interval across seeds (`fig_conv_*`) |
| limited explanation of how Q-learning improves transient GTS allocation | ablatable design: the transient mechanism and the Q-agent are separate switches in the code; the collision and GTS-request-attempt figures isolate the contention that the Q-agent absorbs |

## Reviewer #1

| comment | change |
|---|---|
| "evaluation lacks any comparison with state-of-the-art approaches beyond the baseline DSME standard" | TPS added as third scheme in every experiment |
| "transmission range fixed at exactly 10 m … binary, unrealistic on/off signal cutoff, disregarding gradual path loss and gray-zone connectivity" | radio medium uses **log-normal shadowing** (α = 2.4, σ = 6 dB) on the 802.15.4 narrowband PHY — reception is probabilistic with SNIR-based error modeling; no deterministic range exists anywhere in the configuration |
| "strictly two-dimensional planar deployment … three-dimensional propagation effects" | nodes are placed **uniformly in 15 m × 15 m × 3 m** (machinery heights 0–3 m); the coordinator is wall/ceiling-mounted at 1.5 m in the room center; distances and path loss are computed in 3-D |
| "absence of a clear trigger for immediate GTS deallocation" | the trigger is now explicit and implemented in protocol code: **every** node deallocates transient GTSs at the multi-superframe boundary (Eq. 6/7), driven by the slot clock, with the transient flag carried in the GTS management field and propagated through response/notify broadcasts |
| "artificially inflated GTS request-to-traffic ratio" | GTS requests are generated **only** by the standard openDSME allocation state machine in response to actual queue backlog; the request count is measured (not assumed) and reported (`fig_gts_requests`) |

## Reviewer #4

| comment | change |
|---|---|
| "no study devoted to the convergence of algorithmic solutions" | `TaTSA-Convergence` experiment: reward moving average, BE trajectory, ε decay over 600 s (≈ 600 beacon intervals), 5 seeds |
| "structural and functional organization of AI-based solutions is presented superficially" | `docs/IMPLEMENTATION_NOTES.md` documents the agent structure (state/action/reward, Eq. 8–9 mapping to code), its measurement inputs (promiscuous GTS-request counting on the common channel during CAP, pending-node accounting), and its output path (BE in enhanced beacon) |
| "practical recommendations for specialists" | the campaign quantifies when TaTSA pays off (aperiodic share/burstiness sweep, network size sweep) — directly usable as deployment guidance; hyperparameters used are in `simulations/tatsa.ini` |

## Reviewer #5

| comment | change |
|---|---|
| "present how Q-learning could be used to improve the traffic-aware transient slot allocation and GTS" | the Q-agent measurably suppresses the CAP contention created by transient re-allocation: compare `fig_collisions` and `fig_gts_requests` across schemes; the convergence figures show the agent settling on a BE that matches the offered request load |

## Reviewer #6

| comment | change |
|---|---|
| "add more details to the (comparative) results analysis … show why the proposed methods are superior when compared to the SOTA" | every metric is reported as mean ± std over 5 seeds for all three schemes across two sweeps (network size, aperiodic traffic intensity); the per-figure CSVs expose the raw numbers for the revised results section |

## Notes for the revised manuscript

* The simulator models DSME **channel adaptation** multichannel operation
  (openDSME's native mode); channel hopping is orthogonal to TaTSA's
  mechanisms — the transient flag and BE broadcast are carried in fields that
  exist in both modes. State this explicitly in the revised Section 4.
* The Q-agent's Eq. 8 inputs at the PAN coordinator are obtained from
  standard signaling: GTS requests are decodable at the coordinator during the
  CAP because the whole CAP runs on the common channel; allocation states come
  from the broadcast GTS responses/notifies that all one-hop neighbors process
  anyway. (In the simulation the pending-node count is provided by an oracle
  for exactness; see IMPLEMENTATION_NOTES.md.)
