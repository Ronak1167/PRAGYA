# System Design

## Components
1. Network Simulator
2. Telemetry Pipeline
3. Data Store
4. Prediction Engine
5. RAG Layer
6. Offline LLM
7. Dashboard

## Data Flow
Containerlab -> Prometheus -> PostgreSQL -> XGBoost -> ChromaDB -> Phi-3 -> Dashboard

## Security
- Air-gapped
- Local inference
- Local storage
- No internet access
