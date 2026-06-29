# Information Architecture

## 1. Dashboard Structure
- **Global Overview**: High-level map/graph of the network topology with health indicators (Green/Yellow/Red).
- **Active Predictions**: List of predicted issues sorted by Risk Score and Time-to-Impact.
- **Telemetry Explorer**: Time-series charts for utilization, latency, jitter, and packet loss.
- **AI Copilot Panel**: A persistent chat window for querying the Phi-3 LLM.

## 2. RAG Knowledge Base (ChromaDB)
- **Runbooks**: Standard Operating Procedures (SOPs) for handling network anomalies.
- **Past Incidents**: Historical data on previous outages and their resolutions.
- **Device Configurations**: Baseline configurations for reference during troubleshooting.

## 3. Relational Data (PostgreSQL)
- **Topology Metadata**: Nodes, interfaces, and expected baseline metrics.
- **Alert History**: Log of past predictions, actual outcomes (true/false positive), and user feedback.

## 4. Telemetry Data
- **Time-Series**: Stored in Prometheus, queried by Grafana/FastAPI.
- **Events**: BGP/OSPF state changes and syslog messages.
