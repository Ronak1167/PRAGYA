# PRAGYA — Phase 1: Network Simulation Layer

**Status**: ✅ Complete  
**Purpose**: Virtual MPLS/SD-WAN network for telemetry generation and ML training data

---

## What This Is

Phase 1 creates a fully virtual 6-node MPLS/SD-WAN network using:
- **Containerlab** — orchestrates Docker-based network nodes
- **FRRouting (FRR v9.1)** — production-grade routing protocol daemon
- **OSPF** — provider underlay, area 0
- **LDP** — MPLS label distribution
- **BGP L3VPN (VPNv4)** — customer traffic separation via VRFs
- **iperf3 + ping** — realistic traffic generation

This simulated network is the **source of all telemetry** used in subsequent phases.

---

## Network Topology

```
                          AS 65000 — Provider Core
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  CE-Branch1     PE1          P1          PE2     CE-Branch2 │
│  (AS 65001) ─── (AS 65000) ─── (AS 65000) ─── (AS 65002) │
│  10.10.1.0/24    lo:.1        lo:.3        lo:.2  10.10.2.0/24 │
│                                            │                │
│                                           CE-DC             │
│                                         (AS 65003)          │
│                                         10.10.3.0/24        │
└─────────────────────────────────────────────────────────────┘

Traffic-gen (netshoot) attached to CE-Branch1 LAN (10.10.1.x/24)
```

### IP Address Plan

| Link | Subnet | Node A | Node B |
|------|--------|--------|--------|
| PE1 ↔ P1 | 10.0.1.0/30 | PE1 = .1 | P1 = .2 |
| PE2 ↔ P1 | 10.0.2.0/30 | PE2 = .1 | P1 = .2 |
| PE1 ↔ CE-Branch1 | 10.1.1.0/30 | PE1 = .1 | CE = .2 |
| PE2 ↔ CE-Branch2 | 10.1.2.0/30 | PE2 = .1 | CE = .2 |
| PE2 ↔ CE-DC | 10.1.3.0/30 | PE2 = .1 | CE = .2 |

| Router | Loopback | BGP AS | Role |
|--------|----------|--------|------|
| P1 | 10.255.0.3/32 | 65000 | Provider core (MPLS transit) |
| PE1 | 10.255.0.1/32 | 65000 | Provider edge (VPNv4 speaker) |
| PE2 | 10.255.0.2/32 | 65000 | Provider edge (VPNv4 speaker) |
| CE-Branch1 | 10.10.1.1/32 | 65001 | Customer edge, Branch 1 |
| CE-Branch2 | 10.10.2.1/32 | 65002 | Customer edge, Branch 2 |
| CE-DC | 10.10.3.1/32 | 65003 | Customer edge, Datacenter |

### VRF Route Targets

| VRF | RD | RT Export | RT Import | Effect |
|-----|----|-----------|-----------|--------|
| BRANCH-VPN | 65000:100 | 65000:100 | 65000:100 | Branch1 ↔ Branch2 communication |
| DC-VPN | 65000:200 | 65000:200 | 65000:100, 65000:200 | DC reaches all branches |

---

## Prerequisites

### 1. Environment

Containerlab **requires a Linux kernel**. On Windows, use **WSL2**:
- Install WSL2: `wsl --install`
- Install Docker Desktop with WSL2 backend
- All commands below run **inside WSL2 terminal** (not PowerShell)

### 2. Install Containerlab (once, before air-gap)

```bash
curl -sL https://containerlab.dev/setup | sudo -E bash -s all
```

Verify: `clab version`

### 3. MPLS Kernel Modules

FRR LDP requires Linux kernel MPLS support:

```bash
sudo modprobe mpls_router
sudo modprobe mpls_iptunnel
sudo sysctl -w net.mpls.platform_labels=100000
```

To make persistent across reboots:
```bash
echo "mpls_router" | sudo tee -a /etc/modules-load.d/mpls.conf
echo "mpls_iptunnel" | sudo tee -a /etc/modules-load.d/mpls.conf
```

> **WSL2 Note**: If `modprobe mpls_router` fails, your WSL2 kernel may not include MPLS support. The simulation will still run and BGP/OSPF will work, but LDP label distribution will be disabled.

### 4. Pre-pull Container Images (before air-gap)

```bash
# From project root or simulation/ directory:
bash simulation/scripts/pull_images.sh

# To pull all phases and save tarballs for offline transfer:
bash simulation/scripts/pull_images.sh --save --full
```

---

## Startup

### Quick Start

```bash
cd /path/to/PRAGYA/simulation
sudo bash scripts/start_simulation.sh
```

