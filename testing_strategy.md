# Testing Strategy

## 1. Component Testing
- **Backend (FastAPI)**: Pytest for API endpoints. Mock the database and LLM responses to ensure business logic holds.
- **Frontend (React)**: Jest and React Testing Library for UI components and state management.

## 2. Integration Testing
- Test the data pipeline: Ensure data flows correctly from Containerlab -> Telegraf -> Prometheus -> FastAPI.
- RAG Pipeline Test: Assert that specific queries return expected documents from ChromaDB before sending to the LLM.

## 3. Network Simulation Testing
- **Baseline Test**: Run topology for 1 hour with normal traffic; assert Risk Score remains < 0.3.
- **Fault Test**: Inject a 50ms delay on a core link. Assert Risk Score climbs > 0.7 and an Alert is generated within 3 minutes.
- **Convergence Test**: Bring down a BGP peer. Assert that the AI Copilot correctly identifies the downed peer based on telemetry.

## 4. Air-Gap Validation
- Run the full suite on a machine with all network interfaces (except loopback and docker bridge) disabled.
- Verify no errors related to fetching external resources (e.g., CDN fonts, cloud APIs, package downloads).
