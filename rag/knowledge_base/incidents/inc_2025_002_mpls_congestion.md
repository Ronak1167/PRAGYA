# Incident Report: INC-2025-002 — MPLS Core Packet Loss (P1 Congestion)

**Date:** 2025-04-28  
**Duration:** 47 minutes  
**Severity:** P2 — Degraded service (packet loss 12–38%, not full outage)  
**Affected Path:** All VPN traffic transiting P1 core router  
**Root Cause:** Backbone link saturation; simultaneous branch backups + VoIP  

---

## Timeline

| Time (UTC) | Event |
|------------|-------|
| 02:00:00 | Scheduled nightly backup jobs start from CE-Branch1 and CE-Branch2 → DC |
| 02:03:15 | `tx_bytes_rate{node="p1", interface="eth1"}` peaks at 98% link utilization |
| 02:04:40 | PRAGYA risk score for `p1` crosses 0.75; fault type predicted: `congestion` |
| 02:05:00 | `ping_percent_packet_loss{url="ce-branch1-to-dc"}` rises to 12% |
| 02:07:30 | Loss peaks at 38%; VoIP sessions from Branch1 report MOS score < 2.0 |
| 02:11:00 | NOC operator acknowledges PRAGYA alert and queries copilot |
| 02:14:00 | Operator applies traffic shaping on CE-Branch1 backup job |
| 02:16:00 | Loss begins recovering |
| 02:47:00 | Full recovery; P1 utilization returns to < 40% |

## Root Cause Analysis

Two simultaneous backup jobs (each configured to use unlimited bandwidth) converged on the P1 core router at 02:00 UTC. Combined throughput exceeded the simulated 100 Mbps link capacity on both eth1 and eth2 of P1. With no QoS differentiation, VoIP UDP packets were indiscriminately dropped alongside TCP backup traffic.

**Key telemetry signals (detected by PRAGYA):**
- `tx_bytes_rate_roc{node="p1"}` showed +3.2 (320% rate of increase) over 3 minutes
- `tx_bytes_rate_mean{node="p1"}` crossed 8 MB/s (trending toward link capacity)
- `cpu_pct_mean{node="p1"}` elevated from 12% → 29% as P1 processed excess frames
- PRAGYA TTI estimate: 7 minutes to >50% packet loss (actual: 6.5 minutes — accurate)

## Corrective Actions Taken

1. Applied tc rate limiting to backup flows on CE-Branch1:
   ```bash
   docker exec clab-pragya-mpls-sdwan-ce-branch1 \
     tc qdisc add dev eth1 root tbf rate 20mbit burst 32kbit latency 400ms
   ```
2. CE-Branch2 backup rescheduled to 04:00 UTC (staggered)

## Preventive Measures Applied

1. Implemented **admission control**: backup jobs now run with explicit `iperf3 -b 20M` bandwidth limit
2. Added **DSCP marking** on CE nodes:
   - VoIP (UDP 5201): DSCP EF (46)
   - Backup (TCP): DSCP AF11 (10)
3. Added PE1/PE2 ingress policing for bulk traffic class

## Lessons Learned

- **Time-to-Impact accuracy**: PRAGYA predicted impact in 7 minutes; actual was 6.5 minutes (93% accurate)
- **No paging required**: NOC operator self-diagnosed and resolved using PRAGYA recommendations
- The `tx_bytes_rate_roc` feature was the strongest signal — highlighted as top SHAP feature
- Staggering backup windows by 2 hours would have completely prevented this incident
