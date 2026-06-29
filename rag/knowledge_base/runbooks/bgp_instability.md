# BGP Instability Runbook

**Category:** Routing Protocols — BGP  
**Severity:** High  
**Applicable Nodes:** PE1, PE2, CE-Branch1, CE-Branch2, CE-DC  

---

## Symptoms
- BGP neighbor transitions to `Idle` or `Active` state
- Route withdrawal notifications in syslog: `%BGP-3-NOTIFICATION`
- Traffic blackholing on VPN prefixes behind the affected PE
- Increased ICMP latency or packet loss to remote sites
- BGP UPDATE message count spikes in telemetry

## Probable Root Causes

1. **Link flap on CE-PE access link** — Physical or logical instability on the access circuit causes the eBGP session to drop, triggering route withdrawal.
2. **BGP hold-timer expiry** — Keepalive messages are not reaching the neighbor in time, often caused by high CPU utilization or control-plane congestion on the router.
3. **Route dampening** — Repeated BGP session resets cause the prefix to be dampened, preventing reconvergence.
4. **Route reflector failure** — If PE1/PE2 uses a route reflector for iBGP, its failure will cause all reflected prefixes to be withdrawn.
5. **Authentication mismatch** — MD5 key rotation or clock skew can silently break BGP authentication.

## Diagnostic Steps

```bash
# Step 1: Check BGP neighbor state on PE
vtysh -c "show bgp summary"

# Step 2: Check last BGP notification received
vtysh -c "show bgp neighbor 10.1.2.2 | grep Notification"

# Step 3: Check BGP update history
vtysh -c "show bgp neighbor 10.1.2.2 | grep 'BGP table version'"

# Step 4: Check if route is dampened
vtysh -c "show bgp dampening dampened-paths"

# Step 5: Verify physical layer
ip link show eth2

# Step 6: Check CPU (high CPU → keepalive drops)
top -bn1 | grep "Cpu(s)"
```

## Remediation Actions

### Immediate
1. **Clear the BGP session** to force reconvergence:
   ```bash
   vtysh -c "clear bgp 10.1.2.2 soft"
   ```
2. **Undamp the affected prefix** if route dampening is active:
   ```bash
   vtysh -c "clear bgp dampening"
   ```

### Short-Term
3. **Increase BGP timers** to tolerate transient delays:
   ```
   neighbor 10.1.2.2 timers 60 180
   ```
4. **Enable BGP BFD** for faster failure detection with sub-second granularity.

### Long-Term
5. Implement **BGP route flap dampening tuning** with half-life = 15 minutes.
6. Investigate CE-PE physical circuit quality with optical power measurements.
7. Consider **BGP PIC (Prefix Independent Convergence)** for faster failover.

## Expected Recovery Time
- Session reconvergence: 30–90 seconds after root cause removal
- Full route propagation: 1–3 minutes
