#!/usr/bin/env bash
# ============================================================
# PRAGYA Fault Injector
# Usage: ./inject_fault.sh <node> <interface> <action> [params]
#
# Actions:
#   add-delay   <node> <iface> <delay_ms> [jitter_ms]
#   add-loss    <node> <iface> <loss_pct>
#   add-corrupt <node> <iface> <corrupt_pct>
#   add-limit   <node> <iface> <rate_kbps>
#   clear       <node> <iface>
#
# Examples:
#   ./inject_fault.sh pe1 eth1 add-delay 80 20
#   ./inject_fault.sh pe1 eth1 add-loss 5
#   ./inject_fault.sh pe1 eth1 clear
# ============================================================

set -euo pipefail

NODE=${1:-""}
IFACE=${2:-""}
ACTION=${3:-""}

if [[ -z "$NODE" || -z "$IFACE" || -z "$ACTION" ]]; then
    echo "Usage: $0 <node> <interface> <action> [params...]"
    exit 1
fi

# Get the container name as containerlab creates it
CONTAINER="clab-pragya-mpls-sdwan-${NODE}"

echo "[PRAGYA Fault Injector] Node=${NODE} | Interface=${IFACE} | Action=${ACTION}"

case "$ACTION" in
    add-delay)
        DELAY=${4:-50}
        JITTER=${5:-10}
        echo "→ Adding ${DELAY}ms delay (±${JITTER}ms jitter) on ${NODE}:${IFACE}"
        docker exec "$CONTAINER" tc qdisc del dev "$IFACE" root 2>/dev/null || true
        docker exec "$CONTAINER" tc qdisc add dev "$IFACE" root netem \
            delay "${DELAY}ms" "${JITTER}ms" distribution normal
        ;;

    add-loss)
        LOSS=${4:-2}
        echo "→ Adding ${LOSS}% packet loss on ${NODE}:${IFACE}"
        docker exec "$CONTAINER" tc qdisc del dev "$IFACE" root 2>/dev/null || true
        docker exec "$CONTAINER" tc qdisc add dev "$IFACE" root netem \
            loss "${LOSS}%"
        ;;

    add-corrupt)
        CORRUPT=${4:-1}
        echo "→ Adding ${CORRUPT}% packet corruption on ${NODE}:${IFACE}"
        docker exec "$CONTAINER" tc qdisc del dev "$IFACE" root 2>/dev/null || true
        docker exec "$CONTAINER" tc qdisc add dev "$IFACE" root netem \
            corrupt "${CORRUPT}%"
        ;;

    add-limit)
        RATE=${4:-1000}
        echo "→ Limiting bandwidth to ${RATE}kbps on ${NODE}:${IFACE}"
        docker exec "$CONTAINER" tc qdisc del dev "$IFACE" root 2>/dev/null || true
        docker exec "$CONTAINER" tc qdisc add dev "$IFACE" root tbf \
            rate "${RATE}kbit" burst 32kbit latency 400ms
        ;;

    bgp-shutdown)
        echo "→ Shutting down BGP on ${NODE}"
        docker exec "$CONTAINER" vtysh -c "configure terminal" \
            -c "router bgp" -c "neighbor ${IFACE} shutdown"
        ;;

    bgp-restore)
        echo "→ Restoring BGP neighbor ${IFACE} on ${NODE}"
        docker exec "$CONTAINER" vtysh -c "configure terminal" \
            -c "router bgp" -c "no neighbor ${IFACE} shutdown"
        ;;

    interface-down)
        echo "→ Bringing down interface ${IFACE} on ${NODE}"
        docker exec "$CONTAINER" ip link set "$IFACE" down
        ;;

    interface-up)
        echo "→ Bringing up interface ${IFACE} on ${NODE}"
        docker exec "$CONTAINER" ip link set "$IFACE" up
        ;;

    clear)
        echo "→ Clearing all tc rules on ${NODE}:${IFACE}"
        docker exec "$CONTAINER" tc qdisc del dev "$IFACE" root 2>/dev/null || echo "No rules to clear"
        ;;

    *)
        echo "ERROR: Unknown action '${ACTION}'"
        exit 1
        ;;
esac

echo "[PRAGYA] ✓ Fault injection applied at $(date -u +"%Y-%m-%dT%H:%M:%SZ")"
