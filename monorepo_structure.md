# Monorepo Structure

```text
pragya/
├── .github/                # CI/CD workflows
├── docs/                   # Documentation (Architecture, PRD, APIs)
├── simulation/             # Containerlab topologies and FRR configs
│   ├── topologies/
│   ├── configs/
│   └── fault_injector/     # Scripts to simulate network issues
├── telemetry/              # Configuration for Prometheus, Telegraf, Grafana
│   ├── prometheus/
│   └── telegraf/
├── backend/                # FastAPI application
│   ├── app/
│   │   ├── api/            # API endpoints
│   │   ├── models/         # Pydantic and SQLAlchemy models
│   │   ├── services/       # RAG, Prediction integration
│   │   └── main.py
│   ├── requirements.txt
│   └── Dockerfile
├── ai_engine/              # Machine Learning pipeline
│   ├── training/           # Jupyter notebooks and training scripts for XGBoost
│   ├── inference/          # XGBoost inference server
│   └── ollama/             # Dockerfile and entrypoint for local Phi-3
├── frontend/               # React Dashboard
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   └── App.js
│   ├── package.json
│   └── Dockerfile
└── docker-compose.yml      # Main entrypoint for bringing up the entire stack
```
