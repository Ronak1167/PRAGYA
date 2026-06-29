FROM python:3.11-slim

WORKDIR /app

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Create models directory
RUN mkdir -p /app/models

# Write entrypoint that trains if models are missing, then runs predictor
RUN cat > /app/entrypoint.sh << 'EOF'
#!/bin/sh
set -e
MODEL_FILE="/app/models/xgb_risk.pkl"
if [ ! -f "$MODEL_FILE" ]; then
    echo "[PRAGYA] Models not found. Training with synthetic data (this takes ~60s)..."
    cd /app && python training/train_xgboost.py
    echo "[PRAGYA] Training complete."
else
    echo "[PRAGYA] Models found at $MODEL_FILE — skipping training."
fi
echo "[PRAGYA] Starting predictor..."
exec python inference/predictor.py
EOF

RUN chmod +x /app/entrypoint.sh

CMD ["/app/entrypoint.sh"]
