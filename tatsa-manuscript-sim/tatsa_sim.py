"""
Slot-level Monte Carlo simulator of an IEEE 802.15.4 DSME network for the TaTSA manuscript
(EAAI-25-23045, revised manuscript, Section 5).

One run = one random deployment + one traffic realisation, simulated for a warm-up period
followed by a 150-MD measurement window.  Time advances in backoff units
(aUnitBackoffPeriod = 20 symbols = 0.32 ms) inside the CAP and GTS by GTS inside the CFP.

Modelled (manuscript Section 5.1, Table 2)
    * multi-superframe SO/MO/BO = 4/5/6: slot 0 beacon, slots 1-8 CAP, slots 9-15 CFP,
      2 superframes per MD, 2 MDs per BI
    * 16 channels -> 224 GTSs per MD; each periodic node holds 8 GTSs from network formation
    * 20 % periodic nodes (1 packet at the start of every MD), 80 % aperiodic nodes
      (Poisson arrivals, mean interval T MDs, one 127-byte packet and one GTS per event)
    * queue of 10 packets per node, oldest packet discarded on overflow
    * slotted CSMA/CA in the CAP (CW = 2, macMinBE 3, macMaxBE 8)
    * DSME GTS Request (unicast, ACK) / Response (broadcast) / Notify (broadcast) handshake
    * log-normal shadowing link model (n = 2.6, sigma = 6 dB, 0 dBm, -95 dBm)
    * Experiment 1 GTS allocation: legacy DSME, i-DSME, STREAM-E, TaTSA
    * Experiment 2 CAP backoff (all on TaTSA allocation): standard CSMA/CA, I-ABA,
      per-node Q-learning, TaTSA coordinator Q-learning

TaTSA temporary GTS: lives inside the MD in which it is allocated and is removed by every node at
the start of the next MD, whether or not it was used (Section 4.1, Eq. 6-7).

Comparison schemes: the standard expiration rule; a GTS over which nothing has been transmitted
for macDsmeGtsExpirationTime = 7 consecutive MDs is released with a deallocation handshake.

Every value the manuscript does not state is collected in DEFAULTS and marked as such.
"""

import math
from collections import deque

import numpy as np

# ---------------------------------------------------------------------------------------------
# frame structure (IEEE 802.15.4-2015, 2.4 GHz O-QPSK, SO = 4, MO = 5, BO = 6)
# ---------------------------------------------------------------------------------------------
UNIT_S = 20 * 16e-6              # aUnitBackoffPeriod: 20 symbols x 16 us = 0.32 ms
SLOT_U = 48                      # one superframe slot = 60 * 2^4 symbols = 15.36 ms = 48 units
SF_U = 16 * SLOT_U               # superframe = 245.76 ms
CAP_U = 8 * SLOT_U               # CAP = slots 1..8
CFP_FIRST = 9                    # CFP = slots 9..15 (7 GTS time slots)
GTS_PER_SF = 7
SF_PER_MD = 2
MD_U = SF_PER_MD * SF_U          # multi-superframe = 491.52 ms
MD_S = MD_U * UNIT_S
MD_PER_BI = 2
NUM_CH = 16
TS_PER_MD = SF_PER_MD * GTS_PER_SF        # 14 GTS time slots per MD -> 14 x 16 = 224 GTSs
PKT_BITS = 127 * 8

