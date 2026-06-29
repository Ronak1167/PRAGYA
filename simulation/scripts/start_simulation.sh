#!/usr/bin/env bash
# ============================================================
# PRAGYA — Start Simulation (Phase 1 Entrypoint)
# ============================================================
# One-command lab startup:
#   1. Load MPLS kernel modules on host
#   2. Deploy Containerlab topology
#   3. Wait for FRR to converge
#   4. Run health checks
#   5. Optionally start traffic
#
# MUST BE RUN FROM: simulation/ directory
#   cd simulation && sudo bash scripts/start_simulation.sh
#
# Options:
#   --no-traffic   Deploy lab but skip traffic generation
#   --verify-only  Only run verification, don't redeploy
# ============================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SIM_DIR="$(dirname "$SCRIPT_DIR")"
TOPOLOGY="$SIM_DIR/topology.clab.yml"
VERIFY_SCRIPT="$SCRIPT_DIR/verify_topology.sh"

NO_TRAFFIC=false
VERIFY_ONLY=false

for arg in "$@"; do
    case "$arg" in
        --no-traffic)   NO_TRAFFIC=true ;;
        --verify-only)  VERIFY_ONLY=true ;;
    esac
done

# ── Colors ─────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log()  { echo -e "${BLUE}[PRAGYA]${NC} $*"; }
ok()   { echo -e "${GREEN}[✓]${NC} $*"; }
warn() { echo -e "${YELLOW}[⚠]${NC} $*"; }
fail() { echo -e "${RED}[✗]${NC} $*"; }

# ── Header ────────────────────────────────────────────────
echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║  PRAGYA — Predictive Risk Assessment & Guidance          ║"
echo "║  Phase 1: Network Simulation Startup                     ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""

if [[ "$VERIFY_ONLY" == "true" ]]; then
    log "Verify-only mode: running health checks on existing topology..."
    bash "$VERIFY_SCRIPT"
    exit $?
fi

# ── Step 1: Prerequisite checks ────────────────────────────
log "Step 1/5: Checking prerequisites..."

# Check we're running as root (needed for containerlab)
if [[ $EUID -ne 0 ]]; then
    fail "This script must be run as root (sudo) for Containerlab and MPLS module loading."
    echo "  Usage: sudo bash scripts/start_simulation.sh"
    exit 1
fi

# Check containerlab is installed
if ! command -v clab &>/dev/null; then
    fail "Containerlab not found. Install with:"
    echo "  curl -sL https://containerlab.dev/setup | sudo -E bash -s all"
    exit 1
fi

# Check docker is running
if ! docker info &>/dev/null; then
    fail "Docker is not running or not accessible."
    exit 1
fi

# Check topology file exists
if [[ ! -f "$TOPOLOGY" ]]; then
    fail "Topology file not found: $TOPOLOGY"
    fail "Are you running from the simulation/ directory?"
    exit 1
fi

ok "All prerequisites met."

# ── Step 2: Load MPLS kernel modules ───────────────────────
log "Step 2/5: Loading MPLS kernel modules..."

MODULES_OK=true
for mod in mpls_router mpls_iptunnel; do
    if lsmod | grep -q "^${mod}"; then
        ok "Module already loaded: $mod"
    else
        if modprobe "$mod" 2>/dev/null; then
            ok "Loaded kernel module: $mod"
        else
            warn "Could not load kernel module: $mod"
            warn "MPLS LDP may not function correctly."
            warn "On WSL2: ensure your kernel has mpls_router support."
            warn "Check: zcat /proc/config.gz | grep MPLS"
            MODULES_OK=false
        fi
    fi
done

# Set platform-wide MPLS label range
sysctl -qw net.mpls.platform_labels=100000 || \
    warn "Could not set net.mpls.platform_labels (may not be needed if modules are absent)"

if [[ "$MODULES_OK" == "true" ]]; then
    ok "MPLS kernel modules ready."
else
    warn "Continuing without full MPLS kernel support. Some features may be limited."
fi

# ── Step 3: Deploy Containerlab topology ───────────────────
log "Step 3/5: Deploying Containerlab topology..."

cd "$SIM_DIR"

# Destroy any existing lab first (idempotent)
if clab inspect -t topology.clab.yml &>/dev/null 2>&1; then
    warn "Existing lab found. Destroying before redeploy..."
    clab destroy -t topology.clab.yml --cleanup || true
    sleep 2
fi

log "Running: clab deploy -t topology.clab.yml"
if clab deploy -t topology.clab.yml; then
    ok "Containerlab topology deployed."
else
    fail "Containerlab deployment failed. Check output above."
    exit 1
fi

# ── Step 4: Wait for FRR convergence ───────────────────────
log "Step 4/5: Waiting for routing protocols to converge..."

CONVERGENCE_WAIT=45
log "  Waiting ${CONVERGENCE_WAIT}s for OSPF/BGP/LDP to converge..."
echo -n "  "
for i in $(seq 1 "$CONVERGENCE_WAIT"); do
    echo -n "."
    sleep 1
    [[ $((i % 10)) -eq 0 ]] && echo -n " ${i}s "
done
echo ""
ok "Convergence wait complete."

# ── Step 5: Run topology verification ──────────────────────
log "Step 5/5: Verifying topology health..."
echo ""

if bash "$VERIFY_SCRIPT"; then
    ok "Topology verification passed!"
else
    warn "Topology verification had warnings. Check verify output above."
    warn "You can re-run: sudo bash scripts/verify_topology.sh"
fi

# ── Optional: Start traffic ─────────────────────────────────
echo ""
if [[ "$NO_TRAFFIC" == "true" ]]; then
    warn "Traffic generation skipped (--no-traffic flag)."
    warn "Start manually: python3 traffic/traffic_controller.py --profile normal"
else
    log "Starting traffic generation (normal profile)..."
    log "Traffic controller will run in background."
    log "Stop with: pkill -f traffic_controller.py"
    nohup python3 "$SIM_DIR/traffic/traffic_controller.py" \
        --profile normal \
        > /tmp/pragya_traffic.log 2>&1 &
    TRAFFIC_PID=$!
    ok "Traffic controller started (PID: $TRAFFIC_PID)"
    log "Traffic logs: tail -f /tmp/pragya_traffic.log"
fi

# ── Summary ────────────────────────────────────────────────
echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║  PRAGYA Simulation is RUNNING                            ║"
echo "╠══════════════════════════════════════════════════════════╣"
echo "║  Verify:       sudo bash scripts/verify_topology.sh      ║"
echo "║  Inject fault: bash fault_injector/inject_fault.sh       ║"
echo "║  Run scenario: python3 fault_injector/run_scenario.py    ║"
echo "║  Stop:         sudo bash scripts/stop_simulation.sh      ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""
