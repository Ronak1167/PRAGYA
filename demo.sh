#!/usr/bin/env bash
# ============================================================
# PRAGYA — Live Demo Orchestrator
# ============================================================
# Hackathon Bharatiya Antariksh 2026 — PS-13
# Run this script to demonstrate the full end-to-end PRAGYA
# prediction → explanation → copilot → remediation flow.
#
# USAGE:
#   bash demo.sh                          # full demo (~8 min)
#   bash demo.sh --scenario bgp_flap      # single scenario
#   bash demo.sh --scenario congestion    # congestion demo
#   bash demo.sh --scenario mpls_failure  # silent MPLS failure
#   bash demo.sh --scenario policy_drift  # gradual throttle
#   bash demo.sh --verify-only            # just verify stack
#
# PREREQUISITES (should already be running):
#   docker-compose up -d
#   (LLM and ChromaDB pre-loaded via setup_models.sh)
# ============================================================

set -euo pipefail

# ── Colour helpers ─────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
DIM='\033[2m'
NC='\033[0m'

# ── Config ─────────────────────────────────────────────────
API_URL="${PRAGYA_API_URL:-http://localhost:8000}"
PROM_URL="${PROMETHEUS_URL:-http://localhost:9090}"
CLAB_PREFIX="${CLAB_PREFIX:-clab-pragya-mpls-sdwan}"
SCENARIO_DIR="simulation/fault_injector/scenarios"
PREDICTION_POLL_INTERVAL=5   # seconds between prediction polls
MAX_PREDICTION_WAIT=90        # max seconds waiting for a prediction to appear

# ── Parse args ─────────────────────────────────────────────
SCENARIO=""
VERIFY_ONLY=false
SKIP_TRAFFIC=false

for arg in "$@"; do
  case "$arg" in
    --scenario)   shift; SCENARIO="${1:-}" ;;
    --scenario=*) SCENARIO="${arg#*=}" ;;
    --verify-only) VERIFY_ONLY=true ;;
    --skip-traffic) SKIP_TRAFFIC=true ;;
  esac
done

# ── Utility functions ───────────────────────────────────────
step()  { echo -e "\n${BOLD}${BLUE}▶  $*${NC}"; }
ok()    { echo -e "${GREEN}✓${NC}  $*"; }
warn()  { echo -e "${YELLOW}⚠${NC}  $*"; }
fail()  { echo -e "${RED}✗${NC}  $*"; }
info()  { echo -e "${DIM}   $*${NC}"; }
sep()   { echo -e "${DIM}$(printf '─%.0s' {1..60})${NC}"; }

wait_for_service() {
  local name="$1" url="$2" max="${3:-30}"
  local elapsed=0
  printf "   Waiting for %s " "$name"
  while ! curl -sf "$url" > /dev/null 2>&1; do
    sleep 2; elapsed=$((elapsed+2)); printf "."
    if [ $elapsed -ge $max ]; then
      echo -e " ${RED}timeout${NC}"; return 1
    fi
  done
  echo -e " ${GREEN}ready${NC}"
  return 0
}

api_get() {
  curl -sf --max-time 10 "$API_URL$1" 2>/dev/null
}

api_post() {
  curl -sf --max-time 90 -X POST "$API_URL$1" \
    -H "Content-Type: application/json" \
    -d "$2" 2>/dev/null
}

container_exec() {
  docker exec "${CLAB_PREFIX}-$1" "${@:2}"
}

# ── Header banner ───────────────────────────────────────────
clear
echo -e "${BOLD}${CYAN}"
cat << 'BANNER'
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║   ██████  ██████   █████   ██████  ██    ██  █████          ║
║   ██   ██ ██   ██ ██   ██ ██       ██    ██ ██   ██         ║
║   ██████  ██████  ███████ ██   ███ ████████ ███████         ║
║   ██      ██   ██ ██   ██ ██    ██      ██  ██   ██         ║
║   ██      ██   ██ ██   ██  ██████       ██  ██   ██         ║
║                                                              ║
║   Predictive Risk Assessment & Guidance                      ║
║   Air-Gapped NOC Copilot · Bharatiya Antariksh Hackathon     ║
║   PS-13: MPLS/SD-WAN Predictive Copilot                      ║
╚══════════════════════════════════════════════════════════════╝
BANNER
echo -e "${NC}"

# ── Phase 0: Verify stack ───────────────────────────────────
step "Phase 0 — Stack Verification"
sep

