"""
PRAGYA ML Engine — Real-Time Predictor
Runs continuously, fetching latest telemetry from Prometheus every N seconds,
applying XGBoost to generate risk scores, and writing results to PostgreSQL.
"""

import os
import sys
import json
import pickle
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import psycopg2
import psycopg2.extras
from prometheus_client import start_http_server, Counter, Gauge, Histogram

sys.path.insert(0, str(Path(__file__).parent.parent))
from data.collector import PrometheusCollector

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%SZ"
)
log = logging.getLogger("predictor")

# ── Config ─────────────────────────────────────────────────
MODEL_DIR = Path(__file__).parent.parent / "models"
POSTGRES_URL = os.environ.get("POSTGRES_URL", "postgresql://pragya:pragya_secret@localhost:5432/pragya")
PROMETHEUS_URL = os.environ.get("PROMETHEUS_URL", "http://localhost:9090")
RISK_THRESHOLD = float(os.environ.get("RISK_THRESHOLD", "0.65"))
INTERVAL_SECS = int(os.environ.get("PREDICTION_INTERVAL", "30"))

# ── Prometheus metrics ─────────────────────────────────────
predictions_total = Counter("pragya_predictions_total", "Total predictions made")
high_risk_total = Counter("pragya_high_risk_predictions_total", "High risk predictions")
risk_score_gauge = Gauge("pragya_risk_score", "Current risk score", ["node"])
inference_latency = Histogram("pragya_inference_latency_seconds", "Inference latency")

FAULT_TYPE_NAMES = {
    0: "normal",
    1: "latency_degradation",
    2: "packet_loss",
    3: "congestion",
    4: "bgp_instability",
    5: "mpls_failure",
    6: "policy_drift",
}


