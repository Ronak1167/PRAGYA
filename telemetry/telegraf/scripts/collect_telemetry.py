#!/usr/bin/env python3
"""
PRAGYA — Unified Telemetry Scraper
==================================
Runs inside the Telegraf container via inputs.exec.
Fetches CPU, memory, interface rates, BGP states, OSPF states, and path latency/loss
for all simulated nodes concurrently using a thread pool.

Outputs:
    Influx Line Protocol to stdout (Telegraf reads and exposes to Prometheus)
"""

import sys
import os
import json
import re
import socket
import subprocess
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional, Tuple

# Container prefix configuration
CLAB_PREFIX = os.environ.get("CLAB_PREFIX", "clab-pragya-mpls-sdwan")
CONTAINER_NAMES = [
    f"{CLAB_PREFIX}-p1",
    f"{CLAB_PREFIX}-pe1",
    f"{CLAB_PREFIX}-pe2",
    f"{CLAB_PREFIX}-ce-branch1",
    f"{CLAB_PREFIX}-ce-branch2",
    f"{CLAB_PREFIX}-ce-dc",
]

# Map container full name to short node name
NODE_MAP = {cname: cname[len(CLAB_PREFIX)+1:] for cname in CONTAINER_NAMES}

# Ping probe configuration: (src_container, dst_ip, label)
PING_PROBES = [
    (f"{CLAB_PREFIX}-ce-branch1", "10.10.3.1", "ce-branch1-to-dc"),
    (f"{CLAB_PREFIX}-ce-branch1", "10.10.2.1", "ce-branch1-to-b2"),
    (f"{CLAB_PREFIX}-ce-branch2", "10.10.3.1", "ce-branch2-to-dc"),
    (f"{CLAB_PREFIX}-ce-dc", "10.10.1.1", "ce-dc-to-b1"),
]

# BGP peering definitions: (container_name, node_name, list of (vrf, command))
BGP_PEERINGS = [
    (f"{CLAB_PREFIX}-pe1", "pe1", [("default", "show bgp summary json"), ("BRANCH-VPN", "show bgp vrf BRANCH-VPN summary json")]),
    (f"{CLAB_PREFIX}-pe2", "pe2", [("default", "show bgp summary json"), ("BRANCH-VPN", "show bgp vrf BRANCH-VPN summary json"), ("DC-VPN", "show bgp vrf DC-VPN summary json")]),
    (f"{CLAB_PREFIX}-ce-branch1", "ce-branch1", [("default", "show bgp summary json")]),
    (f"{CLAB_PREFIX}-ce-branch2", "ce-branch2", [("default", "show bgp summary json")]),
    (f"{CLAB_PREFIX}-ce-dc", "ce-dc", [("default", "show bgp summary json")]),
]

# OSPF peering definitions: (container_name, node_name)
OSPF_PEERINGS = [
    (f"{CLAB_PREFIX}-p1", "p1"),
    (f"{CLAB_PREFIX}-pe1", "pe1"),
    (f"{CLAB_PREFIX}-pe2", "pe2"),
]


# ── Unix Socket HTTP Client ───────────────────────────────────────────────────

def query_docker_api(path: str) -> dict:
    """Query Docker socket HTTP API directly without external dependencies."""
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(5.0)
        s.connect("/var/run/docker.sock")
        s.sendall(f"GET {path} HTTP/1.0\r\n\r\n".encode("utf-8"))
        
        resp = b""
        while True:
            chunk = s.recv(4096)
            if not chunk:
                break
            resp += chunk
        s.close()

        parts = resp.split(b"\r\n\r\n", 1)
        if len(parts) < 2:
            return {}

        header, body = parts[0], parts[1]
        
        # Handle chunked transfer encoding manually
        if b"Transfer-Encoding: chunked" in header:
            decoded_body = b""
            chunk_data = body
            while True:
                if b"\r\n" not in chunk_data:
                    break
                size_line, rest = chunk_data.split(b"\r\n", 1)
                try:
                    chunk_size = int(size_line.split(b";")[0].strip(), 16)
                except ValueError:
                    break
                if chunk_size == 0:
                    break
                while len(rest) < chunk_size + 2:
                    break  # incomplete chunk
                decoded_body += rest[:chunk_size]
                chunk_data = rest[chunk_size + 2:]
            body = decoded_body

        return json.loads(body.decode("utf-8"))
    except Exception:
        return {}


