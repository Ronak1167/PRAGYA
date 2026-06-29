#!/usr/bin/env bash
# ============================================================
# PRAGYA — Stop Simulation
# ============================================================
# Cleanly tears down the Containerlab topology and kills
# all associated traffic generators and background processes.
#
# Usage (from simulation/ directory):
#   sudo bash scripts/stop_simulation.sh
#
# Options:
#   --keep-data   Don't destroy lab data directories
# ============================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SIM_DIR="$(dirname "$SCRIPT_DIR")"

KEEP_DATA=false
for arg in "$@"; do
    [[ "$arg" == "--keep-data" ]] && KEEP_DATA=true
done

# ── Colors ─────────────────────────────────────────────────
BLUE='\033[0;34m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log()  { echo -e "${BLUE}[PRAGYA]${NC} $*"; }
ok()   { echo -e "${GREEN}[✓]${NC} $*"; }
warn() { echo -e "${YELLOW}[⚠]${NC} $*"; }

echo ""
log "Stopping PRAGYA Network Simulation..."
echo ""

# ── Kill traffic controller ─────────────────────────────────
log "Stopping traffic controller..."
if pkill -f "traffic_controller.py" 2>/dev/null; then
    ok "Traffic controller stopped."
else
    warn "No traffic controller process found (may not be running)."
fi

# ── Kill any iperf3 sessions in containers ─────────────────
log "Stopping iperf3 sessions in containers..."
NODES=("ce-branch1" "ce-branch2" "ce-dc" "traffic-gen")
for node in "${NODES[@]}"; do
    container="clab-pragya-mpls-sdwan-${node}"
    if docker ps --format '{{.Names}}' | grep -q "^${container}$"; then
        docker exec "$container" pkill iperf3 2>/dev/null || true
        docker exec "$container" pkill ping   2>/dev/null || true
        ok "Stopped processes in: $node"
    fi
done

# ── Destroy Containerlab topology ──────────────────────────
log "Destroying Containerlab topology..."
cd "$SIM_DIR"

CLEANUP_FLAG=""
if [[ "$KEEP_DATA" != "true" ]]; then
    CLEANUP_FLAG="--cleanup"
fi

if clab destroy -t topology.clab.yml $CLEANUP_FLAG 2>/dev/null; then
    ok "Containerlab topology destroyed."
else
    warn "Could not destroy topology (may not be deployed)."
fi

# ── Summary ────────────────────────────────────────────────
echo ""
ok "PRAGYA simulation stopped."
echo ""
log "To restart: sudo bash scripts/start_simulation.sh"
echo ""
