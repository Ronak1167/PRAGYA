#!/usr/bin/env bash
# ============================================================
# PRAGYA Traffic Generator (Simple Shell Version)
# ============================================================
# Lightweight alternative to traffic_controller.py
# Uses docker exec to start iperf3 flows inside CE containers.
#
# For full profile management and ping probes, use:
#   python3 traffic/traffic_controller.py --profile normal
#
# This script is a quick-start for testing the topology.
# ============================================================

set -euo pipefail

CLAB_PREFIX="${CLAB_PREFIX:-clab-pragya-mpls-sdwan}"

B1="${CLAB_PREFIX}-ce-branch1"
B2="${CLAB_PREFIX}-ce-branch2"
DC="${CLAB_PREFIX}-ce-dc"

DC_IP="10.10.3.1"
BRANCH2_IP="10.10.2.1"

echo "============================================================"
echo "PRAGYA Quick Traffic Generator"
echo "Use traffic_controller.py for production use."
echo "============================================================"

# ── Verify containers are running ─────────────────────────
for c in "$B1" "$B2" "$DC"; do
    if ! docker ps --format '{{.Names}}' | grep -q "^${c}$"; then
        echo "ERROR: Container not running: $c"
        echo "Run: sudo bash scripts/start_simulation.sh"
        exit 1
    fi
done

# ── Kill any existing iperf3 ───────────────────────────────
echo "→ Clearing any existing iperf3 sessions..."
docker exec "$DC" pkill iperf3 2>/dev/null || true
docker exec "$B2" pkill iperf3 2>/dev/null || true
docker exec "$B1" pkill iperf3 2>/dev/null || true
sleep 1

# ── Start iperf3 servers ───────────────────────────────────
echo "→ Starting iperf3 servers on DC and Branch2..."
docker exec -d "$DC" sh -c "iperf3 -s -p 5201 --daemon --logfile /tmp/iperf3_server.log"
docker exec -d "$B2" sh -c "iperf3 -s -p 5201 --daemon --logfile /tmp/iperf3_server.log"
sleep 2

# ── Verify servers are up ──────────────────────────────────
echo "→ Checking server connectivity..."
SERVER_OK=true
if ! docker exec "$B1" iperf3 -c "$DC_IP" -p 5201 --connect-timeout 2000 -t 0 --one-off &>/dev/null; then
    echo "  WARNING: DC server may not be ready. Waiting 5s..."
    sleep 5
fi

# ── Start traffic flows ────────────────────────────────────
echo ""
echo "→ Flow 1: Branch1 → DC  (TCP 50Mbps, ERP simulation)"
docker exec -d "$B1" sh -c \
    "iperf3 -c $DC_IP -p 5201 -b 50M -t 86400 -i 30 --logfile /tmp/flow_erp_b1_dc.log"

echo "→ Flow 2: Branch1 → Branch2 (UDP 2Mbps, VoIP simulation)"
docker exec -d "$B1" sh -c \
    "iperf3 -c $BRANCH2_IP -p 5201 -b 2M -u -t 86400 -i 30 --logfile /tmp/flow_voip_b1_b2.log"

echo "→ Flow 3: ICMP probes (Branch1 → DC, every 1s)"
docker exec -d "$B1" sh -c \
    "ping -i 1 $DC_IP >> /tmp/ping_b1_dc.log 2>&1"

echo ""
echo "============================================================"
echo "Traffic generation started."
echo "Check logs inside containers:"
echo "  docker exec $B1 tail -f /tmp/flow_erp_b1_dc.log"
echo "  docker exec $B1 tail -f /tmp/ping_b1_dc.log"
echo ""
echo "For full control: python3 traffic/traffic_controller.py --profile normal"
echo "============================================================"
