#!/usr/bin/env python3
"""
PRAGYA Traffic Controller
==========================
Orchestrates multi-profile traffic generation across the MPLS simulation
network using iperf3 and ping running inside Containerlab nodes.

Traffic profiles simulate realistic enterprise WAN patterns:
  - normal   : steady-state ERP/database + VoIP + file sync
  - burst    : sudden spike (backup jobs, video streaming)
  - degraded : post-fault reduced throughput
  - voip     : VoIP-heavy (latency-sensitive UDP)
  - idle     : minimal background keepalives only

The controller also runs continuous ICMP ping probes between all CE
pairs and writes RTT/loss statistics to /tmp/ping_stats.jsonl inside
each source container. Phase 2 Telegraf will scrape these.

Usage:
    python traffic_controller.py --profile normal --duration 3600
    python traffic_controller.py --profile burst --duration 300
    python traffic_controller.py --cycle  # cycle through all profiles

Architecture Note:
    This runs on the host (WSL2/Linux), using `docker exec` to launch
    iperf3 inside the containerlab nodes. It does NOT require Python
    inside the containers.
"""

import argparse
import json
import logging
import os
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [TRAFFIC] %(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%SZ",
)
log = logging.getLogger("traffic-controller")

CLAB_PREFIX = os.environ.get("CLAB_PREFIX", "clab-pragya-mpls-sdwan")
PROFILES_FILE = Path(__file__).parent / "traffic_profiles.json"

# ── Container name helpers ────────────────────────────────────────────────────

def cname(node: str) -> str:
    """Return the full containerlab container name for a node."""
    return f"{CLAB_PREFIX}-{node}"


# ── Subprocess utilities ──────────────────────────────────────────────────────

