//
// TaTSA evaluation network for the EAAI revision simulation study.
//
// A star-topology IEEE 802.15.4 DSME network: host[0] is the PAN coordinator
// and sink, host[1..] are periodic/aperiodic sensor nodes deployed in a
// 15 m x 15 m x 3 m industrial space (3-D placement, log-normal shadowing).
//

package inet_dsme.simulations;

import inet.networklayer.configurator.nexthop.NextHopNetworkConfigurator;
import inet.physicallayer.common.packetlevel.RadioMedium;

//
// 802.15.4 2.4 GHz narrowband radio medium with a log-normal shadowing
// path-loss model instead of the deterministic breakpoint model, so that
// connectivity exhibits the gradual gray-zone behavior of real industrial
// radio environments (no binary on/off transmission range).
//
module TaTSARadioMedium extends RadioMedium
{
    parameters:
        backgroundNoise.typename = default("IsotropicScalarBackgroundNoise");
        mediumLimitCache.centerFrequency = 2450 MHz;

        pathLoss.typename = default("LogNormalShadowing");
        pathLoss.alpha = default(2.4);   // indoor industrial path-loss exponent
        pathLoss.sigma = default(6.0);   // dB shadowing standard deviation

        // 802.15.4-2006 receiver noise assumptions (see
        // Ieee802154NarrowbandScalarRadioMedium)
        backgroundNoise.power = default(-100.44dBm);
        backgroundNoise.bandwidth = default(2.8 MHz);
}

network TaTSANet
{
    parameters:
        int numHosts; // host[0] is the PAN coordinator/sink

    submodules:
        host[numHosts]: IEEE802154ExampleHost {
            parameters:
                @display("r=,,#707070;p=250,58;is=vs");
        }

        radioMedium: TaTSARadioMedium {
            parameters:
                @display("p=60,50");
        }

        configurator: NextHopNetworkConfigurator {
        }
}
