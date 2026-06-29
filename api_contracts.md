# API Contracts

## Base URL: `/api/v1`

### 1. Predictions API
**Endpoint:** `GET /predictions/active`
**Description:** Fetch all active network predictions exceeding the risk threshold.
**Response:**
```json
{
  "predictions": [
    {
      "id": "uuid",
      "node": "router-core-01",
      "risk_score": 0.89,
      "time_to_impact": 300,
      "issue_type": "high_latency_mpls",
      "confidence": 0.92
    }
  ]
}
```

### 2. Copilot Query API
**Endpoint:** `POST /copilot/query`
**Description:** Send a query to the local LLM, augmented by ChromaDB.
**Request:**
```json
{
  "query": "Why is router-core-01 showing a high risk score?",
  "context_prediction_id": "uuid"
}
```
**Response:**
```json
{
  "response": "Based on telemetry, latency has spiked by 40% in the last 3 minutes. According to the runbook 'MPLS Degradation', this usually precedes a BGP session drop. I recommend checking the link to router-edge-02.",
  "sources": ["runbook_mpls_degradation.md"]
}
```

### 3. Telemetry Snapshot API
**Endpoint:** `GET /telemetry/snapshot/{node_id}`
**Description:** Get recent metrics for UI rendering.
**Response:**
```json
{
  "node_id": "router-core-01",
  "metrics": {
    "latency_ms": [45, 46, 50, 85, 90],
    "packet_loss_pct": [0, 0, 0.1, 0.5, 1.2]
  }
}
```
