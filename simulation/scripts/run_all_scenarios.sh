#!/usr/bin/env bash
# ============================================================
# PRAGYA — ML Data Collection: Run All Fault Scenarios
# ============================================================
# Runs all 4 fault scenarios sequentially to generate labeled
# training data for the XGBoost model in Phase 3.
#
# Each scenario:
#   1. Collects a baseline (normal traffic, no faults)
#   2. Injects faults in escalating severity
#   3. Records ground-truth labels in PostgreSQL
#   4. Allows recovery period between scenarios
#
# Total runtime: ~40-50 minutes
#
# Prerequisites:
#   - Simulation running: sudo bash scripts/start_simulation.sh
#   - Traffic generating: python3 traffic/traffic_controller.py --profile normal
#   - PostgreSQL accessible: localhost:5432 (or via docker if stack running)
#
# Usage (from simulation/ directory):
#   python3 fault_injector/run_scenario.py --scenario ... (individual)
#   bash scripts/run_all_scenarios.sh                     (all scenarios)
#   bash scripts/run_all_scenarios.sh --dry-run           (test without executing)
#
# Output:
#   Ground truth rows in fault_labels table (PostgreSQL)
#   Log file: /tmp/pragya_scenarios.log
# ============================================================

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SIM_DIR="$(dirname "$SCRIPT_DIR")"
FAULT_DIR="$SIM_DIR/fault_injector"
SCENARIO_DIR="$FAULT_DIR/scenarios"
LOG_FILE="/tmp/pragya_scenarios.log"

DRY_RUN_FLAG=""
for arg in "$@"; do
    [[ "$arg" == "--dry-run" ]] && DRY_RUN_FLAG="--dry-run"
done

# ── Colors ─────────────────────────────────────────────────
BLUE='\033[0;34m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log()  { echo -e "${BLUE}[PRAGYA]${NC} $*" | tee -a "$LOG_FILE"; }
ok()   { echo -e "${GREEN}[✓]${NC} $*"     | tee -a "$LOG_FILE"; }
warn() { echo -e "${YELLOW}[⚠]${NC} $*"   | tee -a "$LOG_FILE"; }

# ── Postgres URL ───────────────────────────────────────────
POSTGRES_URL="${POSTGRES_URL:-postgresql://pragya:pragya_secret@localhost:5432/pragya}"

# ── Scenario list (order matters for ML variety) ───────────
SCENARIOS=(
    "congestion.json"
    "bgp_flap.json"
    "mpls_failure.json"
    "policy_drift.json"
)

RECOVERY_BETWEEN=120  # seconds between scenarios

echo "" | tee "$LOG_FILE"
echo "╔══════════════════════════════════════════════════════════╗" | tee -a "$LOG_FILE"
echo "║  PRAGYA — ML Training Data Collection                    ║" | tee -a "$LOG_FILE"
echo "║  Running all fault scenarios for ground-truth labels     ║" | tee -a "$LOG_FILE"
echo "╠══════════════════════════════════════════════════════════╣" | tee -a "$LOG_FILE"
echo "║  Started: $(date -u '+%Y-%m-%dT%H:%M:%SZ')                        ║" | tee -a "$LOG_FILE"
echo "║  Log:     $LOG_FILE                     ║" | tee -a "$LOG_FILE"
[[ -n "$DRY_RUN_FLAG" ]] && \
echo "║  Mode:    DRY-RUN (no actual faults)                     ║" | tee -a "$LOG_FILE"
echo "╚══════════════════════════════════════════════════════════╝" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

TOTAL=${#SCENARIOS[@]}
COMPLETED=0
FAILED=0

for scenario_file in "${SCENARIOS[@]}"; do
    scenario_path="$SCENARIO_DIR/$scenario_file"
    scenario_name="${scenario_file%.json}"

    log "═══════════════════════════════════════════════════"
    log "Running scenario $((COMPLETED+1))/$TOTAL: $scenario_name"
    log "═══════════════════════════════════════════════════"

    if [[ ! -f "$scenario_path" ]]; then
        warn "Scenario file not found: $scenario_path — skipping"
        ((FAILED++))
        continue
    fi

    # Run scenario via Python orchestrator
    if python3 "$FAULT_DIR/run_scenario.py" \
        --scenario "$scenario_path" \
        --label-db "$POSTGRES_URL" \
        $DRY_RUN_FLAG \
        2>&1 | tee -a "$LOG_FILE"; then
        ok "Scenario complete: $scenario_name"
        ((COMPLETED++))
    else
        warn "Scenario FAILED: $scenario_name (check log)"
        ((FAILED++))
    fi

    # Inter-scenario recovery period (gives network time to return to normal)
    if [[ $((COMPLETED + FAILED)) -lt $TOTAL ]]; then
        log "Inter-scenario recovery: ${RECOVERY_BETWEEN}s..."
        log "(Collecting normal telemetry for ML baseline between scenarios)"
        sleep "$RECOVERY_BETWEEN"
    fi
done

echo "" | tee -a "$LOG_FILE"
echo "╔══════════════════════════════════════════════════════════╗" | tee -a "$LOG_FILE"
echo "║  Data Collection Complete                                ║" | tee -a "$LOG_FILE"
echo "╠══════════════════════════════════════════════════════════╣" | tee -a "$LOG_FILE"
printf "║  Completed: %d | Failed: %d | Total: %d                   ║\n" \
    "$COMPLETED" "$FAILED" "$TOTAL" | tee -a "$LOG_FILE"
echo "║  Ended:     $(date -u '+%Y-%m-%dT%H:%M:%SZ')                        ║" | tee -a "$LOG_FILE"
echo "╠══════════════════════════════════════════════════════════╣" | tee -a "$LOG_FILE"
echo "║  Ground truth labels are in PostgreSQL:                  ║" | tee -a "$LOG_FILE"
echo "║    SELECT * FROM fault_labels ORDER BY start_ts;         ║" | tee -a "$LOG_FILE"
echo "║  Next step: Phase 2 — Telemetry Pipeline                 ║" | tee -a "$LOG_FILE"
echo "╚══════════════════════════════════════════════════════════╝" | tee -a "$LOG_FILE"

[[ "$FAILED" -gt 0 ]] && exit 1 || exit 0
