# MPLS Congestion & Packet Loss Runbook

**Category:** MPLS Transport — Congestion  
**Severity:** High  
**Applicable Nodes:** P1 (Core), PE1, PE2  

---

## Symptoms
- Sustained packet loss > 1% on backbone interfaces (`eth1`, `eth2`)
- ICMP latency spikes > 50 ms on provider core links
- iperf3 throughput drops below 60% of baseline
- FRR interface stats show increasing output queue drops (`show interface`)
- BGP prefixes remain established but VPN traffic is degraded

## Probable Root Causes

1. **Backbone link saturation** — Traffic volume exceeds link capacity (e.g., month-end backup surge from CE nodes).
2. **QoS misconfiguration** — No differentiated service marking on VPN traffic; all frames are treated equally causing VoIP degradation during bulk transfers.
3. **ECMP imbalance** — All traffic is hashing to a single P1→PE path instead of load-balancing across both available links.
4. **Traffic-gen misconfiguration** — A runaway `iperf3` session is filling the link at line-rate.
5. **MPLS label stack overhead** — With multiple VRF labels, effective MTU is reduced; undetected fragmentation causes retransmissions.

## Diagnostic Steps

```bash
# Step 1: Check interface error/drop counters on P1 (core router)
docker exec clab-pragya-mpls-sdwan-p1 vtysh -c "show interface"

# Step 2: Check current traffic rates on PE1 backbone link
docker exec clab-pragya-mpls-sdwan-pe1 vtysh -c "show interface eth1"

# Step 3: Check MPLS label forwarding table utilization
docker exec clab-pragya-mpls-sdwan-p1 vtysh -c "show mpls table"

# Step 4: Measure active loss from CE-Branch1 to DC
docker exec clab-pragya-mpls-sdwan-ce-branch1 ping -c 20 -i 0.2 10.10.3.1 | tail -3

# Step 5: Check iperf3 throughput baseline
docker exec clab-pragya-mpls-sdwan-ce-branch1 iperf3 -c 10.10.3.1 -t 10 -i 2

# Step 6: Verify ECMP paths exist on P1
docker exec clab-pragya-mpls-sdwan-p1 vtysh -c "show ip route 10.255.0.1"
```

## Remediation Actions

### Immediate
1. **Kill runaway iperf3 sessions** that are saturating the backbone:
   ```bash
   docker exec clab-pragya-mpls-sdwan-ce-branch1 pkill iperf3
   docker exec clab-pragya-mpls-sdwan-ce-branch2 pkill iperf3
   ```
2. **Switch traffic profile to degraded** to reduce offered load:
   ```bash
   python3 simulation/traffic/traffic_controller.py --profile degraded --duration 300
   ```

### Short-Term
3. **Apply tc bandwidth limiting** on CE uplinks to enforce rate contracts:
   ```bash
   docker exec clab-pragya-mpls-sdwan-ce-branch1 \
     tc qdisc add dev eth1 root tbf rate 50mbit burst 32kbit latency 400ms
   ```
4. **Verify ECMP hashing** is distributing flows across both P1 paths.

### Long-Term
5. Implement **traffic policing** at PE ingress for each VRF (rate-limit burst traffic).
6. Add **QoS DSCP marking** on CE nodes to prioritize VoIP (EF) over bulk data (AF11).
7. Increase simulation link capacity in `topology.clab.yml` if simulation limits are hit.

## Expected Recovery Time
- After traffic reduction: < 30 seconds for queue drain and loss recovery
- After ECMP rebalance: 1–2 minutes for hash reconvergence

## Related Metrics
- `net_bytes_sent{interface="eth1", node="p1"}` — P1 backbone throughput
- `ping_percent_packet_loss{url="ce-branch1-to-dc"}` — End-to-end loss
- `ping_average_response_ms{url="ce-branch1-to-dc"}` — Round-trip latency