This will:
1. Check prerequisites
2. Load MPLS kernel modules
3. Deploy Containerlab topology
4. Wait 45s for routing convergence
5. Run all health checks
6. Start traffic generation

### Manual Start (step-by-step)

```bash
cd simulation/

# Deploy topology
sudo clab deploy -t topology.clab.yml

# Wait for convergence (45-60 seconds)
sleep 60

# Verify
bash scripts/verify_topology.sh

# Start traffic
python3 traffic/traffic_controller.py --profile normal &
```

---

## Verification

```bash
# Full verification (from simulation/ directory)
bash scripts/verify_topology.sh

# Quick check (skip ping tests)
bash scripts/verify_topology.sh --quick
```

Expected output when healthy:
```
[PASS] Container running: p1
[PASS] Container running: pe1
...
[PASS] P1 OSPF: 2 neighbor(s) in FULL state
[PASS] PE1 iBGP → PE2 (10.255.0.2): Established
[PASS] PE1 VRF eBGP → CE-Branch1: Established
[PASS] P1 LDP: 2 neighbor(s) OPERATIONAL
[PASS] CE-Branch1 → CE-DC (10.10.3.1): REACHABLE
[PASS] CE-Branch1 → CE-Branch2 (10.10.2.1): REACHABLE
✓ TOPOLOGY HEALTHY — Ready for Phase 2 (Telemetry)
```

### Manual Verification Commands

```bash
# Check OSPF adjacencies on P1
docker exec clab-pragya-mpls-sdwan-p1 vtysh -c "show ip ospf neighbor"

# Check BGP sessions on PE1
docker exec clab-pragya-mpls-sdwan-pe1 vtysh -c "show bgp summary"

# Check BGP VPN routes on PE1
docker exec clab-pragya-mpls-sdwan-pe1 vtysh -c "show bgp vrf BRANCH-VPN ipv4 unicast"

# Check LDP labels on P1
docker exec clab-pragya-mpls-sdwan-p1 vtysh -c "show mpls ldp neighbor"
docker exec clab-pragya-mpls-sdwan-p1 vtysh -c "show mpls table"

# End-to-end ping (Branch1 → DC)
docker exec clab-pragya-mpls-sdwan-ce-branch1 ping -c 5 10.10.3.1

# VPN routing table on PE1
docker exec clab-pragya-mpls-sdwan-pe1 vtysh -c "show ip route vrf BRANCH-VPN"
```

---

## Traffic Generation

### Python Controller (recommended)

```bash
# Normal enterprise traffic
python3 traffic/traffic_controller.py --profile normal

# Burst traffic (simulates backup jobs)
python3 traffic/traffic_controller.py --profile burst --duration 300

# VoIP-heavy (latency-sensitive)
python3 traffic/traffic_controller.py --profile voip

# Cycle through all profiles (generates diverse training data)
python3 traffic/traffic_controller.py --cycle --duration 7200
```

### Quick Shell Script

```bash
bash traffic/generate_traffic.sh
```

---

## Fault Injection

### Single Fault Injection

```bash
# Add 80ms delay + 15ms jitter on PE1 backbone link
bash fault_injector/inject_fault.sh pe1 eth1 add-delay 80 15

# Add 5% packet loss on P1-PE2 backbone
bash fault_injector/inject_fault.sh p1 eth2 add-loss 5

# Shut down BGP session (Branch2 ↔ PE2)
bash fault_injector/inject_fault.sh pe2 10.1.2.2 bgp-shutdown

# Throttle bandwidth to 500kbps on DC link
bash fault_injector/inject_fault.sh pe2 eth3 add-limit 500

# Clear all faults on a link
bash fault_injector/inject_fault.sh pe1 eth1 clear
```

### Run a Scenario (with ground-truth labeling)

```bash
# Dry run to validate scenario
python3 fault_injector/run_scenario.py \
    --scenario fault_injector/scenarios/congestion.json \
    --dry-run

# Run with PostgreSQL labeling
python3 fault_injector/run_scenario.py \
    --scenario fault_injector/scenarios/bgp_flap.json \
    --label-db postgresql://pragya:pragya_secret@localhost:5432/pragya
```

### Collect ALL Training Data

```bash
# Run all 4 scenarios (~45 min total)
bash scripts/run_all_scenarios.sh

# Verify labels were written
psql -U pragya -d pragya -c "SELECT scenario_name, fault_type, severity, start_ts FROM fault_labels ORDER BY start_ts;"
```

---

## Fault Scenarios

