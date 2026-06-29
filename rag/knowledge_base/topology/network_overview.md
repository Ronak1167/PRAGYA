# PRAGYA Network Topology Reference

## Overview
The PRAGYA simulation models a multi-site enterprise MPLS/SD-WAN network with three customer sites connected via a shared MPLS backbone.

## Sites and Roles

| Site | Node | BGP AS | Role | IP Range |
|---|---|---|---|---|
| Provider Core | P1 | 65000 | MPLS core router | 10.255.0.3 |
| Provider Edge 1 | PE1 | 65000 | VPN PE, serves Branch1 | 10.255.0.1 |
| Provider Edge 2 | PE2 | 65000 | VPN PE, serves Branch2 + DC | 10.255.0.2 |
| Branch Site 1 | CE-Branch1 | 65001 | Customer edge, Branch 1 | 10.10.1.0/24 |
| Branch Site 2 | CE-Branch2 | 65002 | Customer edge, Branch 2 | 10.10.2.0/24 |
| Datacenter | CE-DC | 65003 | Customer edge, Datacenter | 10.10.3.0/24 |

## VPN Segmentation

| VPN | VRF Name | Route Distinguisher | Sites |
|---|---|---|---|
| BRANCH-VPN | BRANCH-VPN | 65000:100 | Branch1, Branch2 |
| DC-VPN | DC-VPN | 65000:200 | Branch1, Branch2 → DC |

## Point-to-Point Links

| Link | Node A | Interface A | Node B | Interface B | Subnet |
|---|---|---|---|---|---|
| Backbone PE1-P1 | PE1 | eth1 | P1 | eth1 | 10.0.1.0/30 |
| Backbone PE2-P1 | PE2 | eth1 | P1 | eth2 | 10.0.2.0/30 |
| Access Branch1 | CE-Branch1 | eth1 | PE1 | eth2 | 10.1.1.0/30 |
| Access Branch2 | CE-Branch2 | eth1 | PE2 | eth2 | 10.1.2.0/30 |
| Access DC | CE-DC | eth1 | PE2 | eth3 | 10.1.3.0/30 |

## Critical Paths

- **Branch1 → DC**: CE-B1 → PE1 (eBGP) → P1 (OSPF/LDP) → PE2 (iBGP/VPNv4) → CE-DC (eBGP)
- **Branch2 → DC**: CE-B2 → PE2 (eBGP) → CE-DC (local, same PE)
- **Branch1 → Branch2**: CE-B1 → PE1 → P1 → PE2 → CE-B2 (full MPLS transit)

## Known Risk Points
- **PE1-P1 link**: Critical single path for all Branch1 traffic. Congestion here affects 50% of sites.
- **PE2-CE-DC link**: All DC-bound traffic passes through this single CE-PE link.
- **P1 core router**: Single point of failure for cross-site traffic.
