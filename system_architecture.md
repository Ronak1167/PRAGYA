# System Architecture

## 1. High-Level Components
1. **Network Simulation Layer**: Containerlab orchestration running FRRouting nodes to simulate the air-gapped environment.
2. **Telemetry Pipeline**: 
   - Telegraf (Agent) -> Prometheus (Time-Series Data)
   - Logstash/Fluentd -> PostgreSQL (Event Data)
3. **Data Store**: 
   - PostgreSQL (Relational metadata and alert logs)
   - Prometheus (Metrics)
   - ChromaDB (Vector store for RAG)
4. **Prediction Engine**: Python service running XGBoost to evaluate telemetry windows and output risk scores.
5. **AI/RAG Layer**: 
   - Ollama hosting the Phi-3 model for local inference.
   - FastAPI middleware to orchestrate prompt construction, ChromaDB retrieval, and LLM querying.
6. **Frontend**: React-based NOC Dashboard.

## 2. Detailed Data Flow
1. **Simulation**: Containerlab generates traffic and routing events. Faults are injected.
2. **Collection**: Telegraf scrapes interfaces and pushes to Prometheus.
3. **Prediction**: A CRON/streaming job fetches the last 5 minutes of Prometheus data, feeds it to XGBoost, and generates a Risk Score.
4. **Storage**: If Risk > Threshold, an Alert is written to PostgreSQL.
5. **Notification**: The React Dashboard polls/subscribes to FastAPI for new Alerts.
6. **Interaction**: User clicks "Analyze". FastAPI queries Prometheus for context, queries ChromaDB for runbooks, builds a prompt, and queries Ollama (Phi-3). The response is streamed back to the UI.

## 3. Security Boundary
The entire stack runs within a Docker Compose network with no external egress, ensuring complete compliance with air-gapped requirements.