DEFAULTS = dict(
    # ---------------- stated in the manuscript --------------------------------------------
    area=(15.0, 15.0, 3.0),          # 15 x 15 m, heights 0-3 m
    pair_dist=10.0,                  # Tx-Rx pairing distance
    ple=2.6, sigma=6.0,              # log-normal shadowing
    tx_dbm=0.0, sens_dbm=-95.0,
    periodic_ratio=0.2,
    periodic_gts=8,
    queue_cap=10,
    expiration_md=7,
    min_be=3, max_be=8,
    measure_md=150,
    q_alpha=0.5, q_gamma=0.9, q_eps=0.1,
    # ---------------- not stated in the manuscript (assumptions) ---------------------------
    coord_pos=(7.5, 7.5, 1.5),       # PAN coordinator at the centre of the area
    pl_d0=40.2,                      # free-space loss at 1 m, 2.4 GHz
    warmup_md=20,                    # "network synchronization and settling phases"
    max_csma_backoffs=4,             # macMaxCSMABackoffs (standard default)
    max_frame_retries=3,             # macMaxFrameRetries (standard default)
    len_req=4,                       # GTS Request frame, backoff units
    len_req_tatsa=5,                 # TaTSA Request carries the traffic flag and SAB matrix
    len_ack=2,                       # turnaround + ACK
    len_rsp=5, len_ntf=5,            # Response / Notify (broadcast, no ACK)
    rsp_wait_md=1,                   # macResponseWaitTime = 32 base superframes = 1 MD
    frames_per_gts=1,                # one data frame per GTS
    max_data_tries=4,                # 1 + macMaxFrameRetries for data frames in GTSs
    max_recv_cap=4,                  # TaTSA maxRecvCAP (Eq. 8)
    tatsa_release="boundary",        # TaTSA temporary GTS release rule:
                                     #   "boundary": removed at the start of the next MD, used or not
                                     #   "idle1":    removed at the end of an MD in which it was not used
    iaba_gain=2.0,                   # I-ABA: CW = 2^macMinBE * (1 + gain * p_coll)
    iaba_ewma=0.2,                   # I-ABA: EWMA factor of the collision probability
    idsme_window_md=8,               # i-DSME: rate observed over the last 8 MDs
    streame_ewma=0.3,                # STREAM-E: EWMA factor of the per-MD demand
)

ALLOC_SCHEMES = ("legacy", "idsme", "streame", "tatsa")
BACKOFF_SCHEMES = ("std", "iaba", "pnql", "tatsa")


def _phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


class Frame:
    __slots__ = ("owner", "kind", "length", "unicast", "nb", "be", "retries", "rem", "info")

    def __init__(self, owner, kind, length, unicast, info=None):
        self.owner = owner          # pair index, -1 = coordinator
        self.kind = kind            # 'req', 'dreq', 'rsp', 'drsp', 'ntf'
        self.length = length        # air time incl. ACK, backoff units
        self.unicast = unicast
        self.nb = 0
        self.be = 3.0
        self.retries = 0
        self.rem = 0
        self.info = info


class Gts:
    __slots__ = ("ts", "ch", "temp", "static", "known", "idle", "used", "first_t", "md")

    def __init__(self, ts, ch, temp, static, known, first_t, md):
        self.ts, self.ch = ts, ch
        self.temp, self.static, self.known = temp, static, known
        self.idle = 0
        self.used = False
        self.first_t = first_t      # absolute time of the first usable occurrence
        self.md = md


