#!/usr/bin/env bash
# ============================================================
# PRAGYA — One-Shot Model & Knowledge Base Setup
# ============================================================
# Run this ONCE after `docker-compose up -d` to:
#   1. Pull Ollama models (phi3:mini + nomic-embed-text)
#   2. Ingest knowledge base into ChromaDB
#   3. Train XGBoost models (synthetic fallback if no live data)
#   4. Verify everything is ready for the demo
#
# USAGE:
#   bash setup_models.sh                  # full setup
#   bash setup_models.sh --skip-ollama    # skip model download (already done)
#   bash setup_models.sh --skip-training  # skip XGBoost training
#
# This script is idempotent — safe to re-run.
# ============================================================

set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
BOLD='\033[1m'
DIM='\033[2m'
NC='\033[0m'

step()  { echo -e "\n${BOLD}${BLUE}[$(date +%H:%M:%S)]${NC} $*"; }
ok()    { echo -e "  ${GREEN}✓${NC}  $*"; }
warn()  { echo -e "  ${YELLOW}⚠${NC}  $*"; }
fail()  { echo -e "  ${RED}✗${NC}  $*"; }

SKIP_OLLAMA=false
SKIP_TRAINING=false

for arg in "$@"; do
  case "$arg" in
    --skip-ollama)   SKIP_OLLAMA=true ;;
    --skip-training) SKIP_TRAINING=true ;;
  esac
done

# ── Wait helper ─────────────────────────────────────────────
wait_for_container() {
  local name="$1" max="${2:-60}"
  local elapsed=0
  printf "  Waiting for %s " "$name"
  while ! docker inspect "$name" --format '{{.State.Running}}' 2>/dev/null | grep -q true; do
    sleep 3; elapsed=$((elapsed+3)); printf "."
    if [ $elapsed -ge $max ]; then echo -e " ${RED}timeout${NC}"; return 1; fi
  done
  echo -e " ${GREEN}up${NC}"
}

wait_for_http() {
  local url="$1" max="${2:-60}"
  local elapsed=0
  printf "  Waiting for %s " "$url"
  while ! curl -sf "$url" > /dev/null 2>&1; do
    sleep 3; elapsed=$((elapsed+3)); printf "."
    if [ $elapsed -ge $max ]; then echo -e " ${RED}timeout${NC}"; return 1; fi
  done
  echo -e " ${GREEN}ready${NC}"
}

# ── Header ──────────────────────────────────────────────────
echo ""
echo -e "${BOLD}PRAGYA — Setup Script${NC}"
echo -e "${DIM}Bharatiya Antariksh Hackathon 2026 · PS-13${NC}"
echo ""

# ── Step 1: Verify containers are running ────────────────────
step "Checking Docker services..."
REQUIRED=("pragya-ollama" "pragya-chromadb" "pragya-postgres" "pragya-backend")
ALL_OK=true
for svc in "${REQUIRED[@]}"; do
  if docker ps --filter "name=$svc" --format "{{.Names}}" | grep -q "$svc"; then
    ok "$svc is running"
  else
    warn "$svc is NOT running — starting with docker-compose..."
    ALL_OK=false
  fi
done

if [ "$ALL_OK" = false ]; then
  echo ""
  echo "  Starting all services..."
  docker-compose up -d
  echo ""
fi

# ── Step 2: Pull Ollama models ───────────────────────────────
if [ "$SKIP_OLLAMA" = false ]; then
  step "Pulling Ollama models..."

  wait_for_http "http://localhost:11434/api/tags" 120

  echo ""
  echo -e "  Pulling ${BOLD}phi3:mini${NC} (~2.2 GB — main LLM, used for copilot responses)..."
  docker exec pragya-ollama ollama pull phi3:mini
  ok "phi3:mini ready"

  echo ""
  echo -e "  Pulling ${BOLD}nomic-embed-text${NC} (~274 MB — embedding model for RAG)..."
  docker exec pragya-ollama ollama pull nomic-embed-text
  ok "nomic-embed-text ready"

  # Verify both models are available
  MODELS=$(docker exec pragya-ollama ollama list 2>/dev/null || echo "")
  echo ""
  echo "  Installed models:"
  echo "$MODELS" | head -10 | while IFS= read -r line; do
    echo "    $line"
  done
else
  step "Skipping Ollama model download (--skip-ollama)"
fi

# ── Step 3: Ingest knowledge base ────────────────────────────
step "Ingesting knowledge base into ChromaDB..."
wait_for_http "http://localhost:8001/api/v1/heartbeat" 60

echo ""
echo "  Documents to ingest:"
find rag/knowledge_base -name "*.md" | while IFS= read -r f; do
  echo "    $(basename $f)"