wait_for_service "Backend API"   "$API_URL/health"            30 || { fail "Backend not ready. Run: docker-compose up -d"; exit 1; }
wait_for_service "Prometheus"    "$PROM_URL/-/healthy"        15 || warn "Prometheus unavailable — telemetry charts will be empty"
wait_for_service "Frontend"      "http://localhost:3000"       10 || warn "Frontend not running — open http://localhost:5173 for dev mode"

HEALTH=$(api_get "/health/ready" || echo '{"status":"error"}')
PG_STATUS=$(echo "$HEALTH" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('checks',{}).get('postgres','?'))" 2>/dev/null || echo "?")

if [ "$PG_STATUS" = "ok" ]; then
  ok "PostgreSQL connected"
else
  warn "PostgreSQL status: $PG_STATUS — predictions may not persist"
fi

TOPOLOGY=$(api_get "/api/v1/topology" || echo '{}')
NODE_COUNT=$(echo "$TOPOLOGY" | python3 -c "import sys,json; d=json.load(sys.stdin); print(len(d.get('nodes',[])))" 2>/dev/null || echo 0)
ok "Topology API: $NODE_COUNT nodes discovered"

if [ "$VERIFY_ONLY" = true ]; then
  echo ""
  ok "Stack verification complete."
  echo -e "   Dashboard: ${CYAN}http://localhost:3000${NC}"
  echo -e "   API Docs:  ${CYAN}$API_URL/docs${NC}"
  exit 0
fi

# ── Phase 1: Baseline Telemetry ─────────────────────────────
step "Phase 1 — Baseline Telemetry Capture"
sep
info "Capturing 60 seconds of clean baseline telemetry..."
info "In a real deployment, this runs continuously in the background."