class Predictor:
    def __init__(self):
        self.risk_model = self._load("xgb_risk.pkl")
        self.fault_model = self._load("xgb_fault.pkl")
        with open(MODEL_DIR / "feature_names.json") as f:
            self.feature_cols = json.load(f)
        
        # Load SHAP Explainer (import relative to parent package root)
        _ml_root = str(Path(__file__).parent.parent)
        if _ml_root not in sys.path:
            sys.path.insert(0, _ml_root)
        from inference.explainer import SHAPExplainer
        self.explainer = SHAPExplainer()

        self.collector = PrometheusCollector(PROMETHEUS_URL)
        self.conn = self._connect_db()
        self._ensure_schema()
        log.info("Predictor initialized. Threshold=%.2f, Interval=%ds",
                 RISK_THRESHOLD, INTERVAL_SECS)

    def _load(self, filename: str):
        path = MODEL_DIR / filename
        if not path.exists():
            log.warning("Model %s not found — running training with synthetic data first...", filename)
            self._run_training()
        if not path.exists():
            raise FileNotFoundError(
                f"Model still missing after training: {path}. "
                "Check ml_engine logs for training errors."
            )
        with open(path, "rb") as f:
            return pickle.load(f)

    @staticmethod
    def _run_training():
        """Run training/train_xgboost.py in-process to generate models."""
        import subprocess
        training_script = Path(__file__).parent.parent / "training" / "train_xgboost.py"
        log.info("Auto-training models from %s ...", training_script)
        result = subprocess.run(
            [sys.executable, str(training_script)],
            capture_output=False,
            timeout=300,
        )
        if result.returncode != 0:
            log.error("Training script exited with code %d", result.returncode)
        else:
            log.info("Training complete.")

    def _connect_db(self) -> psycopg2.extensions.connection:
        for attempt in range(10):
            try:
                conn = psycopg2.connect(POSTGRES_URL)
                log.info("Connected to PostgreSQL.")
                return conn
            except Exception as e:
                log.warning("DB connection attempt %d failed: %s. Retrying...", attempt + 1, e)
                time.sleep(5)
        raise RuntimeError("Could not connect to PostgreSQL after 10 attempts.")

    def _ensure_schema(self):
        with self.conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS predictions (
                    id SERIAL PRIMARY KEY,
                    node TEXT NOT NULL,
                    risk_score FLOAT NOT NULL,
                    fault_type TEXT NOT NULL,
                    fault_type_code INT NOT NULL,
                    confidence FLOAT NOT NULL,
                    time_to_impact_seconds INT,
                    feature_snapshot JSONB,
                    top_features JSONB,
                    status TEXT DEFAULT 'active',
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
                CREATE INDEX IF NOT EXISTS idx_predictions_node_ts
                    ON predictions (node, created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_predictions_status
                    ON predictions (status, risk_score DESC);
            """)
        self.conn.commit()
        log.info("Database schema verified.")

    def predict(self, df: pd.DataFrame) -> list[dict]:
        """Run inference on a feature DataFrame. Returns list of prediction dicts."""
        results = []
        available_cols = [c for c in self.feature_cols if c in df.columns]
        missing = [c for c in self.feature_cols if c not in df.columns]
        if missing:
            log.debug("Missing features (filling 0): %s", missing[:5])

        X_df = df.reindex(columns=self.feature_cols, fill_value=0.0)
        X = X_df.values.astype(np.float32)

        risk_proba = self.risk_model.predict_proba(X)[:, 1]
        fault_proba = self.fault_model.predict_proba(X)
        fault_types = np.argmax(fault_proba, axis=1)
        fault_confidence = np.max(fault_proba, axis=1)

        for i, (node, row) in enumerate(df.iterrows()):
            risk = float(risk_proba[i])
            fault_code = int(fault_types[i])
            confidence = float(fault_confidence[i])

            # Estimate time-to-impact using latency RoC
            tti = self._estimate_tti(row, risk)

            # SHAP explanation for this feature vector
            explanation = self.explainer.explain(row.to_dict(), top_n=5)

            result = {
                "node": str(node),
                "risk_score": round(risk, 4),
                "fault_type": FAULT_TYPE_NAMES.get(fault_code, "unknown"),
                "fault_type_code": fault_code,
                "confidence": round(confidence, 4),
                "time_to_impact_seconds": tti,
                "feature_snapshot": row.to_dict(),
                "top_features": explanation.get("top_features", []),
                "explanation_summary": explanation.get("summary", ""),
            }
            results.append(result)

            risk_score_gauge.labels(node=str(node)).set(risk)

        return results

    def _estimate_tti(self, features: pd.Series, risk_score: float) -> int:
        """
        Estimate time-to-impact in seconds based on rate-of-change of key metrics.
        Higher RoC + higher risk → shorter TTI.
        """
        latency_roc = abs(float(features.get("latency_ms_roc", 0)))
        loss_roc = abs(float(features.get("packet_loss_pct_roc", 0)))

        # Heuristic model: base TTI inversely proportional to risk and RoC
        base_tti = 900  # 15 minutes at low risk
        roc_factor = 1 + (latency_roc * 5 + loss_roc * 10)
        risk_factor = max(risk_score, 0.01)
        tti = int(base_tti / (roc_factor * risk_factor))
        return max(30, min(tti, 900))  # Clamp between 30s and 15min

    def write_predictions(self, predictions: list[dict]):
        """Persist high-risk predictions to PostgreSQL."""
        high_risk = [p for p in predictions if p["risk_score"] >= RISK_THRESHOLD]

        if not high_risk:
            return

        try:
            with self.conn.cursor() as cur:
                for p in high_risk:
                    cur.execute("""
                        INSERT INTO predictions
                            (node, risk_score, fault_type, fault_type_code,
                             confidence, time_to_impact_seconds,
                             feature_snapshot, top_features, status)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'active')
                    """, (
                        p["node"], p["risk_score"], p["fault_type"],
                        p["fault_type_code"], p["confidence"],
                        p["time_to_impact_seconds"],
                        json.dumps({k: v for k, v in p["feature_snapshot"].items()
                                    if isinstance(v, (int, float))}),
                        json.dumps(p.get("top_features", [])),
                    ))
                    high_risk_total.inc()
            self.conn.commit()
            log.info("Wrote %d high-risk predictions (with SHAP) to DB.", len(high_risk))
        except Exception as e:
            log.error("Failed to write predictions: %s", e)
            self.conn.rollback()

    def run_once(self):
        """Execute one prediction cycle."""
        with inference_latency.time():
            df = self.collector.get_feature_window(window_minutes=15)

        if df.empty:
            log.warning("No telemetry data available. Skipping.")
            return []

        predictions = self.predict(df)
        predictions_total.inc(len(predictions))
        self.write_predictions(predictions)

        for p in predictions:
            level = "⚠ HIGH RISK" if p["risk_score"] >= RISK_THRESHOLD else "OK"
            log.info("[%s] %s | risk=%.3f | type=%s | TTI=%ds | conf=%.2f",
                     level, p["node"], p["risk_score"], p["fault_type"],
                     p["time_to_impact_seconds"], p["confidence"])

        return predictions

    def run_forever(self):
        """Main inference loop."""
        log.info("Starting prediction loop (interval=%ds)...", INTERVAL_SECS)
        start_http_server(9274)  # Expose /metrics for Prometheus
        log.info("Metrics server started on :9274")

        while True:
            try:
                self.run_once()
            except Exception as e:
                log.error("Prediction cycle error: %s", e)
                # Reconnect DB if connection lost
                try:
                    self.conn = self._connect_db()
                except Exception:
                    pass
            time.sleep(INTERVAL_SECS)


if __name__ == "__main__":
    # Wait for models to exist (they may be written by the Dockerfile training step)
    max_wait = 300
    waited = 0
    while not (MODEL_DIR / "xgb_risk.pkl").exists() and waited < max_wait:
        log.info("Waiting for model files in %s ... (%ds elapsed)", MODEL_DIR, waited)
        time.sleep(10)
        waited += 10

    predictor = Predictor()
    predictor.run_forever()
