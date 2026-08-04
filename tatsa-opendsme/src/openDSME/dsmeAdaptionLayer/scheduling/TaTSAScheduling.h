/*
 * TaTSA - Traffic-aware and Transient Slot Allocation for IEEE 802.15.4 DSME
 *
 * Scheduling strategies for the EAAI revision simulation study:
 *
 *  - LegacyScheduling: models the legacy DSME GTS handling of the standard.
 *    GTSs are allocated on demand and released exclusively through the
 *    standard expiration mechanism (idle counter exceeding
 *    macDSMEGTSExpirationTime), i.e. the scheduler itself never issues
 *    proactive deallocations.
 *
 *  - TaTSAScheduling: extends the legacy behavior. Nodes classified as
 *    aperiodic request *transient* GTSs that every node releases
 *    autonomously at the start of the next multi-superframe, so no
 *    deallocation handshake is ever needed. Periodic nodes keep the
 *    persistent legacy allocation behavior.
 *
 * This file follows the licensing of openDSME (3-clause BSD).
 */

#ifndef TATSASCHEDULING_H_
#define TATSASCHEDULING_H_

#include "./GTSScheduling.h"

namespace dsme {

class DSMEAdaptionLayer;

class LegacyScheduling : public GTSSchedulingImpl<GTSSchedulingData, GTSRxData> {
public:
    LegacyScheduling(DSMEAdaptionLayer& dsmeAdaptionLayer) : GTSSchedulingImpl(dsmeAdaptionLayer) {
    }

    virtual void multisuperframeEvent() override;
    virtual GTSSchedulingDecision getNextSchedulingAction(uint16_t address) override;

    void setPacketsPerGTS(uint8_t packets) {
        this->packetsPerGTS = packets > 0 ? packets : 1;
    }

    void setMaxSlots(uint8_t slots) {
        this->maxSlots = slots;
    }

protected:
    uint8_t packetsPerGTS{2};
    uint8_t maxSlots{7};
};

class TaTSAScheduling : public LegacyScheduling {
public:
    TaTSAScheduling(DSMEAdaptionLayer& dsmeAdaptionLayer) : LegacyScheduling(dsmeAdaptionLayer) {
    }

    virtual void multisuperframeEvent() override;
    virtual GTSSchedulingDecision getNextSchedulingAction(uint16_t address) override;
    virtual void registerAllocationResult(GTSStatus::GTS_Status status) override;

    void setAperiodic(bool aperiodic) {
        this->aperiodic = aperiodic;
    }

private:
    bool aperiodic{false};

    /* transient slots are only released at multi-superframe boundaries, so
     * after a failed negotiation further attempts within the same
     * multi-superframe cannot succeed - gate them until the next boundary */
    bool retryHoldoff{false};
};

} /* namespace dsme */

#endif /* TATSASCHEDULING_H_ */
