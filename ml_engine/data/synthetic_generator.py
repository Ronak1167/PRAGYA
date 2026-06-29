"""
PRAGYA ML Engine — Synthetic Training Data Generator
=====================================================
Generates realistic, labeled training data for XGBoost model training
when live Prometheus/PostgreSQL data is unavailable (e.g., first boot,
offline environment, or CI/CD pipeline).

Each fault type has a characteristic telemetry signature based on
the actual containerlab MPLS/FRRouting topology:

  0 = normal          → all metrics baseline
  1 = latency_degradation  → latency spike + RoC
  2 = packet_loss     → loss > 0, throughput drop
  3 = congestion      → tx_bytes near capacity, loss
  4 = bgp_instability → bgp_established=0, latency spike
  5 = mpls_failure    → 100% loss, BGP stays up
  6 = policy_drift    → throughput drops gradually, no loss

Usage:
    from synthetic_generator import generate_synthetic_dataset
    df = generate_synthetic_dataset(n_samples=5000)
    df.to_csv("ml_engine/models/training_data.csv")
"""

import logging
from typing import Optional

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)

# ── Topology nodes in the simulation ─────────────────────────────────────────
NODES = ["p1", "pe1", "pe2", "ce-branch1", "ce-branch2", "ce-dc"]

# ── Fault types matching FAULT_CLASS_MAP in labeler.py ───────────────────────
FAULT_TYPES = {
    0: "normal",
    1: "latency_degradation",
    2: "packet_loss",
    3: "congestion",
    4: "bgp_instability",
    5: "mpls_failure",
    6: "policy_drift",
}

# ── Feature column names (must match PrometheusCollector output) ──────────────
FEATURE_COLUMNS = [
    "latency_ms_mean",
    "latency_ms_max",
    "latency_ms_roc",
    "packet_loss_pct_mean",
    "packet_loss_pct_max",
    "tx_bytes_rate_mean",
    "tx_bytes_rate_roc",
    "rx_bytes_rate_mean",
    "tx_errors_rate_mean",
    "tx_errors_rate_max",
    "cpu_pct_mean",
    "cpu_pct_max",
    "bgp_established",
    "ospf_established",
    "ping_rtt_std",
]


def _baseline(rng: np.random.Generator) -> dict:
    """Generate baseline (normal) telemetry values."""
    return {
        "latency_ms_mean":      rng.uniform(1.5, 8.0),
        "latency_ms_max":       rng.uniform(8.0, 20.0),
        "latency_ms_roc":       rng.uniform(-0.1, 0.1),
        "packet_loss_pct_mean": rng.uniform(0.0, 0.1),
        "packet_loss_pct_max":  rng.uniform(0.0, 0.3),
        "tx_bytes_rate_mean":   rng.uniform(1e6, 10e6),
        "tx_bytes_rate_roc":    rng.uniform(-0.2, 0.2),
        "rx_bytes_rate_mean":   rng.uniform(1e6, 10e6),
        "tx_errors_rate_mean":  rng.uniform(0.0, 0.5),
        "tx_errors_rate_max":   rng.uniform(0.0, 2.0),
        "cpu_pct_mean":         rng.uniform(5.0, 20.0),
        "cpu_pct_max":          rng.uniform(20.0, 40.0),
        "bgp_established":      rng.choice([1, 1, 1, 1, 0], p=[0.97, 0.01, 0.01, 0.005, 0.005]),
        "ospf_established":     rng.choice([8, 8, 8, 6], p=[0.95, 0.025, 0.015, 0.01]),
        "ping_rtt_std":         rng.uniform(0.1, 1.5),
    }


