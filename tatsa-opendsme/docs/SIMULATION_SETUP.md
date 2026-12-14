# Simulation Setup and Parameter Record

Complete record of the simulation environment, every parameter value, the
experiment catalogue, the metric definitions, and the reproduction
procedure for the EAAI-25-23045 revision (TaTSA vs. Legacy DSME vs. TPS).
Everything needed to rebuild and re-run the study from scratch is in this
repository; this file is the single place that lists it.

Authoritative sources (if this file and a source ever disagree, the source
wins): `simulations/tatsa.ini` (scenario parameters), `simulations/TaTSANet.ned`
(channel model), `src/DSME.ned` (MAC parameter defaults), `src/dsme_settings.h`
(compile-time constants), `analysis/analyze_draft.py` (metric definitions).

---

## 1. Status of results (as of this backup)

| result set | config family | seeds | file | status |
|---|---|---|---|---|
| **Headline table** (20 pairs) | `*-Rev` | 10 | `results/csv/rev_summary.csv` | final, in repo |
| Scalability sweep 10-40 pairs | `*-RevN`, `*-RevN2` | 5 per point | `results/csv/rev_sweep_summary.csv` | final at 5 seeds, in repo |
| Q-learning convergence | `TaTSA-RevConv` | 5 | `results/csv/rev_convergence_vectors.csv` | final, in repo |
| 30-seed re-run of the three above | `*-Rev`, `*-RevN`, `*-RevN2` | 30 | - | **not completed**: the campaign was running when the cloud container was replaced and its raw output was lost. `tatsa.ini` is already set to `repeat = 30`; re-run with `simulations/runrev.sh` (Section 7). |
| Earlier campaigns (16-channel A/B/C, Draft, Draft1ch, Event) | see Section 6 | 3-5 | `results/csv/*.csv` | aggregated CSVs in repo |

Raw OMNeT++ output (`.sca` / `.vec`, logs) is not version-controlled; only
the aggregated CSVs and rendered figures are. All of it is regenerable from
the configs with the listed seeds (`seed-set = ${repetition}`, so run *r*
always uses seed set *r*).

---

## 2. Toolchain

| component | version / source |
|---|---|
| OS (tested) | Ubuntu 24.04, gcc 13 / clang 18 |
| OMNeT++ | 5.7 (core only, Tkenv/Qtenv/OSG disabled), `MODE=release` |
| INET | openDSME fork, `https://github.com/openDSME/inet.git` (default branch) |
| inet-dsme + openDSME | vendored and modified in `src/` (TaTSA changes marked `TaTSA`) |
| Python | 3.11, pandas, numpy, matplotlib |
| MATLAB (optional) | any release with `exportgraphics` (R2020a+) for `.fig` export |

Build steps: see `SETUP.md`.

---

## 3. Headline environment (experiment R) - all parameter values

### 3.1 Space and topology

| parameter | value |
|---|---|
| network | `TaTSANet` (`simulations/TaTSANet.ned`) |
| space | 15 m x 15 m x 3 m (3-D) |
| PAN coordinator | `host[0]`, fixed at (7.5, 7.5, 1.5) m; beaconing, GTS arbitration, Q-learning BE; no application traffic |
| node pairs | 20 (headline); sweep 10/15/20/25/30/40 -> `numHosts` = 2 x pairs + 1 |
| pair wiring | `host[2k+1]` (Tx) -> `host[2k+2]` (Rx), single hop, no routing through the coordinator |
| node positions | x, y ~ U(0, 15) m, z ~ U(0, 3) m, redrawn per seed, stationary |
| traffic class | pair k = (i-1)/2 of Tx i: **aperiodic if k mod 5 < 2** (40%), else periodic (60%) |

### 3.2 Channel / PHY

| parameter | value |
|---|---|
| PHY | IEEE 802.15.4 2.4 GHz O-QPSK, 250 kbit/s, symbol 16 us (`Ieee802154NarrowbandScalarRadio`) |
| path loss | **log-normal shadowing**, exponent alpha = 2.4, sigma = 6 dB (`LogNormalShadowing`) |
| carrier | 2450 MHz |
| TX power | 2.24 mW (3.5 dBm) (INET default) |
| receiver sensitivity | -103.74 dBm (INET default) |
| energy detection threshold | -90 dBm (INET default) |
| background noise | -100.44 dBm over 2.8 MHz (isotropic scalar) |
| range filter | `interferenceRange` |
| link margin | worst in-room path loss ~72 dB -> ~35 dB fade margin: single collision domain, probabilistic links |

### 3.3 DSME MAC (all schemes)

