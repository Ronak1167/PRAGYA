#!/usr/bin/env bash
# ============================================================
# PRAGYA — Image Pre-Pull Script
# ============================================================
# Run this ONCE before going air-gapped to pull all required
# container images. After this, the system runs fully offline.
#
# Usage (from project root or simulation/):
#   bash simulation/scripts/pull_images.sh
#
# Or if you want to save images to a tar for transfer:
#   bash simulation/scripts/pull_images.sh --save
# ============================================================

set -euo pipefail

SAVE_MODE=false
if [[ "${1:-}" == "--save" ]]; then
    SAVE_MODE=true
    SAVE_DIR="${2:-./images}"
    mkdir -p "$SAVE_DIR"
fi

# ── Images required for Phase 1 (Network Simulation) ──────────
PHASE1_IMAGES=(
    "frrouting/frr:v9.1.0"
    "ghcr.io/nicolaka/netshoot:latest"
)

# ── Images required for Phase 2+ (full stack) ──────────────
FULL_STACK_IMAGES=(
    "postgres:16-alpine"
    "prom/prometheus:v2.51.2"
    "telegraf:1.30-alpine"
    "grafana/grafana:10.4.2"
    "ollama/ollama:0.3.12"
    "chromadb/chroma:0.5.0"
)

# ── Containerlab itself ────────────────────────────────────
echo "============================================================"
echo "PRAGYA Image Pre-Pull"
echo "============================================================"
echo ""

pull_image() {
    local image="$1"
    echo "→ Pulling: $image"
    if docker pull "$image"; then
        echo "  ✓ $image"
        if [[ "$SAVE_MODE" == "true" ]]; then
            # Sanitize image name for filename
            local filename
            filename=$(echo "$image" | tr '/:' '__')
            echo "  → Saving to $SAVE_DIR/${filename}.tar ..."
            docker save "$image" -o "$SAVE_DIR/${filename}.tar"
            echo "  ✓ Saved."
        fi
    else
        echo "  ✗ FAILED: $image"
        return 1
    fi
    echo ""
}

echo "── Phase 1 Images (Network Simulation) ─────────────────"
for img in "${PHASE1_IMAGES[@]}"; do
    pull_image "$img"
done

echo ""
echo "── Full Stack Images (Phases 2-5) ───────────────────────"
echo "NOTE: Skipping full stack images. Run with --full to pull all."
if [[ "${1:-}" == "--full" || "${2:-}" == "--full" ]]; then
    for img in "${FULL_STACK_IMAGES[@]}"; do
        pull_image "$img"
    done
fi

echo ""
echo "============================================================"
echo "✓ All images pulled successfully."
echo ""
echo "Containerlab install reminder:"
echo "  curl -sL https://containerlab.dev/setup | sudo -E bash -s all"
echo "  (run before going air-gapped)"
echo ""

if [[ "$SAVE_MODE" == "true" ]]; then
    echo "Images saved to: $SAVE_DIR/"
    echo "To load on air-gapped host:"
    echo "  for f in $SAVE_DIR/*.tar; do docker load -i \$f; done"
fi

echo "============================================================"
