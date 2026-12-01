//
//                  nascTime
//
// This file is part of a software released under the license included in file
// "LICENSE.txt". Please read LICENSE.txt and README files before using it.
//

package nasctime.simulations.frer;

import inet.common.scenario.ScenarioManager;
import inet.networklayer.configurator.ipv4.Ipv4NetworkConfigurator;
import inet.node.contract.IEthernetNetworkNode;
import inet.node.ethernet.Eth10G;
import inet.node.ethernet.Eth1G;
import inet.node.inet.Router;
import inet.node.inet.StandardHost;
import inet.node.tsn.TsnSwitch;
import nasctime.tt.PassThroughTt;
import simu5g.common.binder.Binder;
import simu5g.common.carrierAggregation.CarrierAggregation;
import simu5g.corenetwork.bearerConfigurator.BearerConfigurator;
import simu5g.corenetwork.coreControl.CoreControl;
import simu5g.nodes.NrUe;
import simu5g.nodes.Upf;
import simu5g.nodes.gNodeB;
import simu5g.world.radio.LteChannelControl;

//
// nascTime 2.0: a 5G-TSN bridge with two disjoint 5G transport paths, for IEEE 802.1CB frame replication and
// elimination (FRER). Replication in the NW-TT; one DS-TT per UE; elimination in an external TSN switch (sw) on the
// device side. Unmodified Simu5G 1.8.1: a session is anchored at the gateway UPF of the gNB the UE is attached to,
// so each path has its own UPF.
//
//                   +-- eth0 -- upf  -- gnb1 ~~ ue[0] -- DS-TT[0] -- eth0 --+
//   listener -- eth2  NW-TT                                              sw  eth2 -- talker
//                   +-- eth1 -- upf2 -- gnb2 ~~ ue[1] -- DS-TT[1] -- eth1 --+
//
// Path A: NW-TT eth0 - upf (N6) - gnb1 (N3) - ue[0] - DS-TT[0] - sw eth0.
// Path B: NW-TT eth1 - upf2 (N6) - gnb2 (N3, gnb2.gateway = "upf2") - ue[1] - DS-TT[1] - sw eth1.
// DS-TT[k] ports: eth0 = its UE, eth1 = the switch.
// The translators are nasctime.tt.PassThroughTt (INET TsnSwitch); the switch is an INET TsnSwitch. With
// hasStreamRedundancy they use INET's native stream identification, sequence numbering (R-TAG), splitting, encoding,
// decoding and merging.
// server and router serve IP sessions only (none here); they keep the core network as in the other nascTime networks.
//
network FrerBridge
{
    parameters:
        **.cellularNic.hasSdap = default(true);
        upf.hasEthernetBridge = default(true);
        upf2.hasEthernetBridge = default(true);
        gnb2.gateway = default("upf2");
        @display("bgb=1100,700");
    submodules:
        scenarioManager: ScenarioManager {
            @display("p=50,325;is=s");
        }
        channelControl: LteChannelControl {
            @display("p=50,25;is=s");
        }
        configurator: Ipv4NetworkConfigurator {
            @display("p=50,125;is=s");
        }
        binder: Binder {
            @display("p=50,175;is=s");
        }
        coreControl: CoreControl {
            @display("p=50,375;is=s");
        }
        bearerConfigurator: BearerConfigurator {
            @display("p=50,225;is=s");
        }
        carrierAggregation: CarrierAggregation {
            @display("p=50,275;is=s");
        }
        server: StandardHost {
            @display("p=212,60;i=device/server");
        }
        router: Router {
            @display("p=351,60;i=device/smallrouter");
        }
        listener: <default("StandardHost")> like IEthernetNetworkNode {
            @display("p=150,215;i=device/pc");
        }
        nwTt: PassThroughTt {
            @display("p=300,215");
        }
        upf: Upf {
            @display("p=500,160");
        }
        upf2: Upf {
            @display("p=500,270");
        }
        gnb1: gNodeB {
            @display("p=650,160;is=vl");
        }
        gnb2: gNodeB {
            @display("p=650,270;is=vl");
        }
        ue[2]: NrUe {
            @display("p=800,160,col,110");
        }
        dsTt[2]: PassThroughTt {
            @display("p=900,160,col,110");
        }
        sw: TsnSwitch {
            @display("p=1000,215");
        }
        talker: <default("StandardHost")> like IEthernetNetworkNode {
            @display("p=1000,350;i=device/device");
        }
    connections:
        server.pppg++ <--> Eth10G <--> router.pppg++;
        router.pppg++ <--> Eth10G <--> upf.dnPppg;
        router.pppg++ <--> Eth10G <--> upf2.dnPppg;
        upf.pppg++ <--> Eth10G <--> gnb1.ppp;
        upf2.pppg++ <--> Eth10G <--> gnb2.ppp;
        // NW-TT ports: eth0 = path A (upf N6), eth1 = path B (upf2 N6), eth2 = listener
        upf.dnEthg <--> Eth1G <--> nwTt.ethg++;
        upf2.dnEthg <--> Eth1G <--> nwTt.ethg++;
        nwTt.ethg++ <--> Eth1G <--> listener.ethg++;
        // one DS-TT per UE; switch ports: eth0 = path A (DS-TT[0]), eth1 = path B (DS-TT[1]), eth2 = talker
        for k=0..1 {
            ue[k].ethg++ <--> Eth1G <--> dsTt[k].ethg++;
            dsTt[k].ethg++ <--> Eth1G <--> sw.ethg++;
        }
        sw.ethg++ <--> Eth1G <--> talker.ethg++;
}
