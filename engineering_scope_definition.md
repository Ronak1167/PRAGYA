# Engineering Scope Definition

## IN SCOPE for MVP
- Deployment of a containerized 5-node network topology using Containerlab and FRRouting (BGP/OSPF).
- Telemetry collection via Telegraf and Prometheus.
- A functional XGBoost model trained on simulated fault data to predict network degradation.
- A FastAPI backend connecting to PostgreSQL and ChromaDB.
- A local Ollama instance running the Phi-3 model for RAG.
- A React-based web dashboard displaying the network state, alerts, and an AI chat interface.
- Complete air-gapped functionality (Docker Compose deployment with no external network access required post-build).

## OUT OF SCOPE for MVP
- Physical hardware deployment.
- Integration with external enterprise ITSM tools (e.g., ServiceNow, Jira).
- Distributed multi-cluster Kubernetes deployments.
- User authentication and role-based access control (RBAC).
- Dynamic retraining of the XGBoost model in real-time (training is offline/batch for MVP).
