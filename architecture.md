# PRAGYA Architecture

## Overview
PRAGYA (Predictive Risk Assessment & Guidance for Air-Gapped Network Operations)

Network Simulation (Containerlab + FRRouting)
-> Telemetry (Prometheus + Telegraf)
-> PostgreSQL
-> Predictive Analytics (XGBoost)
-> Risk Engine
-> ChromaDB RAG
-> Phi-3 via Ollama
-> NOC Dashboard

## Key Principles
- Air-gapped deployment
- No cloud APIs
- Predictive rather than reactive operations
- Explainable AI
