#!/usr/bin/env bash
# ============================================================
# PRAGYA — Topology Verification Script
# ============================================================
# Runs a comprehensive health check on the simulated network.
# Verifies: containers, OSPF, BGP, MPLS, end-to-end reachability.
#
# Usage (from simulation/ directory):
#   bash scripts/verify_topology.sh
#   bash scripts/verify_topology.sh --quick   (skip ping tests)
#
# Exit codes:
#   0 = All checks passed
#   1 = One or more checks failed
# ============================================================

set -uo pipefail

QUICK=false
for arg in "$@"; do
    [[ "$arg" == "--quick" ]] && QUICK=true
done

PREFIX="clab-pragya-mpls-sdwan"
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

exec_node() {
    # Run a command on a container and return output
    local node="$1"; shift
    docker exec "${PREFIX}-${node}" "$@" 2>/dev/null
}

check_container() {
    local node="$1"
    if docker ps --format '{{.Names}}' | grep -q "^${PREFIX}-${node}$"; then
        ok "Container running: $node"
        return 0
    else
        fail "Container NOT running: $node"
        return 1
    fi
}

echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║  PRAGYA Topology Verification                            ║"
echo "╠══════════════════════════════════════════════════════════╣"
echo "║  $(date -u '+%Y-%m-%dT%H:%M:%SZ')                               ║"
echo "╚══════════════════════════════════════════════════════════╝"

# ──────────────────────────────────────────────────────────────
# CHECK 1: Container Availability
# ──────────────────────────────────────────────────────────────
header "Check 1/6: Container Availability"

NODES=("p1" "pe1" "pe2" "ce-branch1" "ce-branch2" "ce-dc" "traffic-gen")
ALL_CONTAINERS_UP=true
for node in "${NODES[@]}"; do
    check_container "$node" || ALL_CONTAINERS_UP=false
done

if [[ "$ALL_CONTAINERS_UP" != "true" ]]; then
    fail "Not all containers are running. Cannot proceed with protocol checks."
    echo ""
    echo "RESULT: FAIL (containers not ready)"
    exit 1
fi

# ──────────────────────────────────────────────────────────────
# CHECK 2: OSPF Adjacencies
# ──────────────────────────────────────────────────────────────
header "Check 2/6: OSPF Adjacency State"

# P1 should have FULL adjacency with both PE1 and PE2
P1_OSPF=$(exec_node p1 vtysh -c "show ip ospf neighbor" 2>/dev/null || echo "ERROR")
if echo "$P1_OSPF" | grep -q "Full"; then
    FULL_COUNT=$(echo "$P1_OSPF" | grep -c "Full" || true)
    ok "P1 OSPF: $FULL_COUNT neighbor(s) in FULL state"
    if [[ "$FULL_COUNT" -lt 2 ]]; then
        warn "P1 should have 2 FULL neighbors (PE1, PE2). Got: $FULL_COUNT"
    fi
else
    fail "P1 OSPF: No FULL adjacencies found"
    info "P1 OSPF output:"
    echo "$P1_OSPF" | head -20 | sed 's/^/    /'
fi

# PE1 OSPF
PE1_OSPF=$(exec_node pe1 vtysh -c "show ip ospf neighbor" 2>/dev/null || echo "ERROR")
if echo "$PE1_OSPF" | grep -q "Full"; then
    ok "PE1 OSPF: FULL adjacency with P1"
else
    fail "PE1 OSPF: No FULL adjacency"
fi

# PE2 OSPF
PE2_OSPF=$(exec_node pe2 vtysh -c "show ip ospf neighbor" 2>/dev/null || echo "ERROR")
if echo "$PE2_OSPF" | grep -q "Full"; then
    ok "PE2 OSPF: FULL adjacency with P1"
else
    fail "PE2 OSPF: No FULL adjacency"
fi

# ──────────────────────────────────────────────────────────────
# CHECK 3: Loopback Reachability (OSPF)
# ──────────────────────────────────────────────────────────────
header "Check 3/6: Loopback Reachability (OSPF underlay)"

# PE1 should be able to ping PE2's loopback (needed for iBGP)
PING_PE1_PE2=$(exec_node pe1 ping -c 3 -W 2 10.255.0.2 2>/dev/null || echo "FAIL")
if echo "$PING_PE1_PE2" | grep -q "3 received\|2 received\|1 received"; then
    ok "PE1 → PE2 loopback (10.255.0.2): reachable"
else
    fail "PE1 → PE2 loopback (10.255.0.2): UNREACHABLE (iBGP will fail)"
fi

# PE2 should be able to ping P1's loopback
PING_PE2_P1=$(exec_node pe2 ping -c 3 -W 2 10.255.0.3 2>/dev/null || echo "FAIL")
if echo "$PING_PE2_P1" | grep -q "3 received\|2 received\|1 received"; then
    ok "PE2 → P1 loopback (10.255.0.3): reachable"
else
    fail "PE2 → P1 loopback (10.255.0.3): UNREACHABLE"
fi

# ──────────────────────────────────────────────────────────────
# CHECK 4: BGP Session State
# ──────────────────────────────────────────────────────────────
header "Check 4/6: BGP Session State"

# PE1 iBGP to PE2
PE1_BGP=$(exec_node pe1 vtysh -c "show bgp summary" 2>/dev/null || echo "ERROR")
if echo "$PE1_BGP" | grep -q "10.255.0.2.*Establ"; then
    ok "PE1 iBGP → PE2 (10.255.0.2): Established"
elif echo "$PE1_BGP" | grep -q "Established"; then
    ok "PE1 BGP: Session(s) Established"
else
    fail "PE1 iBGP → PE2: NOT established"
    info "PE1 BGP summary:"
    echo "$PE1_BGP" | head -20 | sed 's/^/    /'
