# PRAGYA 
### Predictive Risk Assessment & Guidance for Air-Gapped Network Operations

> **Bharatiya Antariksh Hackathon 2026 — Problem Statement PS-13**  
> Air-Gapped Predictive Copilot for Secure MPLS Operations

---

## What is PRAGYA?

PRAGYA is a fully **offline, air-gapped AI-powered Network Operations Center (NOC) Copilot** that:

- 🔮 **Predicts MPLS/SD-WAN failures** before they occur using XGBoost + real telemetry  
- 🧠 **Explains why** using SHAP (SHapley Additive exPlanations) — not a black box  
- ⏱️ **Estimates Time-to-Impact** so operators can act before users are affected  
- 💬 **Recommends corrective actions** via a local LLM (Phi-3 Mini) augmented by a RAG knowledge base  
- 🔒 **Zero cloud dependency** — everything runs offline inside the secure perimeter  

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│  ContainerLab Simulation (FRRouting MPLS/SD-WAN, 6 nodes)               │
│  P1 ←→ PE1, PE2 ←→ CE-Branch1, CE-Branch2, CE-DC                       │
└────────────────┬────────────────────────────────────────────────────────┘
                 │ Telegraf collects metrics every 30s
                 ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Prometheus Time-Series DB  (30-day retention)                           │
│  Metrics: latency, loss, BGP state, OSPF state, throughput, CPU         │
└────────────────┬────────────────────────────────────────────────────────┘
                 │ 15-min sliding window → feature vector
                 ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  ML Engine (XGBoost + SHAP)                                             │
│  • Binary risk classifier   → risk score 0.0–1.0                        │
│  • Multi-class fault type   → bgp_instability | congestion | mpls_failure│
│  • Time-to-Impact estimator → seconds until service degradation          │
│  • SHAP explainer           → top-5 contributing features per prediction │
└────────────────┬────────────────────────────────────────────────────────┘
                 │ Writes to PostgreSQL predictions table
                 ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  FastAPI Backend + AI Copilot                                            │
│  • REST API: /predictions, /telemetry, /topology, /copilot              │
│  • RAG: ChromaDB vector store ← nomic-embed-text embeddings             │
│  • LLM: Phi-3 Mini via Ollama (streaming SSE)                           │
│  • Knowledge base: runbooks + incident post-mortems                      │
└────────────────┬────────────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  React NOC Dashboard (Vite + Tailwind)                                   │
│  • Live topology map with risk-coloured nodes (force graph)             │
│  • SHAP-explained alert cards with Time-to-Impact                       │
│  • 4 live telemetry charts (latency, loss, throughput, CPU)             │
│  • Streaming AI Copilot with RAG source citations                       │
│  • Network health KPI bar (health%, critical, warnings, avg latency)    │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Quick Start

### Prerequisites

| Tool | Version | Purpose |
|------|---------|---------|
| Docker + Docker Compose | ≥ 24.0 | All services containerised |
| ContainerLab | ≥ 0.54 | Network topology simulation |
| Linux kernel ≥ 5.4 | — | MPLS kernel module support |
| RAM | ≥ 16 GB | LLM + all services |
| Disk | ≥ 20 GB | Models + data |

### 1. Clone and start the stack

```bash
git clone <repo>
cd PRAGYA

# Start all Docker services
docker-compose up -d

# One-shot setup: pull LLM models, ingest KB, train XGBoost
bash setup_models.sh
```

### 2. Start the network simulation (separate terminal)

```bash
cd simulation
sudo bash scripts/start_simulation.sh
```

### 3. Run the demo

```bash
# Full automated demo with fault injection + AI response
bash demo.sh

# Or choose a specific scenario:
bash demo.sh --scenario bgp_flap
bash demo.sh --scenario congestion
bash demo.sh --scenario mpls_failure
bash demo.sh --scenario policy_drift
```

### 4. Access the interfaces

| Service | URL | Credentials |
|---------|-----|-------------|
| **NOC Dashboard** | http://localhost:3000 | — |
| **API Docs (Swagger)** | http://localhost:8000/docs | — |
| **Grafana** | http://localhost:3001 | admin / pragya_admin |
| **Prometheus** | http://localhost:9090 | — |

---

## Fault Scenarios