# ── Exec helpers ──────────────────────────────────────────────────────────────

def exec_in_container(container_name: str, cmd: list) -> str:
    """Run command inside container and return stdout."""
    try:
        res = subprocess.run(
            ["docker", "exec", container_name] + cmd,
            capture_output=True,
            text=True,
            timeout=8.0
        )
        if res.returncode == 0:
            return res.stdout.strip()
    except Exception:
        pass
    return ""


# ── Scraping functions ────────────────────────────────────────────────────────

def scrape_container_stats(container_name: str) -> List[str]:
    """Fetch CPU, memory, and network stats from Docker API."""
    stats = query_docker_api(f"/containers/{container_name}/stats?stream=false")
    if not stats:
        return []

    lines = []
    node = NODE_MAP.get(container_name, container_name)

    # 1. CPU usage (nanoseconds to seconds)
    cpu_usage = stats.get("cpu_stats", {}).get("cpu_usage", {}).get("total_usage", 0)
    cpu_sec = float(cpu_usage) / 1e9
    lines.append(f"container_cpu,container_name={container_name},node={node} usage_seconds_total={cpu_sec:.6f}")

    # 2. Memory usage (bytes)
    mem_usage = stats.get("memory_stats", {}).get("usage", 0)
    lines.append(f"container_memory,container_name={container_name},node={node} usage_bytes={mem_usage}")

    # 3. Interface statistics
    networks = stats.get("networks", {})
    for iface, nstats in networks.items():
        # Exclude loopback and docker default interface
        if iface in ("lo", "eth0"):
            continue
        rx_b = nstats.get("rx_bytes", 0)
        tx_b = nstats.get("tx_bytes", 0)
        rx_err = nstats.get("rx_errors", 0)
        tx_err = nstats.get("tx_errors", 0)
        lines.append(
            f"net,interface={iface},container_name={container_name},node={node} "
            f"bytes_recv={rx_b},bytes_sent={tx_b},err_in={rx_err},err_out={tx_err}"
        )

    return lines


def scrape_ping_probe(src_container: str, dst_ip: str, label: str) -> List[str]:
    """Execute active ping probe and return parsed metrics."""
    out = exec_in_container(src_container, ["ping", "-c", "3", "-W", "1", "-q", dst_ip])
    if not out:
        return []

    # Parse ping statistics
    # Standard format:
    # 3 packets transmitted, 3 received, 0% packet loss, time 2003ms
    # rtt min/avg/max/mdev = 0.051/0.112/0.231/0.068 ms
    loss_match = re.search(r"(\d+)% packet loss", out)
    rtt_match = re.search(r"rtt min/avg/max/mdev = ([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+)", out)

    loss_pct = float(loss_match.group(1)) if loss_match else 100.0
    avg_rtt = float(rtt_match.group(2)) if rtt_match else 0.0

    lines = [
        f"ping,url={label},src={NODE_MAP.get(src_container, src_container)},dst={dst_ip} "
        f"average_response_ms={avg_rtt:.3f},percent_packet_loss={loss_pct:.1f}"
    ]
    return lines


def parse_uptime_seconds(uptime_str: str) -> int:
    """Parse FRRouting BGP uptime string to seconds."""
    # Formats: "00:05:23", "2d18h", "never", "05:12"
    if not uptime_str or uptime_str.lower() in ("never", "down"):
        return 0
    
    # Format: d.h.m.s or d:h:m:s
    match = re.match(r"(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", uptime_str)
    if match and any(match.groups()):
        days = int(match.group(1) or 0)
        hours = int(match.group(2) or 0)
        minutes = int(match.group(3) or 0)
        seconds = int(match.group(4) or 0)
        return days * 86400 + hours * 3600 + minutes * 60 + seconds

    # Format HH:MM:SS
    parts = uptime_str.split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    elif len(parts) == 2:
        return int(parts[0]) * 60 + int(parts[1])
        
    return 0