fi

# PE1 eBGP to CE-Branch1
PE1_VRF_BGP=$(exec_node pe1 vtysh -c "show bgp vrf BRANCH-VPN summary" 2>/dev/null || echo "ERROR")
if echo "$PE1_VRF_BGP" | grep -q "10.1.1.2.*Establ"; then
    ok "PE1 VRF eBGP → CE-Branch1 (10.1.1.2): Established"
elif echo "$PE1_VRF_BGP" | grep -q "Established"; then
    ok "PE1 VRF BRANCH-VPN: Session Established"
else
    fail "PE1 VRF eBGP → CE-Branch1: NOT established"
    info "Hint: CE-Branch1 BGP config may need time to converge after deploy."
fi

# PE2 iBGP to PE1
PE2_BGP=$(exec_node pe2 vtysh -c "show bgp summary" 2>/dev/null || echo "ERROR")
if echo "$PE2_BGP" | grep -q "10.255.0.1.*Establ\|Established"; then
    ok "PE2 iBGP → PE1 (10.255.0.1): Established"
else
    fail "PE2 iBGP → PE1: NOT established"
fi

# ──────────────────────────────────────────────────────────────
# CHECK 5: MPLS Label Table
# ──────────────────────────────────────────────────────────────
header "Check 5/6: MPLS LDP State"

P1_LDP=$(exec_node p1 vtysh -c "show mpls ldp neighbor" 2>/dev/null || echo "ERROR")
if echo "$P1_LDP" | grep -q "OPERATIONAL\|10.255.0"; then
    LDP_COUNT=$(echo "$P1_LDP" | grep -c "OPERATIONAL" || echo 0)
    ok "P1 LDP: $LDP_COUNT neighbor(s) OPERATIONAL"
else
    warn "P1 LDP: No OPERATIONAL LDP neighbors found yet"
    warn "LDP may still be converging. Wait 30s and re-verify."
    info "P1 LDP output:"
    echo "$P1_LDP" | head -15 | sed 's/^/    /'
fi

# Check MPLS forwarding table has entries
P1_MPLS_FIB=$(exec_node p1 vtysh -c "show mpls table" 2>/dev/null || echo "ERROR")
if echo "$P1_MPLS_FIB" | grep -q "[0-9]"; then
    ok "P1 MPLS forwarding table: entries present"
else
    warn "P1 MPLS forwarding table appears empty (LDP not yet converged)"
fi

# ──────────────────────────────────────────────────────────────
# CHECK 6: End-to-End Reachability
# ──────────────────────────────────────────────────────────────
if [[ "$QUICK" == "true" ]]; then
    warn "Skipping end-to-end ping tests (--quick mode)"
else
    header "Check 6/6: End-to-End Customer Reachability"

    # Branch1 → DC
    PING_B1_DC=$(exec_node ce-branch1 ping -c 4 -W 2 10.10.3.1 2>/dev/null || echo "FAIL")
    if echo "$PING_B1_DC" | grep -q "4 received\|3 received"; then
        ok "CE-Branch1 → CE-DC (10.10.3.1): REACHABLE (VPN traffic flowing)"
    elif echo "$PING_B1_DC" | grep -q "1 received\|2 received"; then
        warn "CE-Branch1 → CE-DC: partial reachability (some loss)"
    else
        fail "CE-Branch1 → CE-DC (10.10.3.1): UNREACHABLE"
        info "This is the critical path. Check BGP VPN route exchange."
    fi

    # Branch1 → Branch2
    PING_B1_B2=$(exec_node ce-branch1 ping -c 4 -W 2 10.10.2.1 2>/dev/null || echo "FAIL")
    if echo "$PING_B1_B2" | grep -q "4 received\|3 received"; then
        ok "CE-Branch1 → CE-Branch2 (10.10.2.1): REACHABLE"
    elif echo "$PING_B1_B2" | grep -q "1 received\|2 received"; then
        warn "CE-Branch1 → CE-Branch2: partial reachability"
    else
        fail "CE-Branch1 → CE-Branch2 (10.10.2.1): UNREACHABLE"
        info "Check: BRANCH-VPN RT export/import on PE1 and PE2"
    fi

    # Branch2 → DC
    PING_B2_DC=$(exec_node ce-branch2 ping -c 4 -W 2 10.10.3.1 2>/dev/null || echo "FAIL")
    if echo "$PING_B2_DC" | grep -q "4 received\|3 received"; then
        ok "CE-Branch2 → CE-DC (10.10.3.1): REACHABLE"
    elif echo "$PING_B2_DC" | grep -q "1 received\|2 received"; then
        warn "CE-Branch2 → CE-DC: partial reachability"
    else
        fail "CE-Branch2 → CE-DC (10.10.3.1): UNREACHABLE"
        info "Check: DC-VPN RT imports 65000:100 on PE2"
    fi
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
    echo -e "  ${GREEN}✓ TOPOLOGY HEALTHY — Ready for Phase 2 (Telemetry)${NC}"
    echo ""
    exit 0
elif [[ "$FAIL" -le 2 ]]; then
    echo -e "  ${YELLOW}⚠ TOPOLOGY DEGRADED — Minor issues. Check warnings above.${NC}"
    echo "  Tip: Wait 30-60s for full convergence, then re-run."
    echo ""
    exit 1
else
    echo -e "  ${RED}✗ TOPOLOGY FAILED — Multiple issues detected.${NC}"
    echo "  1. Check: docker ps | grep clab"
    echo "  2. Check: docker logs clab-pragya-mpls-sdwan-pe1"
    echo "  3. Retry: sudo bash scripts/start_simulation.sh"
    echo ""
    exit 1
fi
