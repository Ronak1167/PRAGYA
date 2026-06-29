#!/usr/bin/env bash
# ============================================================
# PRAGYA Demo Orchestrator
# Executes end-to-end hackathon demo.
# ============================================================

set -e

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "======================================================"
echo "PRAGYA Hackathon Demo (Air-Gapped)"
echo "======================================================"

echo "1. Bringing up Docker Compose Stack..."
cd "$BASE_DIR"
docker compose up -d

echo "2. Waiting for services to become healthy (30s)..."
sleep 30

echo "3. Deploying Containerlab Network Topology..."
cd "$BASE_DIR/simulation"
# We run clab inside a container or directly on the host (assuming host has containerlab installed for this script)
sudo containerlab deploy -t topology.clab.yml

echo "4. Starting traffic generator..."
bash traffic/generate_traffic.sh

echo "5. Ingesting RAG Runbooks..."
cd "$BASE_DIR/rag"
docker exec pragya-backend python /app/rag/ingest.py || echo "Run manually: docker exec pragya-backend python /app/rag/ingest.py"

echo "======================================================"
echo "System Ready."
echo "Dashboard: http://localhost:3000"
echo "Grafana: http://localhost:3001"
echo ""
echo "To run a fault scenario, open a new terminal and execute:"
echo "  python simulation/fault_injector/run_scenario.py --scenario simulation/fault_injector/scenarios/congestion.json"
echo "======================================================"