def scrape_bgp_summary(container_name: str, node: str, vrf: str, cmd: str) -> List[str]:
    """Execute and parse show bgp summary json."""
    out = exec_in_container(container_name, cmd.split())
    if not out:
        return []

    lines = []
    try:
        data = json.loads(out)
        # FRRouting BGP JSON has a nested structure per address family (ipv4Unicast, vpn, etc.)
        for af_key, af_data in data.items():
            peers = af_data.get("peers", {})
            for peer_ip, peer_data in peers.items():
                state = peer_data.get("state", "Idle")
                is_est = 1 if state.lower() == "established" else 0
                pfx_rcvd = peer_data.get("pfxRcvd", 0)
                # If prefix received count is actually a state string (e.g. "Active")
                if isinstance(pfx_rcvd, str) and not pfx_rcvd.isdigit():
                    pfx_rcvd = 0

                uptime_str = peer_data.get("uptime", "")
                uptime_sec = parse_uptime_seconds(uptime_str)
                peer_as = peer_data.get("remoteAs", 0)

                lines.append(
                    f"bgp,node={node},vrf={vrf},peer={peer_ip},remote_as={peer_as} "
                    f"established={is_est},prefixes_received={pfx_rcvd},uptime_seconds={uptime_sec}"
                )
    except Exception:
        pass
    return lines


def scrape_ospf_neighbor(container_name: str, node: str) -> List[str]:
    """Execute and parse show ip ospf neighbor json."""
    out = exec_in_container(container_name, ["vtysh", "-c", "show ip ospf neighbor json"])
    if not out:
        return []

    lines = []
    try:
        data = json.loads(out)
        # Format: {"neighbors": {"10.255.0.1": [{"neighborId": ..., "state": "Full/Backup", "interface": ...}]}}
        neighbors = data.get("neighbors", {})
        for n_id, n_list in neighbors.items():
            for n_data in n_list:
                state = n_data.get("state", "Down")
                is_est = 1 if state.lower().startswith("full") else 0
                iface = n_data.get("interface", "")
                addr = n_data.get("address", "")
                
                # State code lookup
                # Full=8, Loading=7, Exchange=6, ExStart=5, 2-Way=4, Init=3, Attempt=2, Down=1
                state_code = 1
                state_lower = state.lower()
                if "full" in state_lower:
                    state_code = 8
                elif "loading" in state_lower:
                    state_code = 7
                elif "exchange" in state_lower:
                    state_code = 6
                elif "exstart" in state_lower:
                    state_code = 5
                elif "2-way" in state_lower:
                    state_code = 4
                elif "init" in state_lower:
                    state_code = 3
                elif "attempt" in state_lower:
                    state_code = 2

                lines.append(
                    f"ospf,node={node},neighbor_id={n_id},neighbor_ip={addr},interface={iface} "
                    f"established={is_est},state_code={state_code}"
                )
    except Exception:
        pass
    return lines


# ── Orchestrator ──────────────────────────────────────────────────────────────

def main():
    metrics = []

    # Parallelize scraping jobs using a ThreadPoolExecutor to finish well within the 10s scraping window
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = []

        # 1. CPU/Memory/Network stats per container
        for cname in CONTAINER_NAMES:
            futures.append(executor.submit(scrape_container_stats, cname))

        # 2. Path active ping probes
        for src, dst, label in PING_PROBES:
            futures.append(executor.submit(scrape_ping_probe, src, dst, label))

        # 3. BGP peering status
        for cname, node, peerings in BGP_PEERINGS:
            for vrf, cmd in peerings:
                futures.append(executor.submit(scrape_bgp_summary, cname, node, vrf, cmd))

        # 4. OSPF status
        for cname, node in OSPF_PEERINGS:
            futures.append(executor.submit(scrape_ospf_neighbor, cname, node))

        # Gather results
        for fut in as_completed(futures):
            try:
                res = fut.result()
                if res:
                    metrics.extend(res)
            except Exception:
                pass

    # Print Influx line protocol metrics to stdout
    for m in metrics:
        print(m)


if __name__ == "__main__":
    main()
