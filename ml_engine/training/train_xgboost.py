"""
PRAGYA ML Engine — XGBoost Risk Classifier Training
Trains a binary risk classifier and a multi-class fault type classifier.
Outputs:
  - models/xgb_risk.pkl     (binary: normal vs fault)
  - models/xgb_fault.pkl    (multi-class: fault type)
  - models/feature_names.json
"""

import os
import sys
import json
import pickle
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_score
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import (
    classification_report, roc_auc_score,
    confusion_matrix, precision_recall_curve, auc
)
import shap

sys.path.insert(0, str(Path(__file__).parent.parent))
from data.collector import PrometheusCollector
from data.labeler import build_training_dataset
from data.synthetic_generator import generate_synthetic_dataset, FEATURE_COLUMNS

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("train-xgboost")

MODEL_DIR = Path(__file__).parent.parent / "models"
MODEL_DIR.mkdir(exist_ok=True)

POSTGRES_URL = os.environ.get("POSTGRES_URL", "postgresql://pragya:pragya_secret@localhost:5432/pragya")
PROMETHEUS_URL = os.environ.get("PROMETHEUS_URL", "http://localhost:9090")


def load_or_generate_data() -> pd.DataFrame:
    """
    Data loading priority:
    1. Cached CSV (training_data.csv) — fastest, used in CI
    2. Prometheus + PostgreSQL labels — real data from simulation
    3. Synthetic generator — always available, offline-safe fallback
    """
    cache_path = MODEL_DIR / "training_data.csv"

    if cache_path.exists():
        log.info("Loading cached training data from %s", cache_path)
        df = pd.read_csv(cache_path, index_col="node")
        log.info("Loaded %d rows, columns: %s", len(df), list(df.columns))
        return df

    log.info("Attempting to load data from Prometheus (%s)...", PROMETHEUS_URL)
    try:
        collector = PrometheusCollector(PROMETHEUS_URL)
        end = datetime.now(timezone.utc)
        start = end - timedelta(hours=48)
        df = build_training_dataset(
            prometheus_collector=collector,
            start=start, end=end,
            step_minutes=5, db_url=POSTGRES_URL
        )
        if not df.empty:
            df.to_csv(cache_path)
            log.info("Saved %d real rows to %s", len(df), cache_path)
            return df
        log.warning("Prometheus returned empty dataset — falling back to synthetic data.")
    except Exception as exc:
        log.warning("Prometheus/DB unavailable (%s) — using synthetic data.", exc)

    log.info("Generating synthetic training data (10 000 samples, 7 fault classes)...")
    df = generate_synthetic_dataset(n_samples=10_000, seed=42)
    df.to_csv(cache_path)
    log.info("Synthetic data saved to %s", cache_path)
    return df


def _generate_synthetic_data(n_samples: int = 5000) -> pd.DataFrame:
    """
    Generate synthetic training data for demo purposes.
    Simulates realistic network telemetry patterns with injected anomalies.
    """
    np.random.seed(42)
    rng = np.random.default_rng(42)

    records = []
    nodes = ["pe1", "pe2", "p1", "ce-branch1", "ce-branch2", "ce-dc"]

    for _ in range(n_samples):
        is_fault = rng.random() < 0.3
        fault_class = int(rng.integers(1, 7)) if is_fault else 0
        severity = int(rng.integers(1, 5)) if is_fault else 0

        # Normal baseline values
        base_latency = rng.normal(15, 3)
        base_loss = max(0, rng.normal(0.1, 0.05))
        base_jitter = rng.normal(2, 0.5)
        base_tx = rng.normal(5e6, 1e6)

        # Fault multipliers
        if is_fault:
            latency_mult = rng.uniform(3, 20) if fault_class in [1, 3, 6] else 1.0
            loss_mult = rng.uniform(10, 50) if fault_class in [2, 3, 6] else 1.0
            bw_mult = rng.uniform(0.1, 0.5) if fault_class == 4 else 1.0
        else:
            latency_mult = loss_mult = bw_mult = 1.0

        rec = {
            "node": rng.choice(nodes),
            "latency_ms_mean": base_latency * latency_mult,
            "latency_ms_max": base_latency * latency_mult * rng.uniform(1.2, 2.0),
            "latency_ms_std": base_latency * latency_mult * rng.uniform(0.1, 0.4),
            "latency_ms_roc": (latency_mult - 1) * rng.uniform(0.5, 1.5),
            "packet_loss_pct_mean": base_loss * loss_mult,
            "packet_loss_pct_max": base_loss * loss_mult * rng.uniform(1.5, 3),
            "packet_loss_pct_std": base_loss * loss_mult * 0.3,
            "packet_loss_pct_roc": (loss_mult - 1) * rng.uniform(0.3, 1),
            "tx_bytes_rate_mean": base_tx * bw_mult,
            "tx_bytes_rate_max": base_tx * bw_mult * rng.uniform(1.1, 1.5),
            "tx_bytes_rate_std": base_tx * bw_mult * 0.2,
            "tx_bytes_rate_roc": (bw_mult - 1) * rng.uniform(0.2, 0.8),
            "rx_bytes_rate_mean": base_tx * bw_mult * 0.8,
            "rx_bytes_rate_max": base_tx * bw_mult * 0.8 * rng.uniform(1.1, 1.5),
            "rx_bytes_rate_std": base_tx * 0.15,
            "tx_errors_rate_mean": rng.exponential(0.1) * (5 if is_fault else 1),
            "rx_errors_rate_mean": rng.exponential(0.1) * (5 if is_fault else 1),
            "cpu_pct_mean": rng.normal(20, 5) * (1.5 if is_fault else 1),
            "mem_bytes_mean": rng.normal(200e6, 20e6),
            "is_fault": is_fault,
            "fault_class": fault_class,
            "severity_level": severity,
            "window_minutes": 15,
        }
        records.append(rec)

    df = pd.DataFrame(records)
    df.set_index("node", inplace=True)
    return df