| Scenario | What it simulates | Key signals |
|----------|------------------|-------------|
| `bgp_flap` | BGP session cycling on PE2↔CE-Branch2 | `bgp_established=0`, CPU spike, latency RoC |
| `congestion` | Backbone link saturation on P1 | `tx_bytes_rate_roc > 2.0`, packet loss |
| `mpls_failure` | Silent MPLS kernel failure | 100% loss while BGP stays UP |
| `policy_drift` | Gradual bandwidth throttle via `tc` | `tx_bytes_rate` collapse, no packet loss |

---

## ML Model Performance (Synthetic Dataset)

| Metric | Risk Classifier | Fault Type Classifier |
|--------|-----------------|-----------------------|
| AUC-ROC | ~0.97 | — |
| F1 Score (macro) | ~0.94 | ~0.91 |
| Precision (fault) | ~0.95 | — |
| Training samples | 10,000 | 10,000 |
| Features | 15 | 15 |
| Classes | 2 (normal/fault) | 7 fault types |

---

## Project Structure

```
PRAGYA/
├── docker-compose.yml          # Full stack orchestration
├── demo.sh                     # 🎬 Live demo script (run this!)
├── setup_models.sh             # One-shot LLM + KB + model setup
├── integration_test.py         # 15-test end-to-end test suite
│
├── simulation/                 # ContainerLab MPLS topology
│   ├── topology.clab.yml       # 6-node FRRouting topology
│   ├── configs/                # Per-node FRR config (BGP+OSPF+MPLS)
│   ├── fault_injector/         # Fault scenario runner + 4 scenarios
│   └── scripts/                # start/stop/verify simulation
│
├── telemetry/                  # Prometheus + Telegraf
│   ├── telegraf/               # Custom Telegraf with Python scraper
│   ├── prometheus/             # Prometheus config + alert rules
│   └── grafana/                # Pre-built dashboards
│
├── ml_engine/                  # XGBoost + SHAP
│   ├── data/                   # PrometheusCollector, labeler, synthetic generator
│   ├── training/               # train_xgboost.py
│   ├── inference/              # predictor.py (30s loop) + explainer.py
│   └── models/                 # Saved model artifacts (.pkl)
│
├── rag/                        # ChromaDB + knowledge base
│   ├── knowledge_base/         # Runbooks + incident post-mortems (Markdown)
│   ├── ingest.py               # Embed + index KB into ChromaDB
│   └── retriever.py            # Semantic search over collections
│
├── backend/                    # FastAPI backend
│   └── app/
│       ├── api/                # predictions, copilot, telemetry, topology
│       ├── services/           # CopilotService, RAGService, OllamaService
│       ├── models/             # SQLAlchemy ORM + Pydantic schemas
│       └── core/               # Config, database, dependencies
│
└── frontend/                   # React NOC Dashboard
    └── src/
        ├── components/         # TopologyMap, AlertPanel, CopilotPanel, TelemetryChart, StatsBar
        ├── pages/              # Dashboard (main view)
        └── api/                # Axios client + SSE streaming
```

---

## Running Integration Tests

```bash
# Full suite (requires stack running)
python3 integration_test.py

# Quick mode (skips slow LLM tests)
python3 integration_test.py --quick

# Custom endpoints
python3 integration_test.py \
  --api-url http://localhost:8000 \
  --prom-url http://localhost:9090
```

---

## Key Design Decisions

### Air-Gapped by Design
- **Phi-3 Mini** (Microsoft) — 3.8B parameter SLM, runs on CPU
- **ChromaDB** — in-process vector store, zero network dependency
- **nomic-embed-text** — local embedding via Ollama
- **No external API calls** during runtime

### Explainability First
SHAP values are computed per-prediction and stored in PostgreSQL as JSON. The copilot system prompt includes the top 4 contributing features with their actual measured values and direction of change — grounding the LLM in real telemetry data.

### Silent Failure Detection
MPLS kernel failures are invisible to BGP/OSPF monitoring (both sessions stay up). PRAGYA detects them via the `tx_bytes_rate_roc` collapse + `packet_loss_pct = 100%` combination — a pattern not detectable by threshold-based alerting alone.

---

*Built for Bharatiya Antariksh Hackathon 2026 — Problem Statement PS-13*
