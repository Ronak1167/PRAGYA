#!/usr/bin/env bash
# ============================================================
# PRAGYA — Telemetry Pipeline Verification Script
# ============================================================
# Runs a comprehensive health check on the telemetry database
# and collector pipeline (Telegraf, Prometheus, Docker socket).
#
# Usage (from project root or telemetry/ directory):
#   bash telemetry/verify_telemetry.sh
#
# Exit codes:
#   0 = All checks passed (telemetry healthy)
#   1 = One or more checks failed
# ============================================================

set -uo pipefail

PASS=0
FAIL=0

# ── Colors ─────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'

header() { echo -e "\n${CYAN}── $* ──${NC}"; }
ok()     { echo -e "  ${GREEN}[PASS]${NC} $*"; ((PASS++)); }
fail()   { echo -e "  ${RED}[FAIL]${NC} $*"; ((FAIL++)); }
warn()   { echo -e "  ${YELLOW}[WARN]${NC} $*"; }
info()   { echo -e "  ${BLUE}[INFO]${NC} $*"; }

query_prom_api() {
    local query="$1"
    # Query Prometheus instant query API
    curl -s "http://localhost:9090/api/v1/query?query=${query}" 2>/dev/null
}

echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║  PRAGYA Telemetry Pipeline Verification                  ║"
echo "╠══════════════════════════════════════════════════════════╣"
echo "║  $(date -u '+%Y-%m-%dT%H:%M:%SZ')                               ║"
echo "╚══════════════════════════════════════════════════════════╝"

# ──────────────────────────────────────────────────────────────
# CHECK 1: Core Telemetry Container Health
# ──────────────────────────────────────────────────────────────
header "Check 1/5: Container Status"

containers=("pragya-prometheus" "pragya-telegraf")
for c in "${containers[@]}"; do
    if docker ps --format '{{.Names}}' | grep -q "^${c}$"; then
        ok "Container running: $c"
    else
        fail "Container NOT running: $c"
    fi
done

if [[ "$FAIL" -gt 0 ]]; then
    fail "Telemetry containers are down. Run: docker-compose up -d prometheus telegraf"
    exit 1
fi

# ──────────────────────────────────────────────────────────────
# CHECK 2: Telegraf Docker Socket Access
# ──────────────────────────────────────────────────────────────
header "Check 2/5: Telegraf Docker Socket Integration"

TELEGRAF_DOCKER_TEST=$(docker exec pragya-telegraf docker ps --format '{{.Names}}' 2>/dev/null || echo "ERROR")
if echo "$TELEGRAF_DOCKER_TEST" | grep -q "clab-pragya-mpls-sdwan"; then
    ok "Telegraf has read access to host Docker socket (sees containerlab nodes)"
else
    fail "Telegraf cannot see containerlab nodes via Docker socket"
    info "Telegraf docker test output: $TELEGRAF_DOCKER_TEST"
    warn "Check: Is /var/run/docker.sock mounted in docker-compose.yml?"
    warn "Check: Is 'user: root' set for telegraf service?"
fi

# ──────────────────────────────────────────────────────────────
# CHECK 3: Telegraf Exporter Endpoint
# ──────────────────────────────────────────────────────────────
header "Check 3/5: Telegraf Exporter Endpoint (Port 9273)"

