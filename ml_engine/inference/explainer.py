"""
PRAGYA ML Engine — SHAP Explainer
Generates natural-language feature importance explanations for predictions.
Used by the backend RAG service to enrich LLM prompts with signal context.
"""

import json
import pickle
import logging
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import shap

log = logging.getLogger(__name__)

MODEL_DIR = Path(__file__).parent.parent / "models"

# Human-readable metric names for prompt construction
FEATURE_LABELS = {
    "latency_ms_mean": "average latency",
    "latency_ms_max": "peak latency",
    "latency_ms_std": "latency variance",
    "latency_ms_roc": "latency rate-of-change",
    "packet_loss_pct_mean": "average packet loss",
    "packet_loss_pct_max": "peak packet loss",
    "packet_loss_pct_roc": "packet loss rate-of-change",
    "tx_bytes_rate_mean": "transmit throughput",
    "tx_bytes_rate_roc": "throughput rate-of-change",
    "rx_bytes_rate_mean": "receive throughput",
    "tx_errors_rate_mean": "transmit error rate",
    "rx_errors_rate_mean": "receive error rate",
    "cpu_pct_mean": "CPU utilization",
    "mem_bytes_mean": "memory utilization",
}


class SHAPExplainer:
    def __init__(self, risk_model=None, feature_names: list[str] | None = None):
        """
        Args:
            risk_model:    Optional pre-trained XGBoost model. If provided,
                           builds the SHAP explainer directly from it (useful
                           in tests and CI without needing saved .pkl files).
            feature_names: Optional list of feature names. If omitted, loads
                           from the model directory's feature_names.json.
        """
        self.explainer: Optional[shap.TreeExplainer] = None

        if feature_names is not None:
            self.feature_names = feature_names
        else:
            json_path = MODEL_DIR / "feature_names.json"
            if json_path.exists():
                with open(json_path) as f:
                    self.feature_names = json.load(f)
            else:
                self.feature_names = []

        if risk_model is not None:
            # Build explainer directly from the provided model
            try:
                self.explainer = shap.TreeExplainer(risk_model)
                log.info("SHAPExplainer built from provided model.")
            except Exception as exc:
                log.warning("Could not build SHAP explainer from model: %s", exc)
        else:
            self._load()

    def _load(self):
        path = MODEL_DIR / "shap_explainer.pkl"
        if path.exists():
            with open(path, "rb") as f:
                self.explainer = pickle.load(f)
        else:
            log.warning("SHAP explainer not found at %s. Run training first.", path)

    def explain(self, feature_vector: dict, top_n: int = 5) -> dict:
        """
        Generate SHAP-based explanation for a single feature vector.
        Returns:
            {
              "top_features": [{"feature": str, "label": str, "shap_value": float, "value": float}],
              "summary": str  (human-readable text summary)
            }
        """
        if self.explainer is None:
            return self._fallback_explain(feature_vector, top_n)

        # Build ordered feature array
        X = np.array([[feature_vector.get(f, 0.0) for f in self.feature_names]], dtype=np.float32)

        try:
            shap_values = self.explainer.shap_values(X)
            # For binary classifier, shap_values is a list [class0, class1]
            if isinstance(shap_values, list):
                shap_vals = shap_values[1][0]  # class 1 (fault) SHAP values
            else:
                shap_vals = shap_values[0]

            # Sort by absolute SHAP value
            importance = [(name, float(sv), float(feature_vector.get(name, 0)))
                          for name, sv in zip(self.feature_names, shap_vals)]
            importance.sort(key=lambda x: abs(x[1]), reverse=True)
            top = importance[:top_n]

            top_features = [
                {
                    "feature": name,
                    "label": FEATURE_LABELS.get(name, name),
                    "shap_value": sv,
                    "value": val,
                    "direction": "increasing risk" if sv > 0 else "reducing risk"
                }
                for name, sv, val in top
            ]

            summary = self._build_summary(top_features)
            return {"top_features": top_features, "summary": summary}

        except Exception as e:
            log.error("SHAP explain error: %s", e)
            return self._fallback_explain(feature_vector, top_n)

    def _fallback_explain(self, feature_vector: dict, top_n: int) -> dict:
        """Rule-based fallback explanation when SHAP is unavailable."""
        ranked = sorted(
            feature_vector.items(),
            key=lambda kv: abs(float(kv[1])) if isinstance(kv[1], (int, float)) else 0,
            reverse=True
        )[:top_n]

        top_features = [
            {
                "feature": k,
                "label": FEATURE_LABELS.get(k, k),
                "shap_value": 0.0,
                "value": float(v) if isinstance(v, (int, float)) else 0,
                "direction": "elevated"
            }
            for k, v in ranked
        ]
        return {"top_features": top_features, "summary": self._build_summary(top_features)}

    def _build_summary(self, top_features: list[dict]) -> str:
        """Build a natural language summary of top contributing signals."""
        if not top_features:
            return "No significant signal deviations detected."

        lines = []
        for f in top_features[:3]:
            label = f["label"]
            value = f["value"]
            direction = f["direction"]
            lines.append(f"• {label.capitalize()} is {self._format_value(f['feature'], value)} ({direction})")

        return "Key contributing signals:\n" + "\n".join(lines)

    def _format_value(self, feature: str, value: float) -> str:
        if "latency" in feature:
            return f"{value:.1f} ms"
        elif "loss" in feature:
            return f"{value:.2f}%"
        elif "bytes" in feature:
            return f"{value / 1e6:.2f} MB/s"
        elif "cpu" in feature:
            return f"{value:.1f}%"
        else:
            return f"{value:.4f}"