class Sim:
    def __init__(self, n_pairs, T_md, alloc="tatsa", backoff="std", seed=0, **kw):
        p = self.p = dict(DEFAULTS)
        p.update(kw)
        self.n = n_pairs
        self.T_md = T_md
        self.alloc = alloc
        self.backoff = backoff
        rng_dep = np.random.default_rng([seed, 11])
        rng_trf = np.random.default_rng([seed, 22])
        self.rng = np.random.default_rng([seed, 33, ALLOC_SCHEMES.index(alloc),
                                          BACKOFF_SCHEMES.index(backoff), n_pairs, T_md])

        # ---------------- deployment (common to all schemes for a given seed) -------------
        W, L, H = p["area"]
        n = n_pairs
        tx = np.column_stack([rng_dep.uniform(0, W, n), rng_dep.uniform(0, L, n), rng_dep.uniform(0, H, n)])
        rx = np.empty_like(tx)
        for k in range(n):
            while True:
                c = np.array([rng_dep.uniform(0, W), rng_dep.uniform(0, L), rng_dep.uniform(0, H)])
                if np.linalg.norm(c - tx[k]) <= p["pair_dist"]:
                    rx[k] = c
                    break
        self.tx_pos, self.rx_pos = tx, rx
        coord = np.array(p["coord_pos"])
        n_per = int(round(p["periodic_ratio"] * n))
        self.periodic = np.zeros(n, dtype=bool)
        self.periodic[rng_dep.permutation(n)[:n_per]] = True
        self.aper = np.flatnonzero(~self.periodic)
        self.is_aper = ~self.periodic

        # per-link frame success probability: log-normal shadowing against the sensitivity
        def psucc(a, b):
            d = max(float(np.linalg.norm(a - b)), 1.0)
            margin = p["tx_dbm"] - (p["pl_d0"] + 10 * p["ple"] * math.log10(d)) - p["sens_dbm"]
            return _phi(margin / p["sigma"])
        self.p_up = np.array([psucc(tx[k], coord) for k in range(n)])     # node -> coordinator
        self.p_down = self.p_up                                            # coordinator -> node
        self.p_data = np.array([psucc(tx[k], rx[k]) for k in range(n)])  # Tx -> Rx in its GTS

        # ---------------- traffic ---------------------------------------------------------
        self.total_md = p["warmup_md"] + p["measure_md"]
        self.t_meas = p["warmup_md"] * MD_U
        self.t_end = self.total_md * MD_U
        arr = []
        mean_u = T_md * MD_U
        for k in self.aper:
            t = rng_trf.exponential(mean_u)
            while t < self.t_end:
                arr.append((int(t), int(k)))
                t += rng_trf.exponential(mean_u)
        arr.sort()
        self.arrivals = arr
        self.ai = 0

        # ---------------- state -----------------------------------------------------------
        self.queue = [deque() for _ in range(n)]       # arrival times
        self.qtries = [deque() for _ in range(n)]      # failed data attempts of queued packets
        self.occ = -np.ones((TS_PER_MD, NUM_CH), dtype=np.int32)
        self.gts = [[] for _ in range(n)]
        self.hs = [None] * n                           # None / 'csma' / 'wait' / 'list'
        self.hs_deadline = np.zeros(n, dtype=np.int64)
        self.blocked_until_md = np.zeros(n, dtype=np.int64)
        self.dealloc = [None] * n                      # Gts being deallocated
        self.node_q = [deque() for _ in range(n)]
        self.coord_q = deque()
        self.active = {}                               # owner -> Frame in CSMA
        self.on_air_owners = set()                     # owners whose frame is being transmitted
        self.recv = 0
        self.waitlist = {}                             # i-DSME / STREAM-E: pair -> request time

        # periodic GTSs: 8 per periodic node, spread over the 14 time slots
        load = np.zeros(TS_PER_MD, dtype=int)
        for k in np.flatnonzero(self.periodic):
            for ts in sorted(range(TS_PER_MD), key=lambda s: (load[s], self.rng.random()))[: p["periodic_gts"]]:
                ch = int(np.flatnonzero(self.occ[ts] < 0)[0])
                self.occ[ts, ch] = k
                load[ts] += 1
                self.gts[k].append(Gts(ts, ch, False, True, True, 0, 0))

        # backoff-scheme state
        self.iaba_p = np.zeros(n)
        self.pn_q = np.zeros((n, p["max_csma_backoffs"] + 1, 2 ** p["max_be"]))
        self.pn_last = {}
        self.tq = np.zeros((6, 3))
        self.t_be = p["min_be"]
        self.t_prev = None
        self.cap_recv, self.cap_neigh = [], []

        # i-DSME / STREAM-E traffic statistics
        self.gen_md = np.zeros(n)
        self.gen_hist = np.zeros((n, p["idsme_window_md"]))
        self.lam = np.zeros(n)

        # ---------------- metrics ---------------------------------------------------------
        self.m = dict(gen=0, deliv=0, delay=0.0, drop=0, unused=0, unused_per=0,
                      req=0, req_tx=0, req_coll=0, coll_events=0, cafail=0)
        self.series = dict(be=[], jain=[], coll=[])
        self._md_be = []
        self._md_tx = 0
        self._md_coll = 0

    # ------------------------------------------------------------------------------------------
    def meas(self, t):
        return t >= self.t_meas

    def ts_time(self, md, ts):
        sf, j = divmod(ts, GTS_PER_SF)
        return md * MD_U + sf * SF_U + (CFP_FIRST + j) * SLOT_U

    # ---------------- traffic -------------------------------------------------------------------
    def push_packet(self, k, t):
        q = self.queue[k]
        if len(q) >= self.p["queue_cap"]:
            old = q.popleft()
            self.qtries[k].popleft()
            if self.is_aper[k] and self.meas(old):
                self.m["drop"] += 1
        q.append(t)
        self.qtries[k].append(0)

    def deliver_arrivals(self, now):
        a = self.arrivals
        while self.ai < len(a) and a[self.ai][0] <= now:
            t, k = a[self.ai]
            self.ai += 1
            self.gen_md[k] += 1
            if self.meas(t):
                self.m["gen"] += 1
            self.push_packet(k, t)

    # ---------------- GTS bookkeeping -------------------------------------------------------------
    def dyn_gts(self, k):
        return [g for g in self.gts[k] if not g.static]

    def find_slot(self, now, md, current_md_only):
        """first free (time slot, channel); TaTSA only searches the slots still ahead in this MD,
        the other schemes search the whole MD starting from a random preferred slot"""
        if current_md_only:
            cand = [ts for ts in range(TS_PER_MD) if self.ts_time(md, ts) > now]
        else:
            s0 = int(self.rng.integers(TS_PER_MD))
            cand = [(s0 + i) % TS_PER_MD for i in range(TS_PER_MD)]
        for ts in cand:
            free = np.flatnonzero(self.occ[ts] < 0)
            if len(free):
                return ts, int(free[int(self.rng.integers(len(free)))])
        return None

    def grant(self, k, ts, ch, now, md, temp):
        self.occ[ts, ch] = k
        first = self.ts_time(md, ts)
        if first <= now:
            first += MD_U
        g = Gts(ts, ch, temp, False, False, first, md)
        self.gts[k].append(g)
        return g

    def release(self, k, g):
        if self.occ[g.ts, g.ch] == k:
            self.occ[g.ts, g.ch] = -1
        if g in self.gts[k]:
            self.gts[k].remove(g)

    # ---------------- backoff schemes -------------------------------------------------------------
    def initial_be(self, owner):
        p = self.p
        if owner < 0 or self.backoff == "std":
            return float(p["min_be"])
        if self.backoff == "tatsa":
            return float(self.t_be)
        if self.backoff == "iaba":
            return p["min_be"] + math.log2(1.0 + p["iaba_gain"] * self.iaba_p[owner])
        return float(p["min_be"])      # per-node QL keeps the standard window, see pick_counter

    def backoff_draw(self, be):
        return int(self.rng.integers(max(1, int(round(2.0 ** be)))))

    # ---- per-node Q-learning (Zheng et al., 2023), as described in the manuscript:
    #      each node selects its backoff counter within its contention window from a Q-table
    #      learned over the locally observed channel state.
    #      state  = number of busy CCAs observed in the current access attempt (NB = 0..4)
    #      action = backoff counter c in [0, 2^BE - 1] of the current window (standard BE)
    #      reward = +1 frame acknowledged, -1 collision / failure, 0 busy CCA (next state NB+1)
    def pick_counter(self, f):
        k = f.owner
        w = max(1, int(round(2.0 ** f.be)))
        s = min(f.nb, self.p["max_csma_backoffs"])
        if self.rng.random() < self.p["q_eps"]:
            c = int(self.rng.integers(w))
        else:
            row = self.pn_q[k, s, :w]
            c = int(self.rng.choice(np.flatnonzero(row == row.max())))
        self.pn_last[k] = (s, c)
        return c

    def pn_update(self, k, r, s2=None, w2=None):
        if k not in self.pn_last:
            return
        s, c = self.pn_last.pop(k)
        target = r if s2 is None else r + self.p["q_gamma"] * self.pn_q[k, s2, :w2].max()
        self.pn_q[k, s, c] += self.p["q_alpha"] * (target - self.pn_q[k, s, c])

    def draw(self, f):
        """backoff counter for the frame's current window"""
        if self.backoff == "pnql" and f.owner >= 0 and f.kind == "req":
            return self.pick_counter(f)
        return self.backoff_draw(f.be)

    def learn(self, k, outcome):
        """local feedback of a request transmission: 'ok', 'coll', 'fail'"""
        p = self.p
        if self.backoff == "iaba":
            c = 1.0 if outcome == "coll" else 0.0
            self.iaba_p[k] = (1 - p["iaba_ewma"]) * self.iaba_p[k] + p["iaba_ewma"] * c
        elif self.backoff == "pnql":
            self.pn_update(k, 1.0 if outcome == "ok" else -1.0)

    # ---------------- CSMA ------------------------------------------------------------------------
    def start_csma(self, f, now):
        be0 = self.initial_be(f.owner)
        f.be, f.nb = be0, 0
        f.rem = self.draw(f)
        self.active[f.owner] = f
        if f.owner >= 0 and f.kind == "req" and f.retries == 0 and self.meas(now):
            if self.backoff == "pnql":
                # equivalent initial BE: window [0, 2c+1] whose mean equals the chosen counter
                be0 = 1.0 + math.log2(f.rem + 1)
            self._md_be.append(be0)

    def activate(self, now):
        for k, q in enumerate(self.node_q):
            if q and k not in self.active and k not in self.on_air_owners:
                self.start_csma(q.popleft(), now)
        if self.coord_q and -1 not in self.active and -1 not in self.on_air_owners:
            self.start_csma(self.coord_q.popleft(), now)

    def new_request(self, k, now):
        self.hs[k] = "csma"
        if self.meas(now):
            self.m["req"] += 1
        ln = self.p["len_req_tatsa"] if self.alloc == "tatsa" else self.p["len_req"]
        self.node_q[k].append(Frame(k, "req", ln + self.p["len_ack"], True))

    def sab_has_free(self, now, md):
        """a node only requests when its SAB view shows a free GTS (all nodes overhear the
        broadcast Responses / Notifies, so the view equals the coordinator's table)"""
        if self.alloc == "tatsa":
            return any((self.occ[ts] < 0).any() for ts in range(TS_PER_MD) if self.ts_time(md, ts) > now)
        return bool((self.occ < 0).any())

    def issue_requests(self, now):
        md = now // MD_U
        free = None
        for k in self.aper:
            if self.hs[k] is None and self.dealloc[k] is None and self.queue[k] \
                    and not self.dyn_gts(k) and self.blocked_until_md[k] <= md:
                if free is None:
                    free = self.sab_has_free(now, md)
                if not free:
                    return
                self.new_request(k, now)

    # ---------------- CAP -------------------------------------------------------------------------
    def run_cap(self, cap_start):
        """slotted CSMA/CA: after the backoff the node performs CCA at the next two backoff
        boundaries and transmits at the third.  A CCA does not detect a transmission that starts
        at the same boundary, so frames whose backoffs end within one unit of each other collide."""
        p = self.p
        cap_end = cap_start + CAP_U
        air = []                                            # [start, end, frame, collided]
        self.recv = 0
        self.deliver_arrivals(cap_start)
        self.issue_requests(cap_start)
        for now in range(cap_start, cap_end + 1):
            if air:
                done = [x for x in air if x[1] <= now]
                if done:
                    air = [x for x in air if x[1] > now]
                    for x in done:
                        self.finish_tx(x, now)
            if now == cap_end:
                break
            if self.ai < len(self.arrivals) and self.arrivals[self.ai][0] <= now:
                self.deliver_arrivals(now)
                self.issue_requests(now)
            self.activate(now)
            if not self.active:
                continue
            ready = []
            for f in self.active.values():
                if f.rem > 0:
                    f.rem -= 1
                else:
                    ready.append(f)
            for f in ready:
                busy = any((s < now < e) or (s <= now and e > now + 1) for s, e, _, _ in air)
                if busy:
                    f.nb += 1
                    f.be = min(f.be + 1, p["max_be"])
                    if f.nb > p["max_csma_backoffs"]:
                        self.fail_frame(f, now, "cafail")
                    else:
                        if self.backoff == "pnql" and f.owner >= 0 and f.kind == "req":
                            self.pn_update(f.owner, 0.0, f.nb, int(round(2.0 ** f.be)))
                        f.rem = self.draw(f)
                    continue
                s = now + 2
                e = s + f.length
                if e > cap_end:                             # does not fit: continue in next CAP
                    f.rem = self.backoff_draw(f.be)
                    continue
                del self.active[f.owner]
                self.on_air_owners.add(f.owner)
                x = [s, e, f, False]
                new_event = True
                for y in air:
                    if y[0] < e and s < y[1]:
                        if y[3]:
                            new_event = False
                        y[3] = True
                        x[3] = True
                if x[3] and new_event and self.meas(now):
                    self.m["coll_events"] += 1
                air.append(x)
        return self.recv

    def finish_tx(self, x, now):
        s, e, f, coll = x
        self.on_air_owners.discard(f.owner)
        if f.kind == "req" and self.meas(s):
            self.m["req_tx"] += 1
            self._md_tx += 1
            if coll:
                self.m["req_coll"] += 1
                self._md_coll += 1
        if coll:
            self.on_loss(f, now, "coll")
        elif self.on_air(f, now):
            if f.kind == "req":
                self.recv += 1
        else:
            self.on_loss(f, now, "fail")

    # ---------------- frame outcomes --------------------------------------------------------------
    def on_air(self, f, now):
        """collision-free transmission; returns False if the channel lost it"""
        k = f.owner
        md = now // MD_U
        if f.kind == "req":
            if self.rng.random() >= self.p_up[k]:
                return False
            self.learn(k, "ok")
            self.coord_request(k, now, md)
            return True
        if f.kind == "dreq":
            if self.rng.random() >= self.p_up[k]:
                return False
            self.coord_q.append(Frame(-1, "drsp", self.p["len_rsp"], False, info=k))
            return True
        if f.kind == "rsp":
            kk, g = f.info
            heard = self.rng.random() < self.p_down[kk]
            if g is None:                                   # denied
                if heard and self.hs[kk] == "wait":
                    self.hs[kk] = None
                    self.blocked_until_md[kk] = md + 1
                return True
            if heard and self.hs[kk] in ("wait", "list") and g in self.gts[kk]:
                g.known = True
                self.hs[kk] = None
                self.node_q[kk].append(Frame(kk, "ntf", self.p["len_ntf"], False))
            return True
        if f.kind == "drsp":
            kk = f.info
            if self.rng.random() < self.p_down[kk] and self.dealloc[kk] is not None:
                self.release(kk, self.dealloc[kk])
                self.dealloc[kk] = None
                self.node_q[kk].append(Frame(kk, "ntf", self.p["len_ntf"], False))
            return True
        return True                                          # notify

    def on_loss(self, f, now, why):
        k = f.owner
        if f.unicast:                                       # req / dreq: no ACK -> retransmit
            if f.kind == "req":
                self.learn(k, why)
            f.retries += 1
            if f.retries > self.p["max_frame_retries"]:
                self.fail_frame(f, now, "retry")
            else:
                self.start_csma(f, now)
        # a lost broadcast Response leaves the reservation orphaned at the coordinator;
        # the requester times out after macResponseWaitTime

    def fail_frame(self, f, now, why):
        k = f.owner
        if self.active.get(k) is f:
            del self.active[k]
        if why == "cafail" and self.meas(now):
            self.m["cafail"] += 1
        md = now // MD_U
        if f.kind == "req":
            if why == "cafail":
                self.learn(k, "fail")
            self.hs[k] = None
            self.blocked_until_md[k] = md + 1
        elif f.kind == "dreq":
            self.dealloc[k] = None                          # retried at the next MD boundary

    # ---------------- coordinator -----------------------------------------------------------------
    def coord_request(self, k, now, md):
        if self.alloc in ("legacy", "tatsa"):
            tatsa = self.alloc == "tatsa"
            slot = self.find_slot(now, md, current_md_only=tatsa)
            g = None if slot is None else self.grant(k, slot[0], slot[1], now, md, temp=tatsa)
            self.coord_q.append(Frame(-1, "rsp", self.p["len_rsp"], False, info=(k, g)))
            self.hs[k] = "wait"
            self.hs_deadline[k] = now + self.p["rsp_wait_md"] * MD_U
        else:                                               # decided in the next allocation round
            self.waitlist.setdefault(k, now)
            self.hs[k] = "list"
            self.hs_deadline[k] = (md + 1) * MD_U + self.p["rsp_wait_md"] * MD_U

    def allocation_round(self, now, md):
        """i-DSME / STREAM-E: pending requests are served once per MD in priority order"""
        cand = [k for k in self.waitlist if not self.dyn_gts(k)]
        for k in list(self.waitlist):
            if k not in cand:
                del self.waitlist[k]
        if not cand:
            return
        cand = np.array(cand)
        tie = self.rng.random(len(cand))
        if self.alloc == "idsme":
            # PROMETHEE-style net outranking flow over the node's traffic criteria
            crit = np.column_stack([
                self.gen_hist[cand].sum(axis=1),                      # recent generation rate
                [len(self.queue[k]) for k in cand],                   # backlog
                -np.array([self.waitlist[k] for k in cand], float),   # earlier request first
            ])
            if len(cand) > 1:
                pref = (crit[:, None, :] > crit[None, :, :]).mean(axis=2)
                score = (pref.sum(axis=1) - pref.sum(axis=0)) / (len(cand) - 1)
            else:
                score = np.zeros(1)
        else:
            # STREAM-E: per-node share from the smoothed demand estimate
            score = self.lam[cand] + np.array([len(self.queue[k]) for k in cand]) / self.p["queue_cap"]
        for i in np.lexsort((tie, -score)):
            k = int(cand[i])
            slot = self.find_slot(now, md, current_md_only=False)
            if slot is None:
                break
            g = self.grant(k, slot[0], slot[1], now, md, temp=False)
            del self.waitlist[k]
            self.coord_q.append(Frame(-1, "rsp", self.p["len_rsp"], False, info=(k, g)))

    # ---------------- CFP -------------------------------------------------------------------------
    def run_cfp(self, md, sfi):
        p = self.p
        for j in range(GTS_PER_SF):
            ts = sfi * GTS_PER_SF + j
            t0 = self.ts_time(md, ts)
            self.deliver_arrivals(t0)
            for ch in range(NUM_CH):
                k = int(self.occ[ts, ch])
                if k < 0:
                    continue
                g = next((g for g in self.gts[k] if g.ts == ts and g.ch == ch), None)
                if g is None or not g.known or g.first_t > t0:
                    continue
                q = self.queue[k]
                if not q:
                    continue
                g.used = True
                for _ in range(p["frames_per_gts"]):
                    if not q:
                        break
                    if self.rng.random() < self.p_data[k]:
                        a = q.popleft()
                        self.qtries[k].popleft()
                        if self.is_aper[k] and self.meas(a):
                            self.m["deliv"] += 1
                            self.m["delay"] += (t0 - a) * UNIT_S
                    else:
                        self.qtries[k][0] += 1
                        if self.qtries[k][0] >= p["max_data_tries"]:
                            q.popleft()
                            self.qtries[k].popleft()

    # ---------------- MD boundaries ---------------------------------------------------------------
    def end_of_md(self, md):
        meas = md >= self.p["warmup_md"]
        for k in range(self.n):
            for g in self.gts[k]:
                if g.first_t > self.ts_time(md, g.ts):
                    continue                                 # first occurrence is in a later MD
                if g.used:
                    g.idle = 0
                else:
                    g.idle += 1
                    if meas:
                        if g.static:
                            self.m["unused_per"] += 1
                        else:
                            self.m["unused"] += 1
                g.used = False
        if self.alloc == "tatsa":
            return
        # standard expiration: idle for macDsmeGtsExpirationTime MDs -> deallocation
        for k in self.aper:
            for g in self.dyn_gts(k):
                if g.idle >= self.p["expiration_md"]:
                    if not g.known:
                        self.release(k, g)                   # orphan: coordinator side expires it
                    elif self.dealloc[k] is None and self.hs[k] is None:
                        self.dealloc[k] = g
                        self.node_q[k].append(Frame(k, "dreq", self.p["len_req"] + self.p["len_ack"], True))

    def start_of_md(self, md):
        now = md * MD_U
        if self.alloc == "tatsa":
            idle_rule = self.p["tatsa_release"] == "idle1"
            for k in self.aper:
                for g in [g for g in self.gts[k] if g.temp]:
                    if not idle_rule or g.idle >= 1:
                        self.release(k, g)
        for k in self.aper:
            if self.hs[k] in ("wait", "list") and now >= self.hs_deadline[k]:
                self.hs[k] = None
                self.waitlist.pop(k, None)
                for g in self.dyn_gts(k):
                    if not g.known and self.alloc == "tatsa":
                        self.release(k, g)
        self.gen_hist = np.roll(self.gen_hist, 1, axis=1)
        self.gen_hist[:, 0] = self.gen_md
        a = self.p["streame_ewma"]
        self.lam = (1 - a) * self.lam + a * self.gen_md
        self.gen_md[:] = 0
        if self.alloc in ("idsme", "streame") and self.waitlist:
            self.allocation_round(now, md)
        for k in np.flatnonzero(self.periodic):
            self.push_packet(k, now)

    # ---------------- TaTSA coordinator Q-learning (Eq. 8-10, Algorithm 1) -------------------------
    def tatsa_update(self):
        p = self.p
        if self.cap_recv:
            terms = [r / min(p["max_recv_cap"], nn) for r, nn in zip(self.cap_recv, self.cap_neigh) if nn > 0]
            r = 2.0 / len(self.cap_recv) * sum(terms) - 1.0
            s = self.t_be - 3
            if self.t_prev is not None:
                ps, pa = self.t_prev
                self.tq[ps, pa] += p["q_alpha"] * (r + p["q_gamma"] * self.tq[s].max() - self.tq[ps, pa])
        s = self.t_be - 3
        acts = [a for a in range(3) if 3 <= self.t_be + a - 1 <= p["max_be"]]
        if self.rng.random() > p["q_eps"]:
            best = max(self.tq[s, a] for a in acts)
            a = int(self.rng.choice([a for a in acts if self.tq[s, a] == best]))
        else:
            a = int(self.rng.choice(acts))
        self.t_prev = (s, a)
        self.t_be += a - 1
        self.cap_recv, self.cap_neigh = [], []

    # ---------------- main loop -------------------------------------------------------------------
    def run(self):
        p = self.p
        for md in range(self.total_md):
            self.start_of_md(md)
            if self.backoff == "tatsa" and md % MD_PER_BI == 0:
                self.tatsa_update()                          # new BE broadcast in the beacon
            self._md_be, self._md_tx, self._md_coll = [], 0, 0
            for sfi in range(SF_PER_MD):
                cap_start = md * MD_U + sfi * SF_U + SLOT_U
                neigh = int(sum(1 for k in self.aper if not self.dyn_gts(k)))
                recv = self.run_cap(cap_start)
                if self.backoff == "tatsa":
                    self.cap_recv.append(recv)
                    self.cap_neigh.append(neigh)
                self.run_cfp(md, sfi)
            self.end_of_md(md)
            if md >= p["warmup_md"]:
                self.record_md()
        return self.results(), self.series

    def record_md(self):
        s = np.array(self._md_be)
        if self.backoff == "tatsa":
            be = float(self.t_be)
        elif self.backoff == "std":
            be = float(self.p["min_be"])
        else:
            be = float(s.mean()) if len(s) else float("nan")
        if len(s):
            x = 2.0 ** s
            jain = float(x.sum() ** 2 / (len(x) * (x ** 2).sum()))
        else:
            jain = float("nan")
        self.series["be"].append(be)
        self.series["jain"].append(jain)
        self.series["coll"].append(self._md_coll / self._md_tx if self._md_tx else float("nan"))

    def results(self):
        m = self.m
        win = self.p["measure_md"] * MD_S
        return dict(
            unused_gts=m["unused"],
            unused_periodic=m["unused_per"],
            dropped=m["drop"],
            delay_ms=1000 * m["delay"] / m["deliv"] if m["deliv"] else float("nan"),
            ptr=m["deliv"] / m["gen"] if m["gen"] else float("nan"),
            thr_kbps=m["deliv"] * PKT_BITS / win / 1000,
            requests=m["req"],
            tx_attempts=m["req_tx"],
            coll_rate=m["req_coll"] / m["req_tx"] if m["req_tx"] else float("nan"),
            coll_events=m["coll_events"],
            tx_eff=m["req"] / m["req_tx"] if m["req_tx"] else float("nan"),
            cafail=m["cafail"],
            generated=m["gen"],
        )


if __name__ == "__main__":
    import time
    for n in (100, 130):
        for alloc in ALLOC_SCHEMES:
            t0 = time.time()
            r, _ = Sim(n, 20, alloc=alloc, backoff="std", seed=1).run()
            print(n, alloc, f"{time.time() - t0:.1f}s",
                  {k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})
