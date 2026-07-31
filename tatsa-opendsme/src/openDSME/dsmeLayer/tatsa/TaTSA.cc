/*
 * TaTSA - Traffic-aware and Transient Slot Allocation for IEEE 802.15.4 DSME
 *
 * Q-learning-based backoff adaptation agent (manuscript Section 3.2).
 */

#include "./TaTSA.h"

#include "../../interfaces/IDSMEPlatform.h"
#include "../DSMELayer.h"

namespace dsme {

bool TaTSASettings::enabled = false;

QLearningBEAgent::QLearningBEAgent(DSMELayer& dsme) : dsme(dsme) {
    for(uint8_t s = 0; s < MAX_STATES; s++) {
        for(uint8_t a = 0; a < NUM_ACTIONS; a++) {
            qTable[s][a] = 0.0f;
        }
    }
}

void QLearningBEAgent::initialize(uint8_t beMin, uint8_t beMax, uint8_t initialBE, float alpha, float gamma, float epsilon0, float epsilonDecay,
                                  float epsilonMin, uint8_t maxRecvCAP) {
    this->beMin = beMin;
    this->beMax = beMax;
    this->currentBE = initialBE;
    this->previousBE = initialBE;
    this->alpha = alpha;
    this->gamma = gamma;
    this->epsilon = epsilon0;
    this->epsilonDecay = epsilonDecay;
    this->epsilonMin = epsilonMin;
    this->maxRecvCAP = maxRecvCAP;
    this->lastAction = 1; /* keep */
    this->firstBI = true;
}

void QLearningBEAgent::recordRequestReceived() {
    requestsThisCAP++;
}

void QLearningBEAgent::endOfCAP(uint16_t numChildrenWithoutGTS) {
    if(numChildrenWithoutGTS > 0) {
        uint16_t expected = numChildrenWithoutGTS < maxRecvCAP ? numChildrenWithoutGTS : maxRecvCAP;
        float ratio = static_cast<float>(requestsThisCAP) / static_cast<float>(expected);
        if(ratio > 1.0f) {
            ratio = 1.0f;
        }
        ratioSum += ratio;
        capCount++;
    }
    requestsThisCAP = 0;
}

float QLearningBEAgent::maxQ(uint8_t s) const {
    float m = qTable[s][0];
    for(uint8_t a = 1; a < NUM_ACTIONS; a++) {
        if(qTable[s][a] > m) {
            m = qTable[s][a];
        }
    }
    return m;
}

uint8_t QLearningBEAgent::applyAction(uint8_t be, uint8_t action) const {
    int8_t next = static_cast<int8_t>(be) + (static_cast<int8_t>(action) - 1);
    if(next < static_cast<int8_t>(beMin)) {
        next = beMin;
    }
    if(next > static_cast<int8_t>(beMax)) {
        next = beMax;
    }
    return static_cast<uint8_t>(next);
}

uint8_t QLearningBEAgent::selectAction(uint8_t s) {
    float r = static_cast<float>(this->dsme.getPlatform().getRandom() % 10000) / 10000.0f;
    if(r < epsilon) {
        return this->dsme.getPlatform().getRandom() % NUM_ACTIONS;
    }

    uint8_t best = 0;
    for(uint8_t a = 1; a < NUM_ACTIONS; a++) {
        if(qTable[s][a] > qTable[s][best]) {
            best = a;
        }
    }
    return best;
}

void QLearningBEAgent::startOfBI() {
    /* reward of the elapsed beacon interval (Eq. 8); if no CAP carried any
     * pending GTS demand the channel was contention free and the chosen BE
     * is considered fully adequate */
    float reward;
    if(capCount > 0) {
        reward = 2.0f * (ratioSum / static_cast<float>(capCount)) - 1.0f;
    } else {
        reward = 1.0f;
    }
    ratioSum = 0.0f;
    capCount = 0;

    if(!firstBI) {
        /* Q(s,a) <- Q(s,a) + alpha * (r + gamma * max_a' Q(s',a') - Q(s,a))   (Eq. 9) */
        uint8_t s = stateIndex(previousBE);
        uint8_t sNext = stateIndex(currentBE);
        qTable[s][lastAction] += alpha * (reward + gamma * maxQ(sNext) - qTable[s][lastAction]);
        lastReward = reward;

        if(epsilon > epsilonMin) {
            epsilon *= epsilonDecay;
            if(epsilon < epsilonMin) {
                epsilon = epsilonMin;
            }
        }
    }
    firstBI = false;

    /* select the BE for the upcoming beacon interval */
    previousBE = currentBE;
    lastAction = selectAction(stateIndex(currentBE));
    currentBE = applyAction(currentBE, lastAction);

    this->dsme.getPlatform().signalTaTSAQState(currentBE, lastReward, epsilon);
}

} /* namespace dsme */
