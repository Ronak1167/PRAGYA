# Environment and DevOps

## 1. Deployment Model
PRAGYA is designed strictly for air-gapped environments. The entire application stack is containerized and orchestrated via Docker Compose.

## 2. Artifact Packaging
To deploy in an air-gapped network:
1. All Docker images are built in a connected environment.
2. Images are exported to tarballs (`docker save`).
3. Model weights (XGBoost `.json`/`.pkl` and Phi-3 `.gguf`) are downloaded and bundled.
4. The package is transferred via secure media to the air-gapped environment.
5. Images are loaded (`docker load`) and brought up using `docker-compose up -d`.

## 3. Container Services
- `clab`: Containerlab runtime
- `prometheus`: Telemetry database
- `postgres`: Relational database
- `backend`: FastAPI server
- `ml-engine`: XGBoost prediction worker
- `ollama`: LLM server hosting Phi-3
- `frontend`: Nginx serving the React build

## 4. Resource Requirements (Minimum)
- CPU: 8 Cores (Required for smooth LLM inference without GPU, though GPU is preferred)
- RAM: 16 GB (Phi-3 requires ~4GB, Prometheus + DB + Simulation ~8GB)
- Disk: 50 GB (To store models and historical telemetry)