def docker_exec_bg(node: str, cmd: list) -> Optional[subprocess.Popen]:
    """Launch a command inside a container as a background process."""
    full = ["docker", "exec", "-d", cname(node)] + cmd
    log.debug("BG: %s", " ".join(full))
    try:
        proc = subprocess.Popen(full, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return proc
    except Exception as exc:
        log.error("Failed to launch background process in %s: %s", node, exc)
        return None


def docker_exec_sync(node: str, cmd: list, timeout: int = 30) -> tuple:
    """Run a command inside a container and wait for completion."""
    full = ["docker", "exec", cname(node)] + cmd
    log.debug("SYNC: %s", " ".join(full))
    try:
        result = subprocess.run(full, capture_output=True, text=True, timeout=timeout)
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except subprocess.TimeoutExpired:
        log.warning("Command timed out in %s: %s", node, " ".join(cmd))
        return -1, "", "timeout"
    except Exception as exc:
        log.error("docker exec failed in %s: %s", node, exc)
        return -1, "", str(exc)


def kill_container_process(node: str, process_name: str) -> None:
    """Kill all instances of a process inside a container."""
    docker_exec_sync(node, ["pkill", "-f", process_name], timeout=5)


# ── iperf3 server management ──────────────────────────────────────────────────

def start_iperf3_server(node: str, port: int = 5201) -> None:
    """
    Start an iperf3 server inside a container.
    Idempotent: kills any existing iperf3 server before starting.
    """
    # Kill any existing iperf3 server
    kill_container_process(node, "iperf3 -s")
    time.sleep(0.5)

    rc, out, err = docker_exec_sync(node, [
        "sh", "-c",
        f"iperf3 -s -p {port} --daemon --logfile /tmp/iperf3_server_{port}.log"
    ], timeout=5)

    if rc == 0:
        log.info("iperf3 server started on %s:%d", node, port)
    else:
        log.warning("iperf3 server start on %s may have failed: %s", node, err)


def wait_for_server(node: str, target_ip: str, port: int = 5201, retries: int = 5) -> bool:
    """
    Wait for an iperf3 server to be ready before sending traffic.
    Uses iperf3 --connect-timeout to probe.
    """
    for attempt in range(retries):
        rc, _, _ = docker_exec_sync(node, [
            "iperf3", "-c", target_ip, "-p", str(port),
            "--connect-timeout", "1000", "-t", "0", "--one-off"
        ], timeout=5)
        if rc == 0:
            return True
        log.debug("Server %s:%d not ready (attempt %d/%d)", target_ip, port, attempt + 1, retries)
        time.sleep(2)
    log.warning("Server %s:%d unreachable after %d attempts", target_ip, port, retries)
    return False


# ── Ping probe ────────────────────────────────────────────────────────────────

def start_ping_probe(src_node: str, dst_ip: str, label: str, interval: float = 1.0) -> None:
    """
    Start a continuous background ping probe writing RTT to a JSON log.
    Telegraf will scrape /tmp/ping_stats.jsonl in Phase 2.
    """
    # Use a shell one-liner: ping -i <interval> -W 1 <dst> | awk to parse
    ping_cmd = (
        f"ping -i {interval} -W 1 {dst_ip} | "
        f"awk -v dst={dst_ip} -v lbl={label} "
        "'NF>0 && /time=/ {{"
        "    match($0, /time=([0-9.]+)/, a); "
        "    printf \"{{\\\"ts\\\":\\\"%s\\\",\\\"src\\\":\\\"$HOSTNAME\\\","
        "\\\"dst\\\":\\\"%s\\\",\\\"label\\\":\\\"%s\\\",\\\"rtt_ms\\\":%s}}\\n\","
        "    strftime(\"%Y-%m-%dT%H:%M:%SZ\"), dst, lbl, a[1]"
        "}}' >> /tmp/ping_stats.jsonl"
    )
    docker_exec_bg(src_node, ["sh", "-c", ping_cmd])
    log.info("Ping probe started: %s → %s (%s)", src_node, dst_ip, label)


# ── Traffic profiles ──────────────────────────────────────────────────────────

@dataclass
class Flow:
    """Single iperf3 traffic flow definition."""
    name: str
    src_node: str
    dst_node: str
    dst_ip: str
    port: int
    protocol: str      # tcp | udp
    bandwidth: str     # e.g. "50M", "2M"
    duration: int      # seconds (0 = run indefinitely in controller loop)
    log_file: str = ""

    def __post_init__(self):
        if not self.log_file:
            self.log_file = f"/tmp/flow_{self.name}.log"


def build_iperf3_cmd(flow: Flow, duration: int) -> list:
    """Build the iperf3 client command for a flow."""
    cmd = [
        "iperf3",
        "-c", flow.dst_ip,
        "-p", str(flow.port),
        "-b", flow.bandwidth,
        "-t", str(duration),
        "-i", "10",          # report interval
        "--logfile", flow.log_file,
    ]
    if flow.protocol == "udp":
        cmd.append("-u")
    return cmd


def load_profile(profile_name: str) -> dict:
    """Load traffic profile from profiles JSON file."""
    with open(PROFILES_FILE) as f:
        profiles = json.load(f)

    if profile_name not in profiles:
        log.error("Profile '%s' not found. Available: %s", profile_name, list(profiles.keys()))
        sys.exit(1)

    return profiles[profile_name]


# ── Controller ────────────────────────────────────────────────────────────────

class TrafficController:
    """
    Manages the lifecycle of all iperf3 flows and ping probes.
    Handles graceful startup, profile switching, and clean shutdown.
    """

    def __init__(self, profile_name: str):
        self.profile_name = profile_name
        self.profile = load_profile(profile_name)
        self._processes: list[subprocess.Popen] = []
        self._running = True

        signal.signal(signal.SIGINT, self._shutdown)
        signal.signal(signal.SIGTERM, self._shutdown)

    def _shutdown(self, signum, frame):
        log.info("Shutdown signal received. Stopping all flows...")
        self._running = False

    def _start_servers(self) -> None:
        """Start iperf3 servers on all destination nodes."""
        servers = self.profile.get("servers", [])
        log.info("Starting iperf3 servers on %d nodes...", len(servers))
        for srv in servers:
            start_iperf3_server(srv["node"], srv.get("port", 5201))
        # Give servers time to bind
        time.sleep(2)

    def _start_ping_probes(self) -> None:
        """Start background ping probes between CE pairs."""
        probes = self.profile.get("ping_probes", [])
        log.info("Starting %d ping probes...", len(probes))
        for probe in probes:
            start_ping_probe(
                src_node=probe["src_node"],
                dst_ip=probe["dst_ip"],
                label=probe["label"],
                interval=probe.get("interval_s", 1.0),
            )

    def _kill_all_flows(self) -> None:
        """Kill all iperf3 clients across all CE nodes."""
        for node in ["ce-branch1", "ce-branch2", "ce-dc", "traffic-gen"]:
            kill_container_process(node, "iperf3 -c")

    def _kill_all_probes(self) -> None:
        """Kill all ping probes."""
        for node in ["ce-branch1", "ce-branch2", "ce-dc", "traffic-gen"]:
            kill_container_process(node, "ping")

    def run(self, duration: int) -> None:
        """
        Run the traffic profile for `duration` seconds.
        If duration is 0, runs indefinitely until interrupted.
        """
        log.info("=" * 60)
        log.info("PRAGYA Traffic Controller")
        log.info("Profile  : %s", self.profile_name)
        log.info("Duration : %s", f"{duration}s" if duration > 0 else "indefinite")
        log.info("=" * 60)

        # Start servers first
        self._start_servers()

        # Start continuous ping probes (these run independently)
        self._start_ping_probes()

        # Launch traffic flows
        flows = self.profile.get("flows", [])
        log.info("Launching %d traffic flows...", len(flows))

        for flow_cfg in flows:
            flow = Flow(**{k: flow_cfg[k] for k in Flow.__dataclass_fields__ if k in flow_cfg})
            flow_duration = duration if duration > 0 else 86400  # 24h if indefinite

            cmd = build_iperf3_cmd(flow, flow_duration)
            log.info("→ Flow: %s | %s → %s (%s %s)",
                     flow.name, flow.src_node, flow.dst_ip,
                     flow.protocol.upper(), flow.bandwidth)
            docker_exec_bg(flow.src_node, cmd)
            time.sleep(0.2)  # stagger flow starts

        log.info("All flows started.")
        log.info("Monitoring... (Ctrl+C to stop)")

        # Wait loop
        elapsed = 0
        while self._running:
            if duration > 0 and elapsed >= duration:
                log.info("Duration %ds elapsed. Stopping.", duration)
                break
            time.sleep(5)
            elapsed += 5

            # Periodic status log
            if elapsed % 60 == 0:
                log.info("Status: profile=%s elapsed=%ds/%s",
                         self.profile_name, elapsed,
                         f"{duration}s" if duration > 0 else "∞")

        self._cleanup()

    def _cleanup(self) -> None:
        """Clean up all flows and probes."""
        log.info("Cleaning up flows and probes...")
        self._kill_all_flows()
        self._kill_all_probes()
        log.info("Traffic controller stopped.")


def run_cycle(total_duration: int) -> None:
    """
    Cycle through profiles to generate diverse training data.
    Sequence: normal → burst → voip → normal (repeat)
    """
    cycle = ["normal", "burst", "voip", "normal"]
    segment_duration = max(300, total_duration // len(cycle))

    log.info("Running profile cycle: %s (%ds each)", cycle, segment_duration)
    for profile_name in cycle:
        if not _running:
            break
        log.info("Switching to profile: %s", profile_name)
        ctrl = TrafficController(profile_name)
        ctrl.run(segment_duration)


_running = True


def main():
    parser = argparse.ArgumentParser(
        description="PRAGYA Traffic Controller — generates realistic WAN traffic patterns.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Profiles:
  normal   Steady-state: ERP TCP 50Mbps + VoIP UDP 2Mbps + file sync
  burst    High load: ERP TCP 200Mbps + backup TCP 150Mbps
  voip     VoIP-heavy: multiple UDP streams at 1-2Mbps
  degraded Low throughput: reduced bandwidth, simulates post-fault state
  idle     Minimal: keepalive pings only

Examples:
  python traffic_controller.py --profile normal --duration 3600
  python traffic_controller.py --profile burst --duration 300
  python traffic_controller.py --cycle --duration 7200
        """,
    )
    parser.add_argument("--profile", default="normal",
                        choices=["normal", "burst", "voip", "degraded", "idle"],
                        help="Traffic profile to run.")
    parser.add_argument("--duration", type=int, default=0,
                        help="Duration in seconds (0 = run indefinitely).")
    parser.add_argument("--cycle", action="store_true",
                        help="Cycle through all profiles for diverse training data.")
    parser.add_argument("--clab-prefix",
                        default=os.environ.get("CLAB_PREFIX", "clab-pragya-mpls-sdwan"),
                        help="Containerlab container name prefix.")

    args = parser.parse_args()

    global CLAB_PREFIX
    CLAB_PREFIX = args.clab_prefix

    if args.cycle:
        run_cycle(args.duration if args.duration > 0 else 3600)
    else:
        ctrl = TrafficController(args.profile)
        ctrl.run(args.duration)


if __name__ == "__main__":
    main()