| parameter | value |
|---|---|
| SO / MO / BO | **4 / 5 / 6** |
| superframe | 16 slots = 1 EB + 8 CAP (`finalCAPSlot` 8) + 7 CFP GTS; 245.76 ms; slot 15.36 ms |
| multi-superframe (MD) | 2 superframes = 491.52 ms |
| beacon interval (BI) | 2 MD = 983.04 ms |
| usable channels (`numChannels`) | **1** -> GTS pool = 7 x 2 = **14 slots per MD** network-wide |
| common channel | 11 |
| CSMA/CA (Legacy, TPS) | macMinBE 3, macMaxBE 5, macMaxCSMABackoffs 4, unslotted |
| macMaxFrameRetries | 3 |
| macDSMEGTSExpirationTime | 7 (MDs) |
| macResponseWaitTime | 32 |
| GTS handshake | Request / Response / Notify in the CAP, 1 slot per handshake |
| queues (`dsme_settings.h`) | no-GTS retry buffer 12 (drops oldest, not counted as "dropped"), CAP 8, GTS queue 22 total (drops newest, counted as "dropped") |
| MAX_NEIGHBORS | 100 (raised from stock for large topologies) |

### 3.4 Schemes

| scheme | `scheduling` | key settings |
|---|---|---|
| Legacy DSME | `LEGACY` | allocate on demand (one slot per handshake); release only via GTS expiration (7 idle MDs) |
| TPS (SOTA, Koestler et al.) | `TPS` | EWMA traffic prediction, `TPSalpha` = 0.1, hysteresis on; proactive alloc/dealloc |
| **TaTSA (proposed)** | `TATSA`, `tatsaEnabled = true` | see 3.5 |

### 3.5 TaTSA parameters

| parameter | value | meaning |
|---|---|---|
| transient GTS flag | +1 octet in GTS management | aperiodic links request transient slots |
| transient release | at every MD boundary, at all nodes (requester, responder, overhearing neighbours) | autonomous, no deallocation handshake |
| slot sizing | `packetsPerGTS` = 2 | transient slots sized from queue backlog |
| periodic links | fall back to Legacy behaviour | persistent slots |
| retry gating | failed negotiation (DENIED / NO_DATA / NO_ACK / CHANNEL_ACCESS_FAILURE) -> no retry on any link until the next MD boundary | transient slots only free up there |
| Q-learning state | BE in [`qBEMin`, `qBEMax`] = [**2**, **8**] | at PAN coordinator |
| actions | {-1, 0, +1} on BE | once per BI |
| reward (Eq. 8) | 2 x avg(N_recv / min(`maxRecvCAP`, N_child)) - 1, `maxRecvCAP` = **20** | per BI |
| learning rate `qAlpha` | **0.5** (experiment R / Draft); 0.3 in the 16-channel campaign | |
| discount `qGamma` | 0.9 | |
| exploration | epsilon-greedy, epsilon0 1.0, x0.99 per BI, floor 0.05 | |
| BE dissemination | `qBackoffExponent` field in the Enhanced Beacon | |

### 3.6 Traffic

| parameter | value |
|---|---|
| payload | 75 B (largest that fits the 127 B PHY frame with headers) |
| periodic (60%) | 1 packet per MD: interval 0.49152 s |
| aperiodic (40%) | event with probability P = 0.2 per MD: interval 0.49152 s x (1 + geometric(0.2)) (mean 5 MD = 2.46 s), 1 packet per event |
| traffic start | 30 s; generator warm-up 60 s, cool-down 15 s |

### 3.7 Measurement

| parameter | value |
|---|---|
| sim-time-limit | 390 s (690 s for `TaTSA-RevConv`) |
| warm-up (statistics discarded) | 90 s -> 300 s measurement window |
| replications | `repeat` (10 headline, 5 per sweep point, 30 configured), `seed-set = ${repetition}` |
| reported | mean +/- standard deviation over seeds |

---

## 4. Metric definitions (`analysis/analyze_draft.py`)

All seven are the manuscript's Section 4.2 metrics.

| column | manuscript metric | definition |
|---|---|---|
| `unused_gts` | Number of unused GTSs | allocated-but-idle TX GTSs, network total (`numUnusedTxGTS`) |
| `dropped_ap` | Number of dropped packets | queue-full drops at aperiodic transmitters |
| `delay_ms_ap` | Average queueing delay | count-weighted mean `dataDeliveryDelay` of aperiodic Tx frames (ms) |
| `ptr_ap` | Packet transmission ratio | delivered / generated for aperiodic transmitters (dummy packets excluded) |
| `thr_ap_bps` | Aggregate throughput (aperiodic) | delivered aperiodic packets x 600 bit / 300 s |
| `collisions` | Total number of collisions | corrupted frames received, network total (`corruptedFrameReceived:count`) |
| `gts_requests` | DSME GTS Request attempts | GTS Request commands sent (`gtsRequestsSent:count`) |

