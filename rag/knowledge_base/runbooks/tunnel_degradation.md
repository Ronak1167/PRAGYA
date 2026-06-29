# MPLS Tunnel / LDP Degradation Runbook

**Category:** MPLS Transport — Label Distribution Protocol  
**Severity:** Critical  
**Applicable Nodes:** P1 (Core), PE1, PE2  

---

## Symptoms
- Traffic blackholing with no ICMP response on VPN paths despite BGP sessions remaining `Established`
- FRR `show mpls table` shows missing label entries for one or more FECs
- LDP neighbor count on P1 drops from 2 to 1 or 0
- Packet capture shows IP traffic exiting unencapsulated (no MPLS labels) on backbone links
- `ping_percent_packet_loss` spikes to 100% while BGP metrics remain healthy

## Probable Root Causes

1. **MPLS kernel module unloaded** — `mpls_router` or `mpls_iptunnel` kernel module was removed from the host kernel, causing all MPLS forwarding to fail silently.
2. **LDP session tear-down** — A transient IGP route withdrawal broke the LDP IGP-sync mechanism, causing label mappings to be withdrawn before the IGP re-converged.
3. **Interface MPLS disabled** — The `mpls-te router-id` or per-interface `ip mpls` was inadvertently removed from an FRR config change.
4. **MTU mismatch** — MPLS label stack pushes frame beyond interface MTU; P1 drops oversized frames silently.
5. **LDP authentication failure** — An MD5 key rotation broke LDP session authentication.

## Diagnostic Steps

```bash
# Step 1: Verify MPLS kernel modules are loaded on the HOST
lsmod | grep mpls

# Step 2: Check LDP neighbor state on P1
docker exec clab-pragya-mpls-sdwan-p1 vtysh -c "show mpls ldp neighbor"

# Step 3: Check LDP binding table for loopback FECs
docker exec clab-pragya-mpls-sdwan-p1 vtysh -c "show mpls ldp binding"

# Step 4: Check MPLS forwarding table (should have entries for all loopbacks)
docker exec clab-pragya-mpls-sdwan-p1 vtysh -c "show mpls table"

# Step 5: Check whether MPLS is enabled on backbone interfaces
docker exec clab-pragya-mpls-sdwan-p1 ip link show eth1
docker exec clab-pragya-mpls-sdwan-p1 ip link show eth2

# Step 6: Trace the path with MPLS
docker exec clab-pragya-mpls-sdwan-ce-branch1 traceroute -n 10.10.3.1
```

## Remediation Actions

### Immediate
1. **Reload MPLS kernel modules** on the container host:
   ```bash
   sudo modprobe mpls_router
   sudo modprobe mpls_iptunnel
   sudo sysctl -w net.mpls.platform_labels=100000
   ```
2. **Restart LDP on P1** to re-establish neighbor sessions:
   ```bash
   docker exec clab-pragya-mpls-sdwan-p1 vtysh -c "clear mpls ldp neighbor *"
   ```
3. **Restart the entire lab** if modules were reloaded (containers need to re-bind network namespaces):
   ```bash
   sudo bash simulation/scripts/stop_simulation.sh
   sudo bash simulation/scripts/start_simulation.sh
   ```

### Short-Term
4. **Verify per-interface MPLS** is enabled in FRR config:
   ```
   interface eth1
     mpls bgp forwarding
   ```
5. **Check MTU** on P1 backbone interfaces is ≥ 1504 bytes (4-byte MPLS header + 1500 IP):
   ```bash
   docker exec clab-pragya-mpls-sdwan-p1 ip link set eth1 mtu 9000
   ```

### Long-Term
6. Add MPLS module persistence to `/etc/modules-load.d/mpls.conf`.
7. Configure **LDP IGP-sync hold-down** timers in FRR (`ldp igp-sync holddown 10`).

## Expected Recovery Time
- After module reload + lab restart: 2–4 minutes total
- After `clear mpls ldp neighbor`: 30–60 seconds for full re-convergence

## Related Metrics
- `bgp_established{node="pe1"}` — Should remain 1 even during MPLS failure
- `ping_percent_packet_loss{url="ce-branch1-to-dc"}` — Primary failure signal
- `ospf_established{node="p1"}` — Must be 8 (Full) for LDP to function
