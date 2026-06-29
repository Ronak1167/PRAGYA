#!/usr/bin/env python3
"""
PRAGYA Fault Scenario Orchestrator
===================================
Runs a complete fault scenario from a JSON definition file.
Records ground-truth timestamps to PostgreSQL for ML training labels.

The ground-truth labels are the supervised signal for XGBoost training:
they tell the model which time windows correspond to which fault types,
enabling it to learn the telemetry patterns that precede each fault.

Usage:
    python run_scenario.py --scenario scenarios/congestion.json
    python run_scenario.py --scenario scenarios/bgp_flap.json
    python run_scenario.py --scenario scenarios/mpls_failure.json --dry-run

Environment:
    POSTGRES_URL  PostgreSQL connection URL (default: postgresql://pragya:pragya_secret@localhost:5432/pragya)
    CLAB_PREFIX   Containerlab container prefix (default: clab-pragya-mpls-sdwan)
"""

import argparse
import json
import subprocess
import time
import logging
import os
import signal
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Tuple

# Graceful import: psycopg2 is optional — scenario runs without DB if unavailable
try:
    import psycopg2
    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%SZ",
)
log = logging.getLogger("scenario-runner")

# Container name prefix as created by containerlab
CLAB_PREFIX = os.environ.get("CLAB_PREFIX", "clab-pragya-mpls-sdwan")

# Global flag for signal-based shutdown
_shutdown_requested = False


def _handle_signal(signum, frame):
    """Handle SIGINT/SIGTERM for graceful shutdown."""
    global _shutdown_requested
    log.warning("Shutdown signal received. Will stop after current step completes.")
    _shutdown_requested = True


signal.signal(signal.SIGINT, _handle_signal)
signal.signal(signal.SIGTERM, _handle_signal)


def docker_exec(node: str, cmd_list: list, dry_run: bool = False) -> Tuple[int, str, str]:
    """
    Execute a command inside a containerlab node container.
    Returns (returncode, stdout, stderr).
    """
    container = f"{CLAB_PREFIX}-{node}"
    full_cmd = ["docker", "exec", container] + cmd_list

    if dry_run:
        log.info("[DRY-RUN] Would execute: %s", " ".join(full_cmd))
        return 0, "dry-run", ""

    log.debug("Executing: %s", " ".join(full_cmd))
    result = subprocess.run(full_cmd, capture_output=True, text=True, timeout=30)
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def run_inject(node: str, iface: str, action: str, params: list, dry_run: bool = False) -> bool:
    """
    Apply a fault injection action to a node/interface.

    Supported actions:
        add-delay   : netem delay <ms> <jitter_ms>
        add-loss    : netem packet loss <pct>%
        add-corrupt : netem packet corruption <pct>%
        add-limit   : tbf bandwidth rate limit <kbps>
        bgp-shutdown: shut down a BGP neighbor session
        bgp-restore : restore a BGP neighbor session
        interface-down: bring down an interface
        interface-up  : bring up an interface
        clear         : remove all tc rules on interface

    Returns True on success, False on failure.
    """
    # Always attempt to clear existing tc rules first (idempotent)
    if action not in ("bgp-shutdown", "bgp-restore", "interface-down", "interface-up"):
        rc, _, _ = docker_exec(node, ["tc", "qdisc", "del", "dev", iface, "root"], dry_run=dry_run)
        # Ignore errors here — there may be no existing rule to delete

    if action == "add-delay":
        delay = params[0] if len(params) > 0 else 50
        jitter = params[1] if len(params) > 1 else 10
        rc, out, err = docker_exec(node, [
            "tc", "qdisc", "add", "dev", iface, "root", "netem",
            "delay", f"{delay}ms", f"{jitter}ms", "distribution", "normal"
        ], dry_run=dry_run)

    elif action == "add-loss":
        loss = params[0] if len(params) > 0 else 2
        rc, out, err = docker_exec(node, [
            "tc", "qdisc", "add", "dev", iface, "root", "netem",
            "loss", f"{loss}%"
        ], dry_run=dry_run)

    elif action == "add-corrupt":
        corrupt = params[0] if len(params) > 0 else 1
        rc, out, err = docker_exec(node, [
            "tc", "qdisc", "add", "dev", iface, "root", "netem",
            "corrupt", f"{corrupt}%"
        ], dry_run=dry_run)

    elif action == "add-limit":
        rate = params[0] if len(params) > 0 else 1000
        rc, out, err = docker_exec(node, [
            "tc", "qdisc", "add", "dev", iface, "root", "tbf",
            "rate", f"{rate}kbit", "burst", "32kbit", "latency", "400ms"
        ], dry_run=dry_run)

    elif action == "bgp-shutdown":
        # iface parameter is the BGP neighbor IP when action is bgp-*
        rc, out, err = docker_exec(node, [
            "vtysh", "-c", "configure terminal",
            "-c", "router bgp",
            "-c", f"neighbor {iface} shutdown"
        ], dry_run=dry_run)

    elif action == "bgp-restore":
        rc, out, err = docker_exec(node, [
            "vtysh", "-c", "configure terminal",
            "-c", "router bgp",
            "-c", f"no neighbor {iface} shutdown"
        ], dry_run=dry_run)

    elif action == "interface-down":
        rc, out, err = docker_exec(node, ["ip", "link", "set", iface, "down"], dry_run=dry_run)

    elif action == "interface-up":
        rc, out, err = docker_exec(node, ["ip", "link", "set", iface, "up"], dry_run=dry_run)

    elif action == "clear":
        # tc del was already executed above; clear is always successful
        rc, out, err = 0, "cleared", ""

    else:
        log.error("Unknown fault action: '%s'", action)
        return False

    if rc != 0:
        log.error("Fault injection failed (rc=%d): %s", rc, err)
        return False

    log.info("✓ Fault injection applied: node=%s iface=%s action=%s params=%s",
             node, iface, action, params)
    return True