Aperiodic transmitter test: host index i odd and ((i-1)//2) mod 5 < 2.

---

## 5. Current results (experiment R)

Headline, 20 pairs, 10 seeds (`rev_summary.csv`):

| metric | Legacy | TPS | TaTSA |
|---|---|---|---|
| unused GTSs | 331.8 | 557.9 | **296.6** |
| dropped packets | 49.7 | 95.3 | **35.3** |
| average queueing delay | 15.8 s | 20.2 s | **13.1 s** |
| packet transmission ratio | 0.80 | 0.80 | **0.87** |
| aperiodic throughput | 1569 bps | 1589 bps | **1697 bps** |
| total collisions | 303.1 k | 126.7 k | **101.4 k** |
| GTS request attempts | 24.4 k | **7.1 k** | 7.4 k (tie, +4%) |

Sweep (5 seeds): TaTSA window 10-20 pairs; crossover at 25 pairs (TPS takes
delivery metrics); 30-40 pairs limit analysis (TaTSA keeps ~2x fewer
collisions, 2-4x fewer requests). Details: `docs/RESULTS_SUMMARY.md`.

---

## 6. Experiment catalogue (`simulations/tatsa.ini`)

| family | network / channel | varies | seeds | aggregated output |
|---|---|---|---|---|
| `Legacy/TPS/TaTSA` (base) | TaTSANet, 3-D, shadowing, 16 ch, SO/MO/BO 3/5/6 | - | 5 | - |
| A `*-Nodes` | as base | 10/20/30/40 pairs | 5 | `summary_runs.csv`, `fig_*__nodes.csv` |
| B `*-Load` | as base, 30 pairs | aperiodic inter-burst mean 1/2/5/10 s | 5 | `summary_runs.csv`, `fig_*__load.csv` |
| C `TaTSA-Convergence` | as base, 40 pairs, 690 s | - | 5 | `convergence_vectors.csv` |
| P `*-Paper` | Net802154, 2-D, deterministic path loss | 20-80 pairs | 3 | (exploratory) |
| D `*-Draft` | Net802154, 2-D, 16 ch, SO/MO/BO 4/5/6 | pairs 10-40, P 0.2/0.8 | 3 | `draft_summary.csv` |
| D' `*-Draft1ch` | as D, 1 channel | pairs 10-40, P 0.2/0.8 | 3 | `draft_summary.csv` |
| E `*-Event` / `*-EventLoad` | TaTSANet, 2 ch, correlated events | pairs / event mean | 3 | `event_summary.csv` |
| W `*-Win` | TaTSANet, 2 ch | pairs | 3 | (exploratory) |
| **R `*-Rev`** | **TaTSANet, 3-D, shadowing, 1 ch, SO/MO/BO 4/5/6** | **20 pairs** | 10 (30 configured) | `rev_summary.csv` |
| **R `*-RevN`, `*-RevN2`** | as R | **10/20/30/40 and 15/25 pairs** | 5 (30 configured) | `rev_sweep_summary.csv`, `fig_rev_*__pairs.csv` |
| **R `TaTSA-RevConv`** | as R, 690 s, coordinator vectors | - | 5 | `rev_convergence_vectors.csv` |

---

## 7. Reproduction (experiment R)

```bash
# 1. toolchain + build: follow SETUP.md (OMNeT++ 5.7, openDSME INET fork, src/)
# 2. run (resumable; set OMNETPP_ROOT / INET_ROOT if not under /home/user/sim)
cd simulations
./runrev.sh $(nproc)                         # all R configs
./runrev.sh $(nproc) Legacy-Rev TPS-Rev TaTSA-Rev   # headline only

# 3. aggregate (from simulations/)
python3 ../analysis/analyze_draft.py results_rev '*-Rev-*'
cp results_rev/draft_summary.csv ../results/csv/rev_summary.csv
python3 ../analysis/analyze_draft.py results_rev '*Rev[N]*'
cp results_rev/draft_summary.csv ../results/csv/rev_sweep_summary.csv
../analysis/export_convergence.sh results_rev ../results/csv/rev_convergence_vectors.csv TaTSA-RevConv

# 4. figures (from repository root of tatsa-opendsme/)
python3 analysis/plot_rev.py results/csv/rev_summary.csv results/figures
python3 analysis/plot_figures.py results/csv results/figures
python3 analysis/plot_environment.py results/figures
# MATLAB .fig: in analysis/matlab/ run make_rev_figs, make_all_figs, make_convergence_figs
```

Cost: one run is ~1 min of wall time per core at 20 pairs (longer at 30-40
pairs); the full 30-seed experiment-R campaign (590 runs) takes ~10 h on 4
cores.

---

## 8. Repository map

| path | content |
|---|---|
| `src/` | inet-dsme + vendored openDSME with TaTSA (`dsmeAdaptionLayer/scheduling/TaTSAScheduling.*`, `dsmeLayer/TaTSA.*`, GTSManager, DSMELayer, BeaconManager, MessageDispatcher, AckLayer, DSMEPlatform, `DSME.ned`, `dsme_settings.h`, `applications/generic/PRRTrafGen.*`) |
| `simulations/` | `tatsa.ini`, `TaTSANet.ned`, `Net802154.ned`, host NED, runner scripts (`runrev.sh`, `runcampaign.sh`, `runpaper.sh`) |
| `analysis/` | aggregation (`analyze_draft.py`, `aggregate.py`, `analyze_event.py`), plotting (`plot_rev.py`, `plot_figures.py`, `plot_environment.py`, `open_figure.py`), MATLAB scripts |
| `results/csv/` | all aggregated results |
| `results/figures/` | all figures as PDF + PNG + pickle (editable) |
| `docs/` | this file, `RESULTS_SUMMARY.md`, `IMPLEMENTATION_NOTES.md`, `REVIEWER_RESPONSE_MAP.md`, `RESPONSE_LETTER_DRAFT.md` |