TELEGRAF_METRICS=$(curl -s http://localhost:9273/metrics 2>/dev/null || echo "ERROR")
if echo "$TELEGRAF_METRICS" | grep -q "net_bytes_sent"; then
    ok "Telegraf metric exporter is UP and serving network interface metrics"
else
    fail "Telegraf metric exporter is unreachable or missing metrics"
fi

if echo "$TELEGRAF_METRICS" | grep -q "ping_average_response_ms"; then
    ok "Telegraf metric exporter is serving active ping probe metrics"
else
    fail "Telegraf metric exporter is missing active ping probe metrics"
    info "Ensure traffic_controller.py is running or containers are reachable"
fi

# ──────────────────────────────────────────────────────────────
# CHECK 4: Prometheus Targets Status
# ──────────────────────────────────────────────────────────────
header "Check 4/5: Prometheus Scraping Health"

PROM_TARGETS=$(curl -s http://localhost:9090/api/v1/targets 2>/dev/null || echo "ERROR")
if echo "$PROM_TARGETS" | grep -q '"health":"up"'; then
    ok "Prometheus has at least one active UP target"
    
    # Verify Telegraf target specifically
    if echo "$PROM_TARGETS" | grep -A 5 '"scrapeUrl":"http://telegraf:9273/metrics"' | grep -q '"health":"up"'; then
        ok "Prometheus target 'telegraf' is healthy (UP)"
    else
        fail "Prometheus target 'telegraf' is UNHEALTHY or missing"
    fi
else
    fail "Prometheus has no healthy scraping targets"
    info "Targets response: $PROM_TARGETS"
fi

# ──────────────────────────────────────────────────────────────
# CHECK 5: Metrics Flow & Storage Verification
# ──────────────────────────────────────────────────────────────
header "Check 5/5: Metrics Retrieval from Prometheus Database"

# 1. Check network throughput metric
NET_METRIC=$(query_prom_api "net_bytes_sent\{interface=\"eth1\",node=\"pe1\"\}" | jq -r '.data.result[0].value[1]' 2>/dev/null || echo "0")
if (( $(echo "$NET_METRIC > 0" | bc -l) )); then
    ok "Prometheus successfully stored net_bytes_sent (PE1 eth1): ${NET_METRIC} bytes"
else
    warn "Prometheus has no data yet for net_bytes_sent{interface=\"eth1\",node=\"pe1\"}"
    info "This may require waiting a few scrape intervals."
fi

# 2. Check latency metric
LATENCY_METRIC=$(query_prom_api "ping_average_response_ms\{url=\"ce-branch1-to-dc\"\}" | jq -r '.data.result[0].value[1]' 2>/dev/null || echo "0")
if (( $(echo "$LATENCY_METRIC > 0" | bc -l) )); then
    ok "Prometheus successfully stored ping_average_response_ms (Branch 1 to DC): ${LATENCY_METRIC} ms"
else
    warn "Prometheus has no data yet for ping_average_response_ms{url=\"ce-branch1-to-dc\"}"
fi

# 3. Check OSPF state metric
OSPF_METRIC=$(query_prom_api "ospf_established" | jq -r '.data.result[0].value[1]' 2>/dev/null || echo "0")
if [[ "$OSPF_METRIC" == "1" ]]; then
    ok "Prometheus successfully stored ospf_established status: $OSPF_METRIC"
else
    warn "Prometheus has no data yet for ospf_established status"
fi

# 4. Check BGP state metric
BGP_METRIC=$(query_prom_api "bgp_established" | jq -r '.data.result[0].value[1]' 2>/dev/null || echo "0")
if [[ "$BGP_METRIC" == "1" ]]; then
    ok "Prometheus successfully stored bgp_established status: $BGP_METRIC"
else
    warn "Prometheus has no data yet for bgp_established status"
fi

# ──────────────────────────────────────────────────────────────
# SUMMARY
# ──────────────────────────────────────────────────────────────
echo ""
echo "────────────────────────────────────────────────────────────"
TOTAL=$((PASS + FAIL))
echo -e "  Results: ${GREEN}${PASS} PASS${NC} | ${RED}${FAIL} FAIL${NC} | ${TOTAL} total checks"
echo "────────────────────────────────────────────────────────────"

if [[ "$FAIL" -eq 0 ]]; then
    echo -e "  ${GREEN}✓ TELEMETRY PIPELINE HEALTHY — Ready for Phase 3 (ML Prediction Engine)${NC}"
    echo ""
    exit 0
else
    echo -e "  ${RED}✗ TELEMETRY PIPELINE UNHEALTHY — Correct errors before proceeding.${NC}"
    echo ""
    exit 1
fi