| Scenario | Duration | What It Simulates | ML Signal |
|----------|----------|-------------------|-----------|
| `congestion.json` | ~6 min | Gradual backbone delay → packet loss | Latency + loss ramp-up |
| `bgp_flap.json` | ~5 min | BGP session cycling → route flap | BGP state changes |
| `mpls_failure.json` | ~6 min | MPLS underlay corruption → link down | Label drops + reroute |
| `policy_drift.json` | ~6 min | Bandwidth throttle on DC link | Throughput degradation |

---

## Stopping

```bash
# Stop everything
sudo bash scripts/stop_simulation.sh

# Stop but keep lab data
sudo bash scripts/stop_simulation.sh --keep-data
```

---

## Troubleshooting

### BGP sessions won't establish

1. Check OSPF is FULL between PE routers first:
   ```bash
   docker exec clab-pragya-mpls-sdwan-pe1 vtysh -c "show ip ospf neighbor"
   ```
2. Loopbacks must be reachable (iBGP uses loopback as next-hop):
   ```bash
   docker exec clab-pragya-mpls-sdwan-pe1 ping -c 3 10.255.0.2
   ```
3. Give it time — OSPF convergence takes 20-30s after deploy.

### CE cannot reach remote CE (VPN)

1. Verify PE-CE BGP is up:
   ```bash
   docker exec clab-pragya-mpls-sdwan-pe1 vtysh -c "show bgp vrf BRANCH-VPN summary"
   ```
2. Check VPN routes are in PE's VRF table:
   ```bash
   docker exec clab-pragya-mpls-sdwan-pe1 vtysh -c "show ip route vrf BRANCH-VPN"
   ```
3. CE must advertise its LAN prefix (check it has a `network` statement in BGP).

### MPLS labels not distributing (LDP)

1. Verify mpls_router module is loaded: `lsmod | grep mpls`
2. Check MPLS is enabled on interfaces: `docker exec clab-pragya-mpls-sdwan-p1 ip link | grep mpls`
3. LDP requires OSPF to converge first (IGP sync is enabled).

### Containerlab deploy fails

```bash
# Check for leftover containers
docker ps -a | grep clab

# Force cleanup
sudo clab destroy -t topology.clab.yml --cleanup

# Check clab logs
sudo clab deploy -t topology.clab.yml --debug
```

---

## Directory Structure

```
simulation/
├── topology.clab.yml              # Containerlab topology definition
├── configs/
│   ├── p1/                        # P1 (Core) FRR config
│   │   ├── frr.conf               # OSPF + LDP
│   │   ├── daemons                # FRR daemon selection
│   │   └── vtysh.conf             # vtysh integration
│   ├── pe1/                       # PE1 FRR config
│   │   ├── frr.conf               # OSPF + BGP VPNv4 + LDP
│   │   ├── daemons
│   │   └── vtysh.conf
│   ├── pe2/                       # PE2 (two VRFs: BRANCH-VPN, DC-VPN)
│   ├── ce-branch1/                # Branch 1 CE (BGP AS 65001)
│   ├── ce-branch2/                # Branch 2 CE (BGP AS 65002)
│   └── ce-dc/                     # Datacenter CE (BGP AS 65003)
├── fault_injector/
│   ├── inject_fault.sh            # Single fault injection tool
│   ├── run_scenario.py            # Multi-step scenario orchestrator
│   └── scenarios/
│       ├── congestion.json        # Progressive latency buildup
│       ├── bgp_flap.json          # BGP session cycling
│       ├── mpls_failure.json      # MPLS underlay degradation
│       └── policy_drift.json      # Bandwidth throttling
├── traffic/
│   ├── traffic_controller.py      # Full Python traffic orchestrator
│   ├── traffic_profiles.json      # Profile definitions
│   └── generate_traffic.sh        # Quick-start shell version
└── scripts/
    ├── pull_images.sh             # Pre-pull images before air-gap
    ├── start_simulation.sh        # One-command startup
    ├── stop_simulation.sh         # One-command teardown
    ├── verify_topology.sh         # Health check (6 layers)
    └── run_all_scenarios.sh       # ML training data collection
```

---

## Next Phase

Once Phase 1 is verified healthy, proceed to **Phase 2: Telemetry Pipeline**:
- Deploy Prometheus + Telegraf (in Docker Compose)
- Configure SNMP/EXEC exporters to scrape FRR metrics
- Configure PostgreSQL schema for time-series alert storage
- Collect 30+ minutes of labeled baseline data

See `telemetry/README_PHASE2.md` *(to be created in Phase 2)*.
