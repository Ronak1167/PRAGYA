"""PRAGYA — Telemetry Snapshot API

Provides time-series metric snapshots from Prometheus for the NOC dashboard.
All queries use Prometheus HTTP API range queries with correct RFC-3339 timestamps.
"""
import logging
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import APIRouter, HTTPException, Query

from ..core.config import settings

router = APIRouter()
log = logging.getLogger(__name__)

# ── Prometheus query templates per node ───────────────────────────────────────
# These match the metric names output by collect_telemetry.py via Telegraf
NODE_QUERIES = {
    "latency_ms": 'ping_average_response_ms{{url=~".*{node}.*"}}',
    "packet_loss_pct": 'ping_percent_packet_loss{{url=~".*{node}.*"}}',
    "tx_bytes_rate": 'rate(net_bytes_sent{{interface="eth1",node="{node}"}}[2m]) * 8 / 1e6',
    "rx_bytes_rate": 'rate(net_bytes_recv{{interface="eth1",node="{node}"}}[2m]) * 8 / 1e6',
    "tx_errors_rate": 'rate(net_err_out{{interface="eth1",node="{node}"}}[2m])',
    "cpu_pct": 'rate(container_cpu_usage_seconds_total{{node="{node}"}}[2m]) * 100',
    "bgp_established": 'bgp_established{{node="{node}"}}',
    "ospf_established": 'ospf_established{{node="{node}"}}',
    "memory_bytes": 'container_memory_usage_bytes{{node="{node}"}}',
}

VALID_NODES = {"p1", "pe1", "pe2", "pe3", "ce-branch1", "ce-branch2", "ce-branch3", "ce-dc"}


async def _query_range(
    client: httpx.AsyncClient,
    query: str,
    start: datetime,
    end: datetime,
    step: str = "30s",
) -> list[dict]:
    """Execute a Prometheus range query and return the result list."""
    try:
        resp = await client.get(
            f"{settings.prometheus_url}/api/v1/query_range",
            params={
                "query": query,
                "start": start.isoformat(),
                "end": end.isoformat(),
                "step": step,
            },
            timeout=8.0,
        )
        data = resp.json()
        if data.get("status") == "success":
            return data["data"]["result"]
    except Exception as exc:
        log.warning("Prometheus range query failed for '%s': %s", query[:60], exc)
    return []


@router.get("/snapshot/{node_id}")
async def get_telemetry_snapshot(
    node_id: str,
    lookback_minutes: int = Query(default=60, ge=5, le=1440),
    step: str = Query(default="30s"),
):
    """
    Return the last `lookback_minutes` of key telemetry metrics for a node.

    Response format:
    {
      "node_id": "pe1",
      "metrics": {
        "latency_ms": [{"t": <unix_ts>, "v": <float>}, ...],
        "packet_loss_pct": [...],
        "tx_bytes_rate": [...],   // Mbps
        ...
      }
    }
    """
    # Normalise and validate node id
    node_id = node_id.lower().strip()
    if node_id not in VALID_NODES:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown node '{node_id}'. Valid nodes: {sorted(VALID_NODES)}",
        )

    end_ts = datetime.now(timezone.utc)
    start_ts = end_ts - timedelta(minutes=lookback_minutes)

    results: dict[str, list] = {}

    async with httpx.AsyncClient() as client:
        for metric_name, query_template in NODE_QUERIES.items():
            query = query_template.format(node=node_id)
            raw = await _query_range(client, query, start_ts, end_ts, step=step)

            if raw:
                # Use the first series (most specific match)
                values = raw[0].get("values", [])
                results[metric_name] = [
                    {"t": float(v[0]), "v": float(v[1])}
                    for v in values
                    if v[1] not in ("NaN", "+Inf", "-Inf")
                ]
            else:
                results[metric_name] = []

    return {
        "node_id": node_id,
        "start": start_ts.isoformat(),
        "end": end_ts.isoformat(),
        "step": step,
        "metrics": results,
    }


async def _query_instant(
    client: httpx.AsyncClient,
    query: str,
) -> list[dict]:
    """Execute a Prometheus instant query and return the result list."""
    try:
        resp = await client.get(
            f"{settings.prometheus_url}/api/v1/query",
            params={"query": query},
            timeout=3.0,
        )
        data = resp.json()
        if data.get("status") == "success":
            return data["data"]["result"]
    except Exception as exc:
        log.warning("Prometheus instant query failed for '%s': %s", query[:60], exc)
    return []


@router.get("/nodes")
async def get_all_nodes_snapshot():
    """
    Return the latest (instant) risk-relevant metrics for ALL nodes.
    Used by the topology map to colour-code nodes by health status.
    """
    import asyncio

    end_ts = datetime.now(timezone.utc)
    node_summaries: dict[str, dict] = {}

    metric_names = [
        "latency_ms", "packet_loss_pct", "bgp_established",
        "cpu_pct", "memory_bytes", "ospf_established",
        "tx_bytes_rate", "rx_bytes_rate"
    ]

    async with httpx.AsyncClient() as client:
        tasks = []
        for node in VALID_NODES:
            for metric in metric_names:
                query = NODE_QUERIES[metric].format(node=node)
                tasks.append((node, metric, _query_instant(client, query)))

        keys = [(t[0], t[1]) for t in tasks]
        results = await asyncio.gather(*(t[2] for t in tasks))

        for node in VALID_NODES:
            node_summaries[node] = {"node": node}
            for m in metric_names:
                node_summaries[node][m] = None

        for (node, metric), raw in zip(keys, results):
            if raw and raw[0].get("value"):
                val = raw[0]["value"][1]
                try:
                    node_summaries[node][metric] = float(val)
                except (ValueError, TypeError):
                    pass

    return {"nodes": list(node_summaries.values()), "timestamp": end_ts.isoformat()}