def write_ground_truth(
    conn,
    scenario_name: str,
    fault_type: str,
    node: str,
    start_ts: datetime,
    end_ts: Optional[datetime],
    severity: str,
    step_name: str,
) -> None:
    """
    Write a ground-truth fault label to PostgreSQL.
    These rows become the Y labels for XGBoost training in Phase 3.
    """
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO fault_labels
                (scenario_name, step_name, fault_type, node, start_ts, end_ts, severity, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
        """, (scenario_name, step_name, fault_type, node, start_ts, end_ts, severity))
    conn.commit()
    log.info("Ground truth written: scenario=%s step=%s fault=%s node=%s start=%s end=%s",
             scenario_name, step_name, fault_type, node, start_ts, end_ts)


def ensure_schema(conn) -> None:
    """Create the fault_labels table if it doesn't exist."""
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS fault_labels (
                id            SERIAL PRIMARY KEY,
                scenario_name TEXT        NOT NULL,
                step_name     TEXT        NOT NULL DEFAULT '',
                fault_type    TEXT        NOT NULL,
                node          TEXT        NOT NULL,
                start_ts      TIMESTAMPTZ NOT NULL,
                end_ts        TIMESTAMPTZ,
                severity      TEXT        NOT NULL DEFAULT 'medium',
                created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_fault_labels_start ON fault_labels(start_ts)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_fault_labels_fault_type ON fault_labels(fault_type)")
    conn.commit()
    log.info("fault_labels schema ready.")


def connect_db(db_url: str) -> Optional[object]:
    """Connect to PostgreSQL. Returns connection or None if unavailable."""
    if not HAS_PSYCOPG2:
        log.warning("psycopg2 not installed. Run: pip install psycopg2-binary")
        log.warning("Continuing without ground-truth labeling.")
        return None

    if not db_url:
        log.warning("No DB URL provided. Continuing without ground-truth labeling.")
        return None

    try:
        conn = psycopg2.connect(db_url, connect_timeout=5)
        ensure_schema(conn)
        log.info("Connected to PostgreSQL for ground-truth labeling.")
        return conn
    except Exception as exc:
        log.warning("Could not connect to PostgreSQL (%s). Continuing without labeling.", exc)
        return None


def run_scenario(scenario_path: str, db_url: str, dry_run: bool = False) -> None:
    """
    Load and execute a fault scenario definition.

    Scenario JSON format:
    {
        "name": "scenario-id",
        "description": "...",
        "baseline_seconds": 60,
        "steps": [
            {
                "name": "step-id",
                "severity": "low|medium|high|critical",
                "fault": {
                    "node": "pe1",
                    "interface": "eth1",
                    "action": "add-delay",
                    "params": [80, 15]
                },
                "hold_seconds": 90,
                "recovery_seconds": 30,
                "clear": {           # optional — defaults to same node/iface with "clear" action
                    "node": "pe1",
                    "interface": "eth1",
                    "action": "clear"
                }
            }
        ]
    }
    """
    scenario_path = Path(scenario_path)
    if not scenario_path.exists():
        log.error("Scenario file not found: %s", scenario_path)
        sys.exit(1)

    with open(scenario_path) as f:
        scenario = json.load(f)

    scenario_name = scenario["name"]
    steps = scenario.get("steps", [])

    log.info("=" * 60)
    log.info("PRAGYA Scenario Runner")
    log.info("Scenario   : %s", scenario_name)
    log.info("Description: %s", scenario.get("description", ""))
    log.info("Steps      : %d", len(steps))
    log.info("Dry-run    : %s", dry_run)
    log.info("=" * 60)

    conn = None if dry_run else connect_db(db_url)

    # ── Baseline collection period ───────────────────────────
    baseline_secs = scenario.get("baseline_seconds", 60)
    log.info("Collecting baseline telemetry for %ds (no faults active)...", baseline_secs)
    _interruptible_sleep(baseline_secs)

    # ── Execute steps ────────────────────────────────────────
    for idx, step in enumerate(steps):
        if _shutdown_requested:
            log.warning("Shutdown requested. Stopping after %d/%d steps.", idx, len(steps))
            break

        step_name = step.get("name", f"step-{idx+1}")
        severity = step.get("severity", "medium")
        fault_cfg = step["fault"]
        hold_secs = step.get("hold_seconds", 120)
        recovery_secs = step.get("recovery_seconds", 30)

        log.info("")
        log.info("── Step %d/%d: %s ──", idx + 1, len(steps), step_name)
        log.info("   Severity: %s | Hold: %ds | Recovery: %ds", severity, hold_secs, recovery_secs)

        # Apply fault
        fault_start = datetime.now(timezone.utc)
        ok = run_inject(
            node=fault_cfg["node"],
            iface=fault_cfg["interface"],
            action=fault_cfg["action"],
            params=fault_cfg.get("params", []),
            dry_run=dry_run,
        )

        if not ok:
            log.error("Fault injection failed for step '%s'. Skipping to next step.", step_name)
            continue

        # Hold fault active
        log.info("Fault active. Holding for %ds...", hold_secs)
        _interruptible_sleep(hold_secs)

        fault_end = datetime.now(timezone.utc)

        # Write ground truth
        if conn:
            write_ground_truth(
                conn=conn,
                scenario_name=scenario_name,
                step_name=step_name,
                fault_type=fault_cfg["action"],
                node=fault_cfg["node"],
                start_ts=fault_start,
                end_ts=fault_end,
                severity=severity,
            )

        # Clear fault
        clear_cfg = step.get("clear", {
            "node": fault_cfg["node"],
            "interface": fault_cfg["interface"],
            "action": "clear",
            "params": [],
        })
        log.info("Clearing fault...")
        run_inject(
            node=clear_cfg["node"],
            iface=clear_cfg["interface"],
            action=clear_cfg["action"],
            params=clear_cfg.get("params", []),
            dry_run=dry_run,
        )

        # Recovery period
        if recovery_secs > 0:
            log.info("Recovery period: %ds...", recovery_secs)
            _interruptible_sleep(recovery_secs)

    log.info("")
    log.info("=" * 60)
    log.info("Scenario '%s' complete.", scenario_name)
    log.info("=" * 60)

    if conn:
        conn.close()


def _interruptible_sleep(seconds: int) -> None:
    """Sleep in 1-second increments so we can respond to shutdown signals."""
    for _ in range(seconds):
        if _shutdown_requested:
            return
        time.sleep(1)


def main():
    parser = argparse.ArgumentParser(
        description="PRAGYA Fault Scenario Runner — injects faults and records ground truth.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run_scenario.py --scenario scenarios/congestion.json
  python run_scenario.py --scenario scenarios/bgp_flap.json --dry-run
  python run_scenario.py --scenario scenarios/mpls_failure.json \\
      --label-db postgresql://pragya:pragya_secret@localhost:5432/pragya
        """,
    )
    parser.add_argument(
        "--scenario",
        required=True,
        help="Path to scenario JSON definition file.",
    )
    parser.add_argument(
        "--label-db",
        default=os.environ.get(
            "POSTGRES_URL",
            "postgresql://pragya:pragya_secret@localhost:5432/pragya",
        ),
        help="PostgreSQL URL for ground-truth label storage. "
             "Defaults to POSTGRES_URL env var or localhost.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Log all actions without actually executing them. "
             "Useful for scenario validation.",
    )
    parser.add_argument(
        "--clab-prefix",
        default=os.environ.get("CLAB_PREFIX", "clab-pragya-mpls-sdwan"),
        help="Containerlab container name prefix. Default: clab-pragya-mpls-sdwan",
    )

    args = parser.parse_args()

    # Apply CLI override for container prefix
    global CLAB_PREFIX
    CLAB_PREFIX = args.clab_prefix

    run_scenario(args.scenario, args.label_db, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