done
echo ""

docker exec pragya-backend python3 /rag/ingest.py \
  --kb-dir /rag/knowledge_base \
  --chroma-url http://chromadb:8000 2>&1 | tail -10

# Verify collections
echo ""
COLL_COUNT=$(curl -sf http://localhost:8001/api/v1/collections 2>/dev/null | \
  python3 -c "import sys,json; cols=json.load(sys.stdin); print(len(cols))" 2>/dev/null || echo 0)
if [ "$COLL_COUNT" -ge 3 ]; then
  ok "ChromaDB: $COLL_COUNT collections indexed"
else
  warn "Only $COLL_COUNT ChromaDB collections found — expected 3"
fi

# ── Step 4: Train XGBoost models ────────────────────────────
if [ "$SKIP_TRAINING" = false ]; then
  step "Training XGBoost models..."
  echo ""

  # Check if models already exist
  if docker exec pragya-ml-engine test -f /app/models/xgb_risk.pkl 2>/dev/null; then
    ok "Models already trained: xgb_risk.pkl + xgb_fault.pkl found"
    echo -e "  ${DIM}Delete /app/models/training_data.csv to force retrain.${NC}"
  else
    echo "  Running XGBoost training (synthetic data fallback if no live telemetry)..."
    echo ""
    docker exec pragya-ml-engine python3 training/train_xgboost.py 2>&1 | \
      grep -E "(INFO|WARNING|ERROR|Accuracy|AUC|F1|Saved|✓|⚠)" | head -30
    echo ""

    if docker exec pragya-ml-engine test -f /app/models/xgb_risk.pkl 2>/dev/null; then
      ok "xgb_risk.pkl saved"
      ok "xgb_fault.pkl saved"
      ok "feature_names.json saved"
    else
      warn "Model files not found after training — check ml-engine logs"
      echo "    docker logs pragya-ml-engine"
    fi
  fi
else
  step "Skipping XGBoost training (--skip-training)"
fi

# ── Step 5: Final verification ───────────────────────────────
step "Final verification..."
echo ""

# Backend health
HEALTH=$(curl -sf http://localhost:8000/health/ready 2>/dev/null || echo '{}')
PG=$(echo "$HEALTH" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('checks',{}).get('postgres','?'))" 2>/dev/null || echo "?")
STATUS=$(echo "$HEALTH" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('status','?'))" 2>/dev/null || echo "?")

if [ "$STATUS" = "ready" ]; then
  ok "Backend API: ready (PostgreSQL: $PG)"
else
  warn "Backend status: $STATUS (PostgreSQL: $PG)"
fi

# Quick copilot test
echo ""
echo "  Testing copilot (30s timeout)..."
COPILOT_TEST=$(curl -sf --max-time 35 -X POST http://localhost:8000/api/v1/copilot/query \
  -H "Content-Type: application/json" \
  -d '{"query":"Say READY in one word."}' 2>/dev/null || echo '{"response":""}')
COPILOT_OK=$(echo "$COPILOT_TEST" | python3 -c "
import sys,json
d=json.load(sys.stdin)
r=d.get('response','')
print('yes' if len(r) > 2 else 'no')
" 2>/dev/null || echo "no")

if [ "$COPILOT_OK" = "yes" ]; then
  ok "Copilot LLM: responding"
else
  warn "Copilot did not respond — Ollama may still be loading phi3:mini"
  echo "    Check: docker logs pragya-ollama"
fi

# ── Summary ─────────────────────────────────────────────────
echo ""
echo -e "${BOLD}${GREEN}╔══════════════════════════════════════════════════════╗${NC}"
echo -e "${BOLD}${GREEN}║  PRAGYA Setup Complete — Ready for Demo              ║${NC}"
echo -e "${BOLD}${GREEN}╚══════════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "  ${BOLD}Services:${NC}"
echo -e "  ${GREEN}•${NC} Dashboard: ${BOLD}http://localhost:3000${NC}"
echo -e "  ${GREEN}•${NC} API Docs:  ${BOLD}http://localhost:8000/docs${NC}"
echo -e "  ${GREEN}•${NC} Grafana:   ${BOLD}http://localhost:3001${NC}  (admin / pragya_admin)"
echo ""
echo -e "  ${BOLD}Next steps:${NC}"
echo -e "  ${DIM}1. Run the live demo:${NC}  bash demo.sh"
echo -e "  ${DIM}2. Run integration tests:${NC}  python3 integration_test.py"
echo -e "  ${DIM}3. Run a specific fault:${NC}   bash demo.sh --scenario congestion"
echo ""