def get_feature_cols(df: pd.DataFrame) -> list[str]:
    # Exclude all label, target, and metadata columns — regardless of generator version
    exclude = {
        "is_fault", "fault_class", "fault_type_code", "fault_type",
        "severity_level", "severity", "risk_label",
        "window_minutes", "timestamp", "window_end_ts",
    }
    return [
        c for c in df.columns
        if c not in exclude and df[c].dtype in (float, int, "float64", "int64", "float32", "int32")
    ]


def train_binary_risk_model(df: pd.DataFrame, feature_cols: list[str]) -> xgb.XGBClassifier:
    """Train binary classifier: normal (0) vs any fault (1)."""
    log.info("Training binary risk classifier...")
    X = df[feature_cols].values
    y = df["is_fault"].astype(int).values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    scale_pos_weight = (y == 0).sum() / max((y == 1).sum(), 1)

    model = xgb.XGBClassifier(
        n_estimators=300,
        max_depth=6,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        scale_pos_weight=scale_pos_weight,
        eval_metric="auc",
        use_label_encoder=False,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(
        X_train, y_train,
        eval_set=[(X_test, y_test)],
        verbose=False,
    )

    y_pred = model.predict(X_test)
    y_prob = model.predict_proba(X_test)[:, 1]

    log.info("Binary classifier results:")
    log.info("\n%s", classification_report(y_test, y_pred, target_names=["Normal", "Fault"]))
    log.info("ROC-AUC: %.4f", roc_auc_score(y_test, y_prob))

    precision, recall, _ = precision_recall_curve(y_test, y_prob)
    log.info("PR-AUC: %.4f", auc(recall, precision))

    return model


def train_fault_type_model(df: pd.DataFrame, feature_cols: list[str]) -> xgb.XGBClassifier:
    """Train multi-class classifier for fault type identification."""
    log.info("Training fault type classifier...")
    fault_df = df.copy()

    # Support both synthetic_generator output (fault_type_code) and legacy labeler (fault_class)
    label_col = "fault_type_code" if "fault_type_code" in fault_df.columns else "fault_class"
    if label_col not in fault_df.columns:
        raise ValueError(
            f"No fault label column found in DataFrame. "
            f"Expected 'fault_type_code' or 'fault_class'. Columns: {list(fault_df.columns)}"
        )

    X = fault_df[feature_cols].values
    y = fault_df[label_col].values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    model = xgb.XGBClassifier(
        n_estimators=300,
        max_depth=6,
        learning_rate=0.05,
        objective="multi:softprob",
        num_class=7,
        eval_metric="mlogloss",
        use_label_encoder=False,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(
        X_train, y_train,
        eval_set=[(X_test, y_test)],
        verbose=False,
    )

    y_pred = model.predict(X_test)
    fault_names = ["normal", "high_latency", "packet_loss",
                   "corruption", "bandwidth_limit", "bgp_down", "link_down"]
    log.info("Fault type classifier results:")
    log.info("\n%s", classification_report(y_test, y_pred,
                                           target_names=fault_names, zero_division=0))
    return model


def main():
    df = load_or_generate_data()
    feature_cols = get_feature_cols(df)
    log.info("Features: %d | Samples: %d | Fault rate: %.1f%%",
             len(feature_cols), len(df), df["is_fault"].mean() * 100)

    # Train models
    risk_model = train_binary_risk_model(df, feature_cols)
    fault_model = train_fault_type_model(df, feature_cols)

    # Save models
    with open(MODEL_DIR / "xgb_risk.pkl", "wb") as f:
        pickle.dump(risk_model, f)
    log.info("Saved risk model → %s", MODEL_DIR / "xgb_risk.pkl")

    with open(MODEL_DIR / "xgb_fault.pkl", "wb") as f:
        pickle.dump(fault_model, f)
    log.info("Saved fault model → %s", MODEL_DIR / "xgb_fault.pkl")

    # Save feature names for inference
    with open(MODEL_DIR / "feature_names.json", "w") as f:
        json.dump(feature_cols, f, indent=2)
    log.info("Saved feature names → %s", MODEL_DIR / "feature_names.json")

    # Generate and save SHAP explainer
    log.info("Computing SHAP explainer (this may take a moment)...")
    X_sample = df[feature_cols].values[:500]
    explainer = shap.TreeExplainer(risk_model)
    with open(MODEL_DIR / "shap_explainer.pkl", "wb") as f:
        pickle.dump(explainer, f)
    log.info("Saved SHAP explainer → %s", MODEL_DIR / "shap_explainer.pkl")

    log.info("✓ Training complete.")


if __name__ == "__main__":
    main()
