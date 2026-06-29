"""
PRAGYA ML Engine — Prometheus Data Collector
Fetches windowed telemetry metrics from Prometheus HTTP API and returns
a structured DataFrame ready for XGBoost feature engineering.
"""

import os
import logging
import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone
from typing import Optional

log = logging.getLogger(__name__)

PROMETHEUS_URL = os.environ.get("PROMETHEUS_URL", "http://localhost:9090")

# ── Metric definitions ─────────────────────────────────────────────────────────
# Each entry: (metric_name, promql_query, node_label_key)
METRICS = [
    # Ping latency (ms) per target
    ("latency_ms", 'ping_average_response_ms', "url"),
    # Packet loss percentage
    ("packet_loss_pct", 'ping_percent_packet_loss', "url"),
    # Network interface TX rate (bytes/s) - filter by interface="eth1"
    ("tx_bytes_rate", 'rate(net_bytes_sent{interface="eth1"}[2m])', "container_name"),
    # Network interface RX rate (bytes/s) - filter by interface="eth1"
    ("rx_bytes_rate", 'rate(net_bytes_recv{interface="eth1"}[2m])', "container_name"),
    # Interface errors
    ("tx_errors_rate", 'rate(net_err_out{interface="eth1"}[2m])', "container_name"),
    ("rx_errors_rate", 'rate(net_err_in{interface="eth1"}[2m])', "container_name"),
    # Container CPU utilization
    ("cpu_pct", 'rate(container_cpu_usage_seconds_total[2m]) * 100', "container_name"),
    # Container memory usage
    ("mem_bytes", 'container_memory_usage_bytes', "container_name"),
]

ROUTER_NODES = ["pe1", "pe2", "p1", "ce-branch1", "ce-branch2", "ce-dc"]


class PrometheusCollector:
    """Query Prometheus and return feature DataFrames."""

    def __init__(self, url: str = PROMETHEUS_URL):
        self.url = url.rstrip("/")
        self.session = requests.Session()
        self.session.headers["Accept"] = "application/json"

    def _query_range(self, query: str, start: datetime, end: datetime,
                     step: str = "15s") -> list[dict]:
        """Execute a range query and return parsed result list."""
        params = {
            "query": query,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "step": step,
        }
        try:
            r = self.session.get(f"{self.url}/api/v1/query_range", params=params, timeout=15)
            r.raise_for_status()
            data = r.json()
            if data["status"] != "success":
                log.warning("Prometheus query returned non-success: %s", data)
                return []
            return data["data"]["result"]
        except Exception as e:
            log.error("Prometheus query failed for '%s': %s", query[:60], e)
            return []

    def _query_instant(self, query: str) -> list[dict]:
        """Execute an instant query."""
        try:
            r = self.session.get(f"{self.url}/api/v1/query",
                                 params={"query": query}, timeout=10)
            r.raise_for_status()
            data = r.json()
            return data["data"]["result"] if data["status"] == "success" else []
        except Exception as e:
            log.error("Prometheus instant query failed: %s", e)
            return []

    def get_feature_window(self, window_minutes: int = 15,
                           end: Optional[datetime] = None) -> pd.DataFrame:
        """
        Fetch the last `window_minutes` of telemetry and compute
        statistical features per node (mean, max, std, rate-of-change).
        Returns one row per node.
        """
        if end is None:
            end = datetime.now(timezone.utc)
        start = end - timedelta(minutes=window_minutes)

        rows: dict[str, dict] = {node: {} for node in ROUTER_NODES}

        for feat_name, query, label_key in METRICS:
            results = self._query_range(query, start, end, step="15s")
            for series in results:
                metric_labels = series.get("metric", {})
                node = self._resolve_node(metric_labels, label_key)
                if node is None:
                    continue
                values = [float(v[1]) for v in series.get("values", [])
                          if v[1] != "NaN"]
                if not values:
                    continue
                arr = np.array(values)
                rows[node][f"{feat_name}_mean"] = float(np.mean(arr))
                rows[node][f"{feat_name}_max"] = float(np.max(arr))
                rows[node][f"{feat_name}_std"] = float(np.std(arr))
                # Rate of change: slope of the last 5 values vs first 5
                if len(arr) >= 10:
                    roc = (np.mean(arr[-5:]) - np.mean(arr[:5])) / (np.mean(arr[:5]) + 1e-9)
                    rows[node][f"{feat_name}_roc"] = float(roc)

        records = []
        for node, features in rows.items():
            if features:
                features["node"] = node
                features["window_minutes"] = window_minutes
                features["timestamp"] = end.isoformat()
                records.append(features)

        if not records:
            return pd.DataFrame()

        df = pd.DataFrame(records)
        df.set_index("node", inplace=True)
        return df.fillna(0.0)

    def _resolve_node(self, labels: dict, label_key: str) -> Optional[str]:
        """Map a Prometheus label value to a known router node name."""
        val = labels.get(label_key, "")
        for node in ROUTER_NODES:
            if node in val:
                return node
        return None

    def get_latest_snapshot(self, node: str, lookback_minutes: int = 60) -> dict:
        """
        Returns a time-series snapshot dict for the UI telemetry endpoint.
        Keys: metric name → list of [timestamp, value] pairs.
        """
        end = datetime.now(timezone.utc)
        start = end - timedelta(minutes=lookback_minutes)
        snapshot: dict[str, list] = {}

        queries = [
            ("latency_ms", f'ping_average_response_ms{{url=~".*{node}.*"}}'),
            ("packet_loss_pct", f'ping_percent_packet_loss{{url=~".*{node}.*"}}'),
            ("tx_bytes_rate", f'rate(net_bytes_sent{{interface="eth1"}}[2m])'),
        ]

        for key, q in queries:
            results = self._query_range(q, start, end, step="30s")
            if results:
                snapshot[key] = [[v[0], float(v[1])] for v in results[0].get("values", [])
                                 if v[1] != "NaN"]

        return snapshot
