/*
 * TaTSA - Traffic-aware and Transient Slot Allocation for IEEE 802.15.4 DSME
 *
 * Scheduling strategies for the EAAI revision simulation study.
 */

#include "./TaTSAScheduling.h"

#include "../../../dsme_platform.h"
#include "../../mac_services/dataStructures/IEEE802154MacAddress.h"
#include "../../mac_services/pib/MAC_PIB.h"
#include "../DSMEAdaptionLayer.h"

namespace dsme {

static uint8_t slotsForBacklog(uint16_t backlog, uint8_t packetsPerGTS, uint8_t maxSlots) {
    uint16_t needed = (backlog + packetsPerGTS - 1) / packetsPerGTS;
    if(needed > maxSlots) {
        needed = maxSlots;
    }
    return static_cast<uint8_t>(needed);
}

/*
 * Legacy DSME: the slot target follows the traffic demand, but the target is
 * never reduced by the scheduler itself. Idle GTSs are exclusively released
 * through the standard expiration procedure (5.1.10.5.3), which is handled
 * independently by the GTSManager once the idle counter of an allocated slot
 * exceeds macDSMEGTSExpirationTime.
 */
void LegacyScheduling::multisuperframeEvent() {
    for(GTSSchedulingData& data : this->txLinks) {
        uint8_t demand = slotsForBacklog(this->queueLevel, this->packetsPerGTS, this->maxSlots);
        uint16_t allocated = this->dsmeAdaptionLayer.getMAC_PIB().macDSMEACT.getNumAllocatedGTS(data.address, Direction::TX);

        int16_t target = demand;
        if(data.messagesInLastMultisuperframe > 0 && target < 1) {
            target = 1;
        }

        /* never request fewer slots than currently allocated; releasing idle
         * slots is left to the expiration mechanism of the standard */
        if(target < static_cast<int16_t>(allocated)) {
            target = allocated;
        }

        data.slotTarget = target;

        data.messagesInLastMultisuperframe = 0;
        data.messagesOutLastMultisuperframe = 0;
    }
}

GTSSchedulingDecision LegacyScheduling::getNextSchedulingAction(uint16_t address) {
    uint16_t numAllocatedSlots = this->dsmeAdaptionLayer.getMAC_PIB().macDSMEACT.getNumAllocatedGTS(address, Direction::TX);
    int16_t target = getSlotTarget(address);

    if(target > static_cast<int16_t>(numAllocatedSlots)) {
        uint8_t numSuperFramesPerMultiSuperframe = this->dsmeAdaptionLayer.getMAC_PIB().helper.getNumberSuperframesPerMultiSuperframe();
        uint8_t randomSuperframeID = this->dsmeAdaptionLayer.getRandom() % numSuperFramesPerMultiSuperframe;
        uint8_t numGTSlots = this->dsmeAdaptionLayer.getMAC_PIB().helper.getNumGTSlots(randomSuperframeID);
        uint8_t randomSlotID = this->dsmeAdaptionLayer.getRandom() % numGTSlots;

        return GTSSchedulingDecision{address, ManagementType::ALLOCATION, Direction::TX, 1, randomSuperframeID, randomSlotID, false};
    }

    /* no proactive deallocation in legacy DSME */
    return NO_SCHEDULING_ACTION;
}

/*
 * TaTSA: aperiodic nodes request transient GTSs sized to their current
 * backlog. The slots vanish automatically at the next multi-superframe
 * boundary, so the demand is re-evaluated from the queue every time.
 */
void TaTSAScheduling::registerAllocationResult(GTSStatus::GTS_Status status) {
    if(status == GTSStatus::DENIED || status == GTSStatus::NO_DATA || status == GTSStatus::NO_ACK ||
       status == GTSStatus::CHANNEL_ACCESS_FAILURE) {
        this->retryHoldoff = true;
    }
}

void TaTSAScheduling::multisuperframeEvent() {
    this->retryHoldoff = false;

    if(!this->aperiodic) {
        LegacyScheduling::multisuperframeEvent();
        return;
    }

    for(GTSSchedulingData& data : this->txLinks) {
        data.slotTarget = slotsForBacklog(this->queueLevel, this->packetsPerGTS, this->maxSlots);
        data.messagesInLastMultisuperframe = 0;
        data.messagesOutLastMultisuperframe = 0;
    }
}

GTSSchedulingDecision TaTSAScheduling::getNextSchedulingAction(uint16_t address) {
    if(this->retryHoldoff) {
        return NO_SCHEDULING_ACTION;
    }

    if(!this->aperiodic) {
        return LegacyScheduling::getNextSchedulingAction(address);
    }

    uint16_t numAllocatedSlots = this->dsmeAdaptionLayer.getMAC_PIB().macDSMEACT.getNumAllocatedGTS(address, Direction::TX);
    uint8_t demand = slotsForBacklog(this->queueLevel, this->packetsPerGTS, this->maxSlots);

    if(demand > numAllocatedSlots) {
        uint8_t numSuperFramesPerMultiSuperframe = this->dsmeAdaptionLayer.getMAC_PIB().helper.getNumberSuperframesPerMultiSuperframe();
        uint8_t randomSuperframeID = this->dsmeAdaptionLayer.getRandom() % numSuperFramesPerMultiSuperframe;
        uint8_t numGTSlots = this->dsmeAdaptionLayer.getMAC_PIB().helper.getNumGTSlots(randomSuperframeID);
        uint8_t randomSlotID = this->dsmeAdaptionLayer.getRandom() % numGTSlots;

        /* openDSME negotiates one slot per GTS handshake; residual demand is
         * served by follow-up requests at the next CFP start */
        return GTSSchedulingDecision{address, ManagementType::ALLOCATION, Direction::TX, 1, randomSuperframeID, randomSlotID, true};
    }

    /* transient GTSs are released autonomously at the multi-superframe
     * boundary - no deallocation handshake required */
    return NO_SCHEDULING_ACTION;
}

} /* namespace dsme */
