/*
 * TaTSA - Traffic-aware and Transient Slot Allocation for IEEE 802.15.4 DSME
 *
 * Implements the two core mechanisms of TaTSA on top of openDSME:
 *  (1) temporary (transient) GTS allocation for aperiodic traffic that is
 *      autonomously deallocated by all nodes at the start of the next
 *      multi-superframe without any additional command exchange, and
 *  (2) a Q-learning-based backoff adaptation agent running at the PAN
 *      coordinator that selects the backoff exponent (BE) announced in the
 *      enhanced beacon of each beacon interval.
 *
 * This file is part of the EAAI revision simulation study and follows the
 * licensing of openDSME (3-clause BSD, see openDSME headers).
 */

#ifndef TATSA_H_
#define TATSA_H_

#include "../../helper/Integers.h"

namespace dsme {

class DSMELayer;

/*
 * Global run-time switch for the TaTSA protocol extensions. All nodes of a
 * simulation run share the same mode, so a process-wide flag is sufficient
 * and keeps the frame formats of legacy runs byte-identical to the standard.
 */
class TaTSASettings {
public:
    static bool enabled;

    /* serialization adds one octet to GTS management fields and the
     * enhanced beacon only when TaTSA is active */
    static uint8_t extraManagementOctets() {
        return enabled ? 1 : 0;
    }
};

/*
 * Q-learning-based backoff adaptation (manuscript Section 3.2).
 *
 * State  s_t : current BE value in [beMin, beMax]
 * Action a_t : {decrease, keep, increase} BE by one level
 * Reward r_t : normalized DSME-GTS-Request reception ratio over the CAPs of
 *              the last beacon interval (Eq. 8):
 *                r_t = 2/N_CAP * sum_i N_recv,i / min(maxRecvCAP, N_child,i) - 1
 *
 * The Q-table is updated once per beacon interval (Eq. 9) and the resulting
 * BE is broadcast in the enhanced beacon of the following beacon interval.
 */
class QLearningBEAgent {
public:
    explicit QLearningBEAgent(DSMELayer& dsme);

    void initialize(uint8_t beMin, uint8_t beMax, uint8_t initialBE, float alpha, float gamma, float epsilon0, float epsilonDecay, float epsilonMin,
                    uint8_t maxRecvCAP);

    /* called by GTSManager whenever a DSME GTS Request command is received
     * during the CAP (PAN coordinator only) */
    void recordRequestReceived();

    /* called at the start of each CFP (i.e. the end of each CAP);
     * numChildrenWithoutGTS is the number of associated transmitting
     * children that currently hold no GTS towards this coordinator */
    void endOfCAP(uint16_t numChildrenWithoutGTS);

    /* called at the very start of each beacon interval; performs the
     * Q-update for the elapsed beacon interval and epsilon-greedily selects
     * the BE for the upcoming one */
    void startOfBI();

    uint8_t getCurrentBE() const {
        return currentBE;
    }

    float getLastReward() const {
        return lastReward;
    }

    float getEpsilon() const {
        return epsilon;
    }

private:
    static constexpr uint8_t MAX_STATES = 9; /* BE 0..8 */
    static constexpr uint8_t NUM_ACTIONS = 3;

    uint8_t stateIndex(uint8_t be) const {
        return be - beMin;
    }

    uint8_t numStates() const {
        return beMax - beMin + 1;
    }

    float maxQ(uint8_t s) const;
    uint8_t selectAction(uint8_t s);
    uint8_t applyAction(uint8_t be, uint8_t action) const;

    DSMELayer& dsme;

    float qTable[MAX_STATES][NUM_ACTIONS];

    uint8_t beMin{1};
    uint8_t beMax{8};
    uint8_t currentBE{3};
    uint8_t previousBE{3};
    uint8_t lastAction{1};

    float alpha{0.3f};
    float gamma{0.9f};
    float epsilon{1.0f};
    float epsilonDecay{0.99f};
    float epsilonMin{0.05f};

    uint8_t maxRecvCAP{8};

    /* accumulators for the reward of the current beacon interval */
    uint16_t requestsThisCAP{0};
    float ratioSum{0.0f};
    uint16_t capCount{0};

    float lastReward{0.0f};
    bool firstBI{true};
};

} /* namespace dsme */

#endif /* TATSA_H_ */
