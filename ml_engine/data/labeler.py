"""
PRAGYA ML Engine — Ground Truth Labeler
Attaches fault labels from PostgreSQL fault_labels table to a telemetry DataFrame.
Used for preparing supervised training data from scenario runs.
"""

import os
import logging
from datetime import datetime, timezone
from typing import Optional

import pandas as pd
import psycopg2
import psycopg2.extras

log = logging.getLogger(__name__)

POSTGRES_URL = os.environ.get("POSTGRES_URL", "postgresql://pragya:pragya_secret@localhost:5432/pragya")

# Fault type → integer class mapping
FAULT_CLASS_MAP = {
    "normal": 0,
    "add-delay": 1,
    "add-loss": 2,
    "add-corrupt": 3,
    "add-limit": 4,
    "bgp-shutdown": 5,
    "interface-down": 6,
}

SEVERITY_MAP = {
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}


def get_fault_labels(start: datetime, end: datetime,
                     db_url: str = POSTGRES_URL) -> pd.DataFrame:
    """
    Fetch all fault ground-truth labels from PostgreSQL
    between start and end timestamps.
    """
    try:
        conn = psycopg2.connect(db_url)
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT scenario_name, fault_type, node, start_ts, end_ts, severity
                FROM fault_labels
                WHERE start_ts >= %s AND (end_ts IS NULL OR end_ts <= %s)
                ORDER BY start_ts
            """, (start, end))
            rows = cur.fetchall()
        conn.close()
        return pd.DataFrame(list(rows))
    except Exception as e:
        log.error("Failed to fetch fault labels: %s", e)
        return pd.DataFrame()


def label_dataframe(df: pd.DataFrame, fault_labels: pd.DataFrame) -> pd.DataFrame:
    """
    For each row in df (which has a 'timestamp' column and 'node' index),
    attach the appropriate fault label if the timestamp falls within a fault window.

    Returns df with new columns:
      - fault_class (int): 0=normal, 1-6 as per FAULT_CLASS_MAP
      - severity_level (int): 0-4
      - is_fault (bool)
    """
    df = df.copy()
    df["fault_class"] = 0
    df["severity_level"] = 0
    df["is_fault"] = False

    if fault_labels.empty:
        return df

    fault_labels["start_ts"] = pd.to_datetime(fault_labels["start_ts"], utc=True)
    fault_labels["end_ts"] = pd.to_datetime(fault_labels["end_ts"], utc=True)

    for idx, row in df.iterrows():
        ts = pd.Timestamp(row["timestamp"]).tz_localize("UTC") if isinstance(row["timestamp"], str) else pd.Timestamp(row["timestamp"])
        node_name = idx if isinstance(idx, str) else row.get("node", "")

        matches = fault_labels[
            (fault_labels["node"] == node_name) &
            (fault_labels["start_ts"] <= ts) &
            ((fault_labels["end_ts"] >= ts) | fault_labels["end_ts"].isna())
        ]

        if not matches.empty:
            best = matches.iloc[0]
            df.at[idx, "fault_class"] = FAULT_CLASS_MAP.get(best["fault_type"], 0)
            df.at[idx, "severity_level"] = SEVERITY_MAP.get(best["severity"], 0)
            df.at[idx, "is_fault"] = True

    return df


def build_training_dataset(prometheus_collector, start: datetime,
                            end: datetime, step_minutes: int = 5,
                            db_url: str = POSTGRES_URL) -> pd.DataFrame:
    """
    Build a complete labeled training dataset by:
    1. Fetching fault labels for the date range.
    2. Iterating over time windows and collecting feature vectors.
    3. Labeling each window against the fault ground truth.
    """
    log.info("Building training dataset from %s to %s", start, end)

    fault_labels = get_fault_labels(start, end, db_url)
    log.info("Found %d fault label records.", len(fault_labels))

    all_frames = []
    current = start
    while current < end:
        window_end = current
        window_start = current - pd.Timedelta(minutes=15)

        try:
            df = prometheus_collector.get_feature_window(window_minutes=15, end=window_end)
            if not df.empty:
                df["window_end_ts"] = current.isoformat()
                labeled = label_dataframe(df, fault_labels)
                all_frames.append(labeled)
        except Exception as e:
            log.warning("Skipping window %s: %s", current, e)

        current += pd.Timedelta(minutes=step_minutes)

    if not all_frames:
        log.warning("No data collected for training.")
        return pd.DataFrame()

    result = pd.concat(all_frames, ignore_index=False)
    log.info("Training dataset: %d rows, %d features", len(result), len(result.columns))
    return result
