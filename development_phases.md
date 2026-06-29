# Development Phases

## Phase 1: Foundation (Days 1-3)
- Setup Containerlab topology and verify FRRouting adjacency.
- Setup Prometheus, Telegraf, and Grafana.
- Establish baseline network traffic using traffic generators.

## Phase 2: Intelligence & Simulation (Days 4-7)
- Write fault injection scripts (simulate latency, jitter, interface drops).
- Collect dataset of "normal" and "fault" states.
- Train XGBoost model and deploy as a Python inference service.

## Phase 3: RAG & Backend Integration (Days 8-10)
- Setup FastAPI and PostgreSQL.
- Setup Ollama (Phi-3) and ChromaDB.
- Ingest sample runbooks into ChromaDB.
- Implement the Copilot API endpoint.

## Phase 4: Frontend & UI (Days 11-13)
- Build React dashboard.
- Integrate Topology map, Alert list, and Chat interface with FastAPI.

## Phase 5: Packaging & Polish (Days 14-15)
- Finalize `docker-compose.yml` for single-command air-gapped deployment.
- End-to-end testing and bug fixing.
- Documentation finalization.
