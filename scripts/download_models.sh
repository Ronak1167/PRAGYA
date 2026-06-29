#!/usr/bin/env bash
# ============================================================
# PRAGYA Model Downloader (Run BEFORE going air-gapped)
# Pulls Ollama models, embedding models, and installs Python deps.
# ============================================================

set -euo pipefail

echo "======================================================"
echo "PRAGYA Prep Script (Online Mode)"
echo "Downloading necessary artifacts before air-gap..."
echo "======================================================"

# 1. Pull Docker images
echo "Pulling Docker images..."
docker compose pull

# 2. Start Ollama temporarily to pull models
echo "Starting Ollama to pull LLMs..."
docker compose up -d ollama
echo "Waiting for Ollama to be ready..."
sleep 5

echo "Pulling Phi-3 (LLM) ~2.3GB..."
docker exec pragya-ollama ollama pull phi3:mini

echo "Pulling nomic-embed-text (Embeddings) ~270MB..."
docker exec pragya-ollama ollama pull nomic-embed-text

docker compose stop ollama

echo "Models downloaded successfully!"
echo "The system is now ready for fully air-gapped deployment."
echo "Use: docker-compose up -d"
