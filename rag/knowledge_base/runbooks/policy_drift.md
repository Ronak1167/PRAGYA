# Policy Drift / Bandwidth Throttling Runbook

**Category:** QoS & Traffic Engineering  
**Severity:** Medium  
**Applicable Nodes:** PE1, PE2, CE nodes  

---

## Symptoms
- Gradual reduction in throughput on specific VPN paths over hours/days
- `tx_bytes_rate` Prometheus metric trends downward while latency remains normal
- iperf3 throughput from CE-Branch to DC caps at an unexpectedly low value (e.g., 500 Kbps instead of 50 Mbps)
- `tc qdisc show` on a CE or PE node reveals an unintended rate-limiting qdisc
- VoIP quality degrades gradually without obvious packet loss events

## Probable Root Causes

1. **Leftover `tc` qdisc rules** — A fault injection scenario applied a bandwidth limit (`tc qdisc add tbf`) and was not properly cleared.
2. **Interface speed negotiation mismatch** — Container link operating at reduced speed.
3. **BGP route-map policy change** — A route-map with `set metric` or traffic engineering attributes was applied unintentionally.
4. **PE ingress policing** — A CIR/EIR policing rule exists on the PE VRF interface and is silently discarding excess traffic.
5. **OS-level traffic shaping** — The host applied a traffic shaper via `tc` on the Docker bridge interface.

## Diagnostic Steps

```bash
# Step 1: Check for tc qdiscs on CE uplink interfaces
docker exec clab-pragya-mpls-sdwan-ce-branch1 tc qdisc show dev eth1
docker exec clab-pragya-mpls-sdwan-pe1 tc qdisc show dev eth1

# Step 2: Check for tc qdiscs on P1 backbone interfaces
docker exec clab-pragya-mpls-sdwan-p1 tc qdisc show dev eth1
docker exec clab-pragya-mpls-sdwan-p1 tc qdisc show dev eth2

# Step 3: Measure actual throughput (should be >> 50 Mbps on healthy link)
docker exec clab-pragya-mpls-sdwan-ce-branch1 iperf3 -c 10.10.3.1 -t 15 -b 200M

# Step 4: Check for BGP route-maps on PE1
docker exec clab-pragya-mpls-sdwan-pe1 vtysh -c "show route-map"

# Step 5: Check PE-CE interface policy
docker exec clab-pragya-mpls-sdwan-pe1 vtysh -c "show interface eth1"

# Step 6: Verify Prometheus shows throughput degradation pattern
# Query: rate(net_bytes_sent{interface="eth1", node="pe1"}[2m])
```

## Remediation Actions

### Immediate
1. **Clear ALL tc qdiscs** on all simulated nodes (most common cause):
   ```bash
   for node in p1 pe1 pe2 ce-branch1 ce-branch2 ce-dc; do
     docker exec clab-pragya-mpls-sdwan-${node} tc qdisc del dev eth1 root 2>/dev/null || true
     docker exec clab-pragya-mpls-sdwan-${node} tc qdisc del dev eth2 root 2>/dev/null || true
   done
   ```
2. **Verify recovery** by re-running iperf3 after clearing:
   ```bash
   docker exec clab-pragya-mpls-sdwan-ce-branch1 iperf3 -c 10.10.3.1 -t 10
   ```

### Short-Term
3. **Check fault injector** for incomplete scenario runs:
   ```bash
   python3 simulation/fault_injector/run_scenario.py \
     --scenario fault_injector/scenarios/policy_drift.json \
     --dry-run
   ```
4. Ensure `run_scenario.py` always calls `inject_fault.sh clear` at scenario end.

### Long-Term
5. Add a **pre-flight check** in `start_simulation.sh` that clears all qdiscs before deployment.
6. Implement **throughput baseline monitoring** in Prometheus with an alerting rule:
   ```yaml
   alert: ThroughputDegradation
   expr: rate(net_bytes_sent{interface="eth1"}[5m]) < 1e6
   for: 2m
   ```

## Expected Recovery Time
- After `tc qdisc del`: immediate (< 5 seconds)
- After BGP route-map removal: 30–90 seconds for route re-advertisement

## Related Metrics
- `tx_bytes_rate_roc{node="pe1"}` — Rate-of-change of throughput (primary ML signal)
- `tx_bytes_rate_mean{node="pe1"}` — Rolling mean throughput
- `ping_average_response_ms` — Should stay stable if only throttling (no congestion loss)
