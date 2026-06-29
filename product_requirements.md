# Product Requirements Document (Extended)

## 1. Problem Statement
NOC tools are traditionally reactive, alerting operators only after an issue has occurred. Furthermore, in air-gapped environments, cloud-based AI and telemetry analysis tools are unsuitable due to strict security requirements.

## 2. Target Audience
- **NOC Operators**: Monitor network health and react to alerts. Need clear, explainable insights.
- **Network Engineers**: Diagnose complex network issues (e.g., BGP route flapping, OSPF convergence). Need deep technical context.
- **Administrators**: Manage the deployment and ensure the system remains fully air-gapped and secure.

## 3. Core Capabilities
1. **Telemetry Ingestion**: Collect and standardize metrics (utilization, latency, jitter, packet loss, BGP/OSPF events).
2. **Risk Prediction**: Predict network degradation (e.g., MPLS/SD-WAN issues) before service impact.
3. **Incident Explanation**: Provide natural language explanations of predicted risks and anomalies.
4. **Local RAG (Retrieval-Augmented Generation)**: Allow querying against historical incidents and runbooks securely.
5. **Offline AI Copilot**: Assist operators with troubleshooting steps without any internet access.
6. **NOC Dashboard**: A unified UI for alerts, predictions, and chat interfaces.

## 4. Success Metrics
- **Prediction Accuracy**: >85% precision and recall on simulated network degradations.
- **Lead Time Before Impact**: Ability to predict issues at least 5-15 minutes prior to critical impact.
- **Explanation Quality**: Subjective rating by Network Engineers on the usefulness of LLM-generated insights.
- **Zero Outbound Dependency**: 100% of operations, including inference and storage, must run locally.
