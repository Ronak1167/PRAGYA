# User Stories and Acceptance Criteria

## User Story 1: Proactive Issue Detection
**As a** NOC Operator,
**I want** to see predicted network degradation alerts on my dashboard,
**So that** I can take action before the network goes down.

**Acceptance Criteria:**
- The dashboard displays a "Risk Score" for critical network paths.
- Alerts are generated with a "Time-to-Impact" estimate.
- Alerts include a confidence score (e.g., 90% confidence).

## User Story 2: Explainable AI Insights
**As a** Network Engineer,
**I want** to ask the system why a specific alert was generated,
**So that** I can understand the underlying cause (e.g., specific BGP event or latency spike).

**Acceptance Criteria:**
- The UI includes a chat interface.
- The AI responds with an explanation based on actual telemetry data.
- The response is generated locally without cloud API calls.

## User Story 3: Air-Gapped Troubleshooting
**As an** Administrator,
**I want** the AI copilot to reference local runbooks,
**So that** it can provide relevant mitigation steps without internet access.

**Acceptance Criteria:**
- ChromaDB is pre-loaded with local runbook documents.
- The AI includes citations from local runbooks in its responses.

## User Story 4: Network Simulation for Testing
**As a** Developer/Tester,
**I want** to simulate network topologies and faults,
**So that** I can train and validate the predictive models.

**Acceptance Criteria:**
- Containerlab successfully deploys a multi-node topology with FRRouting.
- Faults (e.g., link delay, packet drop) can be injected via scripts.