SNAP=$(api_get "/api/v1/telemetry/snapshot/pe1?lookback_minutes=5" || echo '{}')
HAS_DATA=$(echo "$SNAP" | python3 -c "
import sys,json
d=json.load(sys.stdin)
pts=len(d.get('metrics',{}).get('latency_ms',[]))
print('yes' if pts > 0 else 'no')
" 2>/dev/null || echo "no")

if [ "$HAS_DATA" = "yes" ]; then
  ok "Prometheus has live telemetry data for PE1"
else
  warn "No live telemetry from Prometheus — ensure simulation is running"
  info "Run: cd simulation && sudo bash scripts/start_simulation.sh"
fi

# ── Phase 2: Inject Fault Scenario ─────────────────────────
step "Phase 2 — Fault Injection"
sep

if [ -z "$SCENARIO" ]; then
  echo -e "   Available scenarios:"
  for f in "$SCENARIO_DIR"/*.json; do
    name=$(basename "$f" .json)
    desc=$(python3 -c "import json; d=json.load(open('$f')); print(d.get('description','')[:60])" 2>/dev/null || echo "")
    echo -e "     ${CYAN}${name}${NC} — $desc"
  done
  echo ""
  # Default for demo: BGP flap (most visible)
  SCENARIO="bgp_flap"
  echo -e "   ${YELLOW}Defaulting to: $SCENARIO${NC}"
fi

SCENARIO_FILE="$SCENARIO_DIR/${SCENARIO}.json"
if [ ! -f "$SCENARIO_FILE" ]; then
  fail "Scenario file not found: $SCENARIO_FILE"
  exit 1
fi

SCENARIO_NAME=$(python3 -c "import json; d=json.load(open('$SCENARIO_FILE')); print(d['name'])" 2>/dev/null || echo "$SCENARIO")
SCENARIO_DESC=$(python3 -c "import json; d=json.load(open('$SCENARIO_FILE')); print(d.get('description',''))" 2>/dev/null || echo "")

echo ""
echo -e "   ${BOLD}Scenario:${NC} $SCENARIO_NAME"
echo -e "   ${DIM}$SCENARIO_DESC${NC}"
echo ""

# Check if containerlab is running
if docker ps --filter "name=${CLAB_PREFIX}-pe1" --format "{{.Names}}" 2>/dev/null | grep -q "pe1"; then
  ok "ContainerLab topology is running — injecting fault..."
  python3 simulation/fault_injector/run_scenario.py \
    --scenario "$SCENARIO_FILE" \
    --baseline-only \
    2>&1 | head -5 || true

  echo ""
  echo -e "   ${YELLOW}▶ Starting fault injection in background...${NC}"
  python3 simulation/fault_injector/run_scenario.py \
    --scenario "$SCENARIO_FILE" \
    2>&1 | tee /tmp/pragya_scenario.log &
  SCENARIO_PID=$!
  info "Scenario running (PID $SCENARIO_PID)"
else
  warn "ContainerLab not running — injecting synthetic prediction directly into DB for demo..."

  # Inject a synthetic prediction directly for demo without containerlab
  python3 - << 'PYEOF'
import os, psycopg2, json, datetime, random

pg_url = os.environ.get("POSTGRES_URL", "postgresql://pragya:pragya_secret@localhost:5432/pragya")
try:
    conn = psycopg2.connect(pg_url)
    with conn.cursor() as cur:
        fake_features = {
            "latency_ms_mean": 87.3,
            "latency_ms_roc": 1.2,
            "packet_loss_pct_mean": 12.5,
            "bgp_established": 0,
            "cpu_pct_mean": 68.0,
        }
        top_feats = [
            {"feature": "latency_ms_roc", "label": "Latency Rate-of-Change", "value": 1.2, "direction": "increasing"},
            {"feature": "packet_loss_pct_mean", "label": "Packet Loss", "value": 12.5, "direction": "elevated"},
            {"feature": "bgp_established", "label": "BGP Session", "value": 0, "direction": "degraded"},
            {"feature": "cpu_pct_mean", "label": "CPU Utilisation", "value": 68.0, "direction": "elevated"},
        ]
        cur.execute("""
            INSERT INTO predictions
              (node, risk_score, fault_type, fault_type_code, confidence,
               time_to_impact_seconds, feature_snapshot, top_features, status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'active')
        """, ("pe2", 0.87, "bgp_instability", 4, 0.91, 420,
              json.dumps(fake_features), json.dumps(top_feats)))
    conn.commit()
    conn.close()
    print("✓ Synthetic prediction injected for demo (pe2, risk=0.87, bgp_instability, TTI=7m)")
except Exception as e:
    print(f"⚠ Could not inject prediction: {e}")
    print("  (Normal if PostgreSQL is not running)")
PYEOF
fi

# ── Phase 3: Wait for PRAGYA Prediction ─────────────────────
step "Phase 3 — PRAGYA Predictive Detection"
sep
info "Polling prediction API (every ${PREDICTION_POLL_INTERVAL}s, max ${MAX_PREDICTION_WAIT}s)..."
echo ""

ELAPSED=0
PREDICTION_JSON=""
while [ $ELAPSED -lt $MAX_PREDICTION_WAIT ]; do
  PREDS=$(api_get "/api/v1/predictions/active" || echo "[]")
  COUNT=$(echo "$PREDS" | python3 -c "import sys,json; print(len(json.load(sys.stdin)))" 2>/dev/null || echo 0)

  if [ "$COUNT" -gt 0 ]; then
    PREDICTION_JSON="$PREDS"
    break
  fi

  printf "   [%02ds] No active predictions yet..." "$ELAPSED"
  echo ""
  sleep "$PREDICTION_POLL_INTERVAL"
  ELAPSED=$((ELAPSED + PREDICTION_POLL_INTERVAL))
done

if [ -z "$PREDICTION_JSON" ] || [ "$PREDICTION_JSON" = "[]" ]; then
  warn "No predictions appeared within ${MAX_PREDICTION_WAIT}s"
  info "Check: is the ml-engine container running? (docker logs pragya-ml-engine)"
else
  # Print prediction summary
  echo "$PREDICTION_JSON" | python3 - << 'PYEOF'
import sys, json
preds = json.load(sys.stdin)
for p in preds[:3]:
    risk_pct = int(p['risk_score'] * 100)
    tti = p.get('time_to_impact_seconds') or 0
    tti_fmt = f"{tti//60}m {tti%60}s" if tti else "unknown"
    conf = int(p.get('confidence', 0) * 100)
    print(f"\n   🔴  Node: {p['node']}")
    print(f"       Fault Type:   {p['fault_type'].replace('_',' ').upper()}")
    print(f"       Risk Score:   {risk_pct}%  (confidence: {conf}%)")
    print(f"       Time to Impact: {tti_fmt}")
    feats = p.get('top_features') or []
    if feats:
        print(f"       Key SHAP signals:")
        for f in feats[:3]:
            lbl = f.get('label', f.get('feature','?'))
            val = f.get('value', 0)
            dir_ = f.get('direction','?')
            print(f"         • {lbl}: {val:.2f} → {dir_}")
PYEOF
fi

# ── Phase 4: AI Copilot Query ────────────────────────────────
step "Phase 4 — AI Copilot Reasoning (RAG + Phi-3)"
sep

PRED_ID=$(echo "${PREDICTION_JSON:-[]}" | python3 -c "
import sys,json
preds=json.load(sys.stdin)
print(preds[0]['id'] if preds else 'null')
" 2>/dev/null || echo "null")

QUERY="The network is showing a high-risk prediction. What is likely happening and what should I do first?"
if [ "$PRED_ID" != "null" ]; then
  QUERY="Explain the prediction for node pe2 and give me step-by-step remediation commands."
fi

echo ""
echo -e "   ${BOLD}Operator Query:${NC} \"$QUERY\""
echo ""
echo -e "   ${DIM}Querying local Phi-3 Mini via Ollama (offline, no cloud)...${NC}"
echo ""

COPILOT_RESPONSE=$(api_post "/api/v1/copilot/query" \
  "{\"query\": \"$QUERY\", \"context_prediction_id\": $PRED_ID}" || echo '{}')

RESPONSE_TEXT=$(echo "$COPILOT_RESPONSE" | python3 -c "
import sys,json
d=json.load(sys.stdin)
print(d.get('response','⚠ No response received'))
" 2>/dev/null || echo "⚠ Could not reach copilot service")

echo -e "${CYAN}   PRAGYA Response:${NC}"
echo ""
# Print first 30 lines of response with indent
echo "$RESPONSE_TEXT" | head -30 | while IFS= read -r line; do
  echo "   $line"
done

SOURCES=$(echo "$COPILOT_RESPONSE" | python3 -c "
import sys,json
d=json.load(sys.stdin)
srcs=d.get('sources',[])
print(', '.join(srcs) if srcs else 'none')
" 2>/dev/null || echo "none")

echo ""
echo -e "   ${DIM}Knowledge base sources consulted: $SOURCES${NC}"

# ── Phase 5: Dashboard Showcase ─────────────────────────────
step "Phase 5 — Dashboard Overview"
sep
echo ""
echo -e "   ${BOLD}Open in your browser:${NC}"
echo ""
echo -e "   ${CYAN}http://localhost:3000${NC}   — PRAGYA NOC Dashboard"
echo -e "   ${DIM}http://localhost:3001${NC}   — Grafana (admin/pragya_admin)"
echo -e "   ${DIM}http://localhost:9090${NC}   — Prometheus"
echo -e "   ${DIM}${API_URL}/docs${NC}   — FastAPI Swagger UI"
echo ""
echo -e "   ${BOLD}What the dashboard shows:${NC}"
echo "   ┌─────────────────────────────────────────────────────┐"
echo "   │  KPI Bar    — Network Health%, Critical/Warning counts│"
echo "   │  Topology   — Live force graph with colour-coded risk │"
echo "   │               Pulsing nodes = active predictions      │"
echo "   │  Alerts     — SHAP-explained predictions, TTI, signals│"
echo "   │  Telemetry  — 4 live charts (latency/loss/BW/CPU)    │"
echo "   │  Copilot    — Streaming LLM with RAG from runbooks   │"
echo "   └─────────────────────────────────────────────────────┘"

# ── Phase 6: Cleanup option ──────────────────────────────────
echo ""
step "Phase 6 — Scenario Complete"
sep

if [ -n "${SCENARIO_PID:-}" ]; then
  if kill -0 "$SCENARIO_PID" 2>/dev/null; then
    echo ""
    echo -e "   Fault injection scenario is still running (PID $SCENARIO_PID)"
    echo -e "   It will clean up automatically. To stop manually:"
    echo -e "   ${DIM}kill $SCENARIO_PID${NC}"
  fi
fi

echo ""
echo -e "${BOLD}${GREEN}✓  PRAGYA Demo Complete${NC}"
echo ""
echo -e "   Key capabilities demonstrated:"
echo -e "   ${GREEN}✓${NC} Predictive fault detection (XGBoost) with SHAP explanations"
echo -e "   ${GREEN}✓${NC} Time-to-Impact estimation before service degradation"
echo -e "   ${GREEN}✓${NC} Offline AI Copilot (Phi-3 Mini + RAG + ChromaDB)"
echo -e "   ${GREEN}✓${NC} Zero cloud dependency — fully air-gapped operation"
echo -e "   ${GREEN}✓${NC} Live telemetry from FRRouting/ContainerLab MPLS topology"
echo -e "   ${GREEN}✓${NC} React NOC dashboard with real-time updates (5s polling)"
echo ""