def _apply_fault(baseline: dict, fault_type: int, rng: np.random.Generator) -> dict:
    """Overlay fault-specific anomalies onto baseline metrics."""
    s = dict(baseline)

    if fault_type == 1:  # latency_degradation
        s["latency_ms_mean"]   *= rng.uniform(5, 20)
        s["latency_ms_max"]    *= rng.uniform(10, 50)
        s["latency_ms_roc"]     = rng.uniform(0.6, 1.8)
        s["ping_rtt_std"]       = rng.uniform(5, 25)

    elif fault_type == 2:  # packet_loss
        s["packet_loss_pct_mean"] = rng.uniform(5.0, 35.0)
        s["packet_loss_pct_max"]  = rng.uniform(35.0, 80.0)
        s["tx_bytes_rate_mean"]  *= rng.uniform(0.3, 0.7)
        s["tx_bytes_rate_roc"]    = rng.uniform(-0.8, -0.3)
        s["tx_errors_rate_mean"]  = rng.uniform(50, 500)
        s["tx_errors_rate_max"]   = rng.uniform(500, 2000)
        s["latency_ms_roc"]       = rng.uniform(0.2, 0.8)

    elif fault_type == 3:  # congestion
        s["tx_bytes_rate_mean"]   = rng.uniform(12e6, 24e6)
        s["tx_bytes_rate_roc"]    = rng.uniform(1.5, 4.0)
        s["rx_bytes_rate_mean"]   = rng.uniform(12e6, 24e6)
        s["packet_loss_pct_mean"] = rng.uniform(0.5, 12.0)
        s["packet_loss_pct_max"]  = rng.uniform(5.0, 38.0)
        s["latency_ms_mean"]     *= rng.uniform(1.5, 4.0)
        s["latency_ms_roc"]       = rng.uniform(0.3, 1.0)
        s["cpu_pct_mean"]         = rng.uniform(55, 85)
        s["cpu_pct_max"]          = rng.uniform(85, 100)

    elif fault_type == 4:  # bgp_instability
        s["bgp_established"]      = 0
        s["latency_ms_mean"]     *= rng.uniform(3, 10)
        s["latency_ms_roc"]       = rng.uniform(0.5, 2.0)
        s["packet_loss_pct_mean"] = rng.uniform(10.0, 60.0)
        s["cpu_pct_mean"]         = rng.uniform(40, 75)
        s["cpu_pct_max"]          = rng.uniform(70, 100)
        s["ping_rtt_std"]         = rng.uniform(10, 50)

    elif fault_type == 5:  # mpls_failure
        # Silent: BGP stays UP, but all traffic is black-holed
        s["bgp_established"]      = 1  # BGP session stays established
        s["ospf_established"]     = 8  # OSPF stays up too
        s["packet_loss_pct_mean"] = rng.uniform(80.0, 100.0)
        s["packet_loss_pct_max"]  = 100.0
        s["tx_bytes_rate_mean"]  *= rng.uniform(0.0, 0.05)
        s["tx_bytes_rate_roc"]    = rng.uniform(-3.0, -1.5)
        s["latency_ms_mean"]      = rng.uniform(0.0, 2.0)  # ICMP may not even reach
        s["ping_rtt_std"]         = rng.uniform(0.0, 0.5)

    elif fault_type == 6:  # policy_drift (gradual throttle)
        throttle = rng.uniform(0.01, 0.3)   # 1–30% of normal throughput
        s["tx_bytes_rate_mean"]  *= throttle
        s["tx_bytes_rate_roc"]    = rng.uniform(-1.5, -0.5)
        s["rx_bytes_rate_mean"]  *= throttle
        # No packet loss, normal latency — the subtle differentiator
        s["packet_loss_pct_mean"] = rng.uniform(0.0, 0.2)
        s["latency_ms_roc"]       = rng.uniform(-0.05, 0.05)

    return s


def generate_synthetic_dataset(
    n_samples: int = 8000,
    seed: int = 42,
    class_weights: Optional[dict] = None,
) -> pd.DataFrame:
    """
    Generate a synthetic training dataset with realistic fault signatures.

    Args:
        n_samples:     Total number of rows to generate
        seed:          RNG seed for reproducibility
        class_weights: Dict mapping fault_type_code → relative weight.
                       Default gives 40% normal, 10% each fault.

    Returns:
        DataFrame with feature columns + 'fault_type_code', 'fault_type',
        'is_fault', 'node', 'risk_label' columns.
    """
    rng = np.random.default_rng(seed)

    if class_weights is None:
        class_weights = {
            0: 0.40,   # normal (majority class)
            1: 0.10,   # latency degradation
            2: 0.10,   # packet loss
            3: 0.10,   # congestion
            4: 0.10,   # bgp instability
            5: 0.10,   # mpls failure
            6: 0.10,   # policy drift
        }

    total_weight = sum(class_weights.values())
    probs = [class_weights[k] / total_weight for k in sorted(class_weights)]
    fault_codes = rng.choice(sorted(class_weights.keys()), size=n_samples, p=probs)
    nodes = rng.choice(NODES, size=n_samples)

    records = []
    for fault_type_code, node in zip(fault_codes, nodes):
        base = _baseline(rng)
        row = _apply_fault(base, int(fault_type_code), rng)

        # Add small per-node variance (PE routers handle more traffic)
        if node in ("p1", "pe1", "pe2"):
            row["tx_bytes_rate_mean"] *= rng.uniform(1.5, 3.0)
            row["cpu_pct_mean"] *= rng.uniform(1.2, 1.8)

        # Add small gaussian noise to all float features
        for key in FEATURE_COLUMNS:
            if key in ("bgp_established", "ospf_established"):
                continue
            row[key] = max(0.0, row[key] * rng.normal(1.0, 0.05))

        row["fault_type_code"] = int(fault_type_code)
        row["fault_type"]      = FAULT_TYPES[int(fault_type_code)]
        row["is_fault"]        = 1 if fault_type_code > 0 else 0
        row["node"]            = node
        # Risk label: 0=low(<0.3), 1=medium(0.3-0.6), 2=high(>0.6)
        row["risk_label"]      = 0 if fault_type_code == 0 else (
                                 1 if fault_type_code in (1, 6) else 2
                                 )
        records.append(row)

    df = pd.DataFrame(records)
    df = df.set_index("node")
    log.info(
        "Generated %d synthetic samples: %s",
        len(df),
        df["fault_type"].value_counts().to_dict(),
    )
    return df


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)
    out = "ml_engine/models/training_data_synthetic.csv"
    df = generate_synthetic_dataset(n_samples=10000)
    df.to_csv(out)
    print(f"Saved {len(df)} rows to {out}")
    print(df["fault_type"].value_counts())
