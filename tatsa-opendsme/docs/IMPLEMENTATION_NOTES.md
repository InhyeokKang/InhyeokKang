# TaTSA Implementation Notes (openDSME)

Where and how the two TaTSA mechanisms of the manuscript hook into
openDSME. Every modification is marked with a `TaTSA` comment in the code.

## Global switch

`src/openDSME/dsmeLayer/tatsa/TaTSA.{h,cc}` defines `TaTSASettings::enabled`
(set from the NED parameter `tatsaEnabled`). When disabled, all frame formats
are byte-identical to stock openDSME, so `Legacy`/`TPS` runs share the same
binary.

## 1. Temporary (transient) GTS allocation — manuscript §3.1

**Traffic type flag `T` (Eq. 2–4).**
`GTSManagement` (`dsmeLayer/messages/GTSManagement.*`) carries a new
`transient` bit, serialized as one extra octet in the GTS request / response /
notify command frames (only when TaTSA is enabled). The flag travels:

```
TaTSAScheduling (aperiodic node decides)            GTSSchedulingDecision.transient
  → GTSHelper::checkAndAllocateGTS                  request_parameters.transient
  → mlme_sap::DSME_GTS::request                     GTSManagement.transient  (over the air)
  → coordinator GTSManager::handleGTSRequest        indication_parameters.transient
  → GTSHelper::handleDSME_GTS_indication            response_parameters.transient
  → response / notify broadcast                     GTSManagement.transient  (over the air)
```

**Marking (SAB_temp, Eq. 4–5).**
`ACTUpdater` marks every ACT entry created from a transient handshake via
`DSMEAllocationCounterTable::markTransient()` (requester at
`notifyDelivered`, responder at `notifyReceived`, plus the UNCONFIRMED
states for robustness). Overhearing neighbors record the broadcast SAB
sub-blocks of transient allocations in `GTSManager::overheardTransient[]`.

**Autonomous release (Eq. 6–7).**
`DSMELayer::preSlotEvent` — at the pre-event of slot 0 of superframe 0, i.e.
the boundary of every multi-superframe — calls
`GTSManager::purgeTransientSlots()`, which removes transient ACT entries,
clears the corresponding `macDSMESAB` bits, and drops the overheard neighbor
sub-blocks. No deallocation command is ever transmitted. The purge point is
chosen before the MessageDispatcher prepares the first slot of the new
multi-superframe, so no dangling slot references exist.

**Schedulers** (`dsmeAdaptionLayer/scheduling/TaTSAScheduling.*`):

* `LegacyScheduling` — models the standard: the slot target follows demand
  upward only; idle slots are released exclusively by the standard expiration
  mechanism (`idleCounter > macDSMEGTSExpirationTime`, handled by
  `GTSManager`). This is the "legacy DSME" baseline of the manuscript.
* `TaTSAScheduling` — extends `LegacyScheduling`; nodes whose NED parameter
  `trafficType = "aperiodic"` size their demand from the current queue
  backlog (`ceil(queue / packetsPerGTS)`) and set the transient flag on every
  allocation request. Periodic nodes keep the legacy persistent behavior.

## 2. Q-learning backoff adaptation — manuscript §3.2

`QLearningBEAgent` (`dsmeLayer/tatsa/TaTSA.*`), owned by `DSMELayer`, active
only at the PAN coordinator.

| manuscript | code |
|---|---|
| state `s_t` = current BE | `currentBE` ∈ [`qBEMin`, `qBEMax`] |
| actions `{s−1, s, s+1}` | `selectAction` (ε-greedy) + `applyAction` (clamped) |
| reward Eq. 8 | `endOfCAP()` accumulates `N_recv,i / min(maxRecvCAP, N_child,i)` per CAP; `startOfBI()` computes `r_t = 2·avg − 1` |
| Q-update Eq. 9 | `qTable[s][a] += α(r + γ·max_a' Q(s',a') − Q[s][a])` once per beacon interval |
| BE broadcast in EB | `DSMEPANDescriptor.qBackoffExponent` (one extra octet), set in `BeaconManager::prepareEnhancedBeacon`, applied in `handleEnhancedBeacon` → `macMinBE` |

**Measurement inputs.**

* `N_recv,i` — the coordinator counts every DSME GTS Request command frame it
  can decode during the CAP, regardless of destination
  (`AckLayer::receive`, before address filtering). This is justified by the
  protocol: the entire CAP runs on the common channel, so requests between
  node pairs are receivable at the coordinator.
* `N_child,i` — nodes with pending traffic but no allocated TX GTS. In the
  simulation this is provided exactly by
  `DSMEPlatform::getPendingTxNodesForQAgent()` (a process-wide registry —
  a *simulation oracle*). In a deployment the coordinator would derive it
  from association state plus the broadcast GTS responses/notifies it already
  processes; the oracle removes estimation noise so that the reported
  convergence behavior is attributable to the learning dynamics themselves.

**Timing.** `startOfBI()` runs in `DSMELayer::preSlotEvent` at the boundary
of each beacon interval, *before* the enhanced beacon of the new interval is
composed, so the freshly selected BE is what gets broadcast.

## Statistics added

| signal / scalar | meaning |
|---|---|
| `gtsRequestsSent` | DSME GTS Request attempts (per node) |
| `transientDeallocations` | autonomously released transient GTSs |
| `dataDeliveryDelay` | MAC service delay of data frames (queueing + access) |
| `dataTxSuccess` / `dataTxFailure` | MAC-level data confirm outcomes |
| `tatsaBE`, `tatsaReward`, `tatsaEpsilon` | Q-agent trajectory per beacon interval (coordinator) |
| `numUnusedTxGTS`, `numUpperPacketsDroppedFullQueue` | stock openDSME counters used for the unused-GTS and drop metrics |

## Other changes

* `dsme_settings.h`: `MAX_NEIGHBORS` 25 → 100 (80-node topologies).
* One-slot-per-handshake rule of openDSME respected: multi-slot transient
  demand is served by consecutive handshakes (`numSlot = 1` per request).
* `MessageDispatcher` unused-slot counting and the expiration machinery are
  untouched — the legacy baseline is stock standard behavior.
