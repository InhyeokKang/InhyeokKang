# TaTSA on OMNeT++/openDSME — EAAI Revision Simulation Study

OMNeT++/openDSME implementation and performance evaluation of **TaTSA**
(*Traffic-aware and Transient Slot Allocation*) for IEEE 802.15.4 **DSME**
(Deterministic and Synchronous Multichannel Extension) networks.

This repository re-implements the simulation study of the manuscript

> *"Traffic-aware and transient slot allocation for deterministic and
> synchronous multichannel extension networks"* (submitted to Engineering
> Applications of Artificial Intelligence, under revision)

on top of a **full protocol-level simulator** — [openDSME](https://www.opendsme.org)
integrated into OMNeT++ 5.7 / INET — replacing the original MATLAB link-level
model, and extends it to address all reviewer comments (realistic channel
model, 3-D deployment, SOTA baseline, convergence analysis).

## What TaTSA does

DSME networks serve mixed traffic: periodic sensor streams and event-driven
(aperiodic) bursts. The legacy standard allocates a Guaranteed Time Slot (GTS)
per handshake and releases it only after `macDSMEGTSExpirationTime` (7) idle
multi-superframes — so aperiodic traffic leaves a trail of idle slots.
TaTSA adds two mechanisms:

1. **Temporary (transient) GTS allocation** — a GTS requested for aperiodic
   traffic carries a *transient* flag (traffic type `T` of the manuscript).
   Every node that learns of the allocation (requester, responder, and
   overhearing neighbors via the broadcast response/notify) releases it
   **autonomously at the start of the next multi-superframe** — no
   deallocation handshake at all (Eqs. 4–7 of the manuscript).
2. **Q-learning backoff adaptation** — frequent re-allocation increases GTS
   request contention in the CAP. The PAN coordinator runs a Q-learning agent
   (state = backoff exponent BE, actions = {−1, 0, +1}, reward = normalized
   GTS-request reception ratio per beacon interval, Eqs. 8–9) and broadcasts
   the selected BE in the enhanced beacon; all nodes use it for CSMA/CA.

## Headline results (mean over 5 seeds)

20 node pairs, mixed periodic/aperiodic traffic (inter-burst mean 5 s):

| metric | Legacy DSME | TPS (SOTA) | TaTSA |
|---|---|---|---|
| unused GTSs | 20 057 | 6 565 | **3 714** (−81 % vs legacy) |
| collisions (corrupted frames) | 3 893 | 580 | 1 801 |
| packet transmission ratio | 0.997 | 0.996 | 0.996 |
| transient auto-deallocations | – | – | 7 093 |

Traffic-intensity sweep (30 pairs): TaTSA keeps unused GTSs flat (≈ 6 k)
while legacy DSME wastes 28 k–47 k slots as burstiness grows. The sweep also
exposes TaTSA's **operating envelope**: when the aperiodic inter-burst time
drops to ≈ 1–2 s (comparable to the 0.49 s multi-superframe, i.e. the traffic
is effectively continuous), per-multi-superframe re-allocation churn saturates
the CAP and delivery degrades — sporadic event traffic is the intended regime,
and the periodic/aperiodic classification should route sustained flows to
persistent slots.

Full campaign results (4 network sizes × 3 schemes × 5 seeds, a traffic-
intensity sweep, and Q-learning convergence traces) live in `results/`.

## Repository layout

```
src/                     inet-dsme MAC layer + vendored openDSME with TaTSA
  openDSME/dsmeLayer/tatsa/            TaTSA.h/.cc: settings + Q-learning agent
  openDSME/dsmeAdaptionLayer/scheduling/TaTSAScheduling.*  LEGACY + TATSA schedulers
  DSME.ned, DSMEPlatform.*             OMNeT++ glue, parameters, statistics
simulations/
  TaTSANet.ned           15 m × 15 m × 3 m network, log-normal shadowing medium
  tatsa.ini              full campaign definition (schemes × sweeps × seeds)
  runcampaign.sh         parallel, resumable campaign runner
analysis/
  aggregate.py           .sca → tidy CSVs (one per figure)
  plot_figures.py        Python/matplotlib previews + editable .pickle figures
  open_figure.py         reopen a .pickle figure for interactive editing
  export_convergence.sh  .vec → convergence_vectors.csv (scavetool)
  matlab/                MATLAB scripts that build native, editable .fig files
results/
  csv/                   aggregated data underlying every figure
  figures/               rendered previews (.pdf/.png) + .pickle (editable)
docs/
  REVIEWER_RESPONSE_MAP.md   reviewer comment → change in this study
  IMPLEMENTATION_NOTES.md    where and how TaTSA hooks into openDSME
SETUP.md                 toolchain build instructions (OMNeT++ 5.7 + INET fork)
```

## Editable figures

Every figure ships in three editable forms — pick whichever fits your
workflow:

* **MATLAB `.fig`** — run `analysis/matlab/make_all_figs.m` in MATLAB; it
  reads `results/csv/*.csv` and saves native `.fig` files you can restyle,
  re-position, and annotate freely (plus PDF/PNG exports).
* **matplotlib `.pickle`** — already rendered in `results/figures/`; open
  with `analysis/open_figure.py` and edit interactively.
* **CSV** — the exact numbers behind each figure, one file per figure, for
  any other tool (Excel, Origin, TikZ/pgfplots, …).

## Evaluated schemes

| scheme | description |
|---|---|
| `Legacy` | IEEE 802.15.4 DSME standard behavior: on-demand allocation, release only through the GTS expiration mechanism |
| `TPS` | Traffic-aware Predictive Scheduling (Köstler et al., 2016) — state-of-the-art adaptive DSME slot scheduler shipped with openDSME |
| `TaTSA` | proposed: transient GTS + Q-learning backoff adaptation |

## Reproducing

See [SETUP.md](SETUP.md) for the toolchain. Then:

```bash
cd simulations
./runcampaign.sh 4                 # ~1–2 h with 4 workers, resumable
cd ../analysis
python3 aggregate.py ../simulations/results_tatsa ../results/csv
./export_convergence.sh ../simulations/results_tatsa ../results/csv/convergence_vectors.csv
python3 plot_figures.py ../results/csv ../results/figures
```

## Provenance & licensing

* [openDSME](https://github.com/openDSME/openDSME) and
  [inet-dsme](https://github.com/openDSME/inet-dsme) by the Institute of
  Telematics, Hamburg University of Technology (3-clause BSD / GPL as noted in
  the file headers). Vendored here with modifications; every TaTSA change is
  marked with a `TaTSA` comment.
* TaTSA implementation, scenarios, and analysis: Inhyeok Kang.
