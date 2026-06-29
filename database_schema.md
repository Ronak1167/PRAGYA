# Database Schema

## PostgreSQL Schema

### Table: `nodes`
- `node_id` (UUID, Primary Key)
- `hostname` (String)
- `role` (String - e.g., 'core', 'edge')
- `ip_address` (String)

### Table: `predictions`
- `prediction_id` (UUID, Primary Key)
- `timestamp` (Timestamp)
- `node_id` (Foreign Key -> nodes)
- `risk_score` (Float, 0.0 to 1.0)
- `time_to_impact_seconds` (Integer)
- `predicted_issue_type` (String - e.g., 'bgp_flap', 'congestion')
- `confidence` (Float)

### Table: `alerts`
- `alert_id` (UUID, Primary Key)
- `prediction_id` (Foreign Key -> predictions)
- `status` (String - 'active', 'resolved', 'false_positive')
- `acknowledged_by` (String)
- `resolution_notes` (Text)

## ChromaDB Schema (Vector Store)

### Collection: `runbooks`
- `id` (String - Document ID)
- `embedding` (Vector generated locally)
- `metadatas` (Dict - `{"author": "NOC", "category": "BGP", "tags": ["routing", "flap"]}`)
- `documents` (Text - The actual runbook content)

### Collection: `past_incidents`
- `id` (String - Incident ID)
- `embedding` (Vector)
- `metadatas` (Dict - `{"severity": "high", "resolution_date": "2025-01-01"}`)
- `documents` (Text - Post-mortem reports)
