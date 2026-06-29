# Incident Report: INC-2025-001 — Branch1 to DC Outage (BGP Flap)

**Date:** 2025-03-12  
**Duration:** 22 minutes  
**Severity:** P1 — Complete service outage  
**Affected Path:** CE-Branch1 ↔ CE-DC (BRANCH-VPN)  
**Root Cause:** BGP hold-timer expiry on PE1 ↔ CE-Branch1 eBGP session  

---

## Timeline

| Time (UTC) | Event |
|------------|-------|
| 09:14:22 | PRAGYA risk score for `pe1` crosses 0.80 threshold |
| 09:14:52 | `bgp_established{node="pe1", peer="10.1.1.2"}` drops to 0 |
| 09:15:01 | VPN prefix `10.10.1.0/24` withdrawn from PE2 VRF table |
| 09:15:02 | `ping_percent_packet_loss{url="ce-branch1-to-dc"}` hits 100% |
| 09:16:30 | NOC operator opens PRAGYA copilot query: "Why is branch1 down?" |
| 09:17:10 | PRAGYA recommends `clear bgp 10.1.1.2 soft` on PE1 |
| 09:18:45 | BGP session re-established; VPN routes restored |
| 09:19:00 | Traffic restored; packet loss returns to 0% |
| 09:36:30 | Incident declared resolved |

## Root Cause Analysis

The PE1 ↔ CE-Branch1 eBGP session had default hold-timer of 90 seconds. A CPU spike on CE-Branch1 (caused by a simultaneous iperf3 high-throughput test) delayed BGP keepalive processing. After 3 consecutive keepalive misses (90s), PE1 declared the session dead and withdrew all BRANCH-VPN routes.

**Key telemetry signals (captured by PRAGYA before the event):**
- `cpu_pct_mean{node="ce-branch1"}` elevated from 18% → 67% over 8 minutes
- `latency_ms_roc{node="ce-branch1"}` showed +0.8 (80% latency increase rate)
- BGP keepalive failure predicted 6 minutes before actual session drop

## Corrective Actions Taken

1. Cleared BGP session: `vtysh -c "clear bgp 10.1.1.2 soft"` on PE1
2. Stopped competing iperf3 sessions on CE-Branch1
3. Increased BGP timers: `neighbor 10.1.1.2 timers 60 180` (keepalive 60s, hold 180s)

## Preventive Measures Applied

1. Added BFD for sub-second failure detection on PE-CE links
2. Added CPU monitoring alert in Prometheus (threshold: > 60% for 2 minutes)
3. PRAGYA prediction model now weights `cpu_pct_mean` more heavily for BGP flap prediction

## Lessons Learned

- PRAGYA detected the elevated CPU signal 6 minutes before impact — sufficient lead time for proactive action
- The NOC operator was able to use the PRAGYA copilot to identify the fix without escalating to network engineering
- VoIP traffic (UDP) was black-holed during the entire 22-minute outage; BFD would have reduced this to < 5 seconds
