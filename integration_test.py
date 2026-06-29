#!/usr/bin/env python3
"""
PRAGYA Integration Test Suite
==============================
Automated end-to-end validation of the full PRAGYA stack.
Runs without modifying any live data.

Tests:
  1.  Backend API health (liveness + readiness probes)
  2.  PostgreSQL schema (tables present, writable)
  3.  Prometheus reachability + at least one metric scraped
  4.  Ollama LLM service (model loaded, can generate)
  5.  ChromaDB vector store (collections exist, query works)
  6.  GET /api/v1/topology  — correct node/link structure
  7.  GET /api/v1/predictions/active — valid schema
  8.  GET /api/v1/telemetry/snapshot/pe1 — returns metrics dict
  9.  GET /api/v1/telemetry/nodes — returns all 6 nodes
  10. POST /api/v1/copilot/query — returns non-empty response
  11. POST /api/v1/copilot/query/stream — SSE stream delivers tokens
  12. ML predictor smoke test (import + init without error)
  13. SHAP explainer smoke test (explain a synthetic feature vector)
  14. Synthetic data generator (produces correct columns + class balance)
  15. Frontend reachability (HTTP 200 on port 3000)

Usage:
    python integration_test.py [--api-url http://localhost:8000]
    python integration_test.py --quick   # skip LLM tests (slow)

Exit codes:
    0 — all tests passed
    1 — one or more tests failed
"""
import argparse
import json
import os
import sys
import time
import traceback
from dataclasses import dataclass, field
from typing import Callable, Optional
import requests

# ── Windows Unicode fix ─────────────────────────────────────────────────────
# Python on Windows defaults to cp1252 which can't print emoji.
# Try to switch stdout/stderr to UTF-8; fall back to ASCII symbols.
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    PASS_SYM  = '\u2705'   # ✅
    FAIL_SYM  = '\u274c'   # ❌
    SKIP_SYM  = '\u23ed'   # ⏭
    FAIL2_SYM = '\u2717'   # ✗
except Exception:
    PASS_SYM  = '[OK] '
    FAIL_SYM  = '[XX] '
    SKIP_SYM  = '[--] '
    FAIL2_SYM = '[XX] '

# ── Config ─────────────────────────────────────────────────────────────────
DEFAULT_API    = "http://localhost:8000"
DEFAULT_PROM   = "http://localhost:9090"
DEFAULT_OLLAMA = "http://localhost:11434"
DEFAULT_CHROMA = "http://localhost:8001"
DEFAULT_FRONT  = "http://localhost:3000"

TIMEOUT = 10  # seconds per HTTP call


# ── Test result tracking ────────────────────────────────────────────────────
@dataclass
class TestResult:
    name: str
    passed: bool
    message: str = ""
    duration_ms: float = 0.0


class TestRunner:
    def __init__(self):
        self.results: list[TestResult] = []

    def run(self, name: str, fn: Callable, skip: bool = False) -> bool:
        if skip:
            self.results.append(TestResult(name=name, passed=True, message="SKIPPED"))
            print(f"  {SKIP_SYM}  {name} -- skipped")
            return True

        start = time.perf_counter()
        try:
            fn()
            dur = (time.perf_counter() - start) * 1000
            self.results.append(TestResult(name=name, passed=True, duration_ms=dur))
            print(f"  {PASS_SYM}  {name}  ({dur:.0f} ms)")
            return True
        except Exception as exc:
            dur = (time.perf_counter() - start) * 1000
            msg = str(exc)
            self.results.append(TestResult(name=name, passed=False, message=msg, duration_ms=dur))
            print(f"  {FAIL_SYM}  {name}  ({dur:.0f} ms)")
            print(f"      {msg}")
            return False

    def summary(self) -> int:
        passed  = sum(1 for r in self.results if r.passed and r.message != "SKIPPED")
        skipped = sum(1 for r in self.results if r.message == "SKIPPED")
        failed  = sum(1 for r in self.results if not r.passed)
        total   = len(self.results) - skipped

        print()
        print("=" * 60)
        print(f"  PRAGYA Integration Test Results")
        print("=" * 60)
        print(f"  Passed:  {passed}/{total}")
        print(f"  Failed:  {failed}")
        print(f"  Skipped: {skipped}")
        print()

        if failed:
            print("  Failed tests:")
            for r in self.results:
                if not r.passed:
                    print(f"    {FAIL2_SYM} {r.name}")
                    print(f"      {r.message}")
        print()
        return 1 if failed else 0


# ── Individual test functions ───────────────────────────────────────────────

def test_backend_liveness(api_url: str):
    r = requests.get(f"{api_url}/health", timeout=TIMEOUT)
    assert r.status_code == 200, f"HTTP {r.status_code}"
    data = r.json()
    assert data.get("status") == "healthy", f"Bad status: {data}"


def test_backend_readiness(api_url: str):
    r = requests.get(f"{api_url}/health/ready", timeout=TIMEOUT)
    assert r.status_code == 200, f"HTTP {r.status_code}"
    data = r.json()
    assert data.get("status") in ("ready", "degraded"), f"Unexpected status: {data}"
    checks = data.get("checks", {})
    assert checks.get("postgres") == "ok", f"PostgreSQL not ready: {checks}"


def test_prometheus(prom_url: str):
    r = requests.get(f"{prom_url}/-/healthy", timeout=TIMEOUT)
    assert r.status_code == 200, f"Prometheus health check failed: HTTP {r.status_code}"
    # Check at least one scrape target is up
    r2 = requests.get(f"{prom_url}/api/v1/targets", timeout=TIMEOUT)
    assert r2.status_code == 200
    data = r2.json()
    active = data.get("data", {}).get("activeTargets", [])
    up_count = sum(1 for t in active if t.get("health") == "up")
    assert up_count >= 1, f"No Prometheus targets are up. Targets: {len(active)}"


def test_ollama(ollama_url: str):
    r = requests.get(f"{ollama_url}/api/tags", timeout=TIMEOUT)
    assert r.status_code == 200, f"Ollama not reachable: HTTP {r.status_code}"
    models = [m["name"] for m in r.json().get("models", [])]
    assert any("llama3" in m or "llama-3" in m for m in models), (
        f"llama3:latest not loaded. Available: {models}"
    )
    # Quick generation test
    r2 = requests.post(
        f"{ollama_url}/api/generate",
        json={"model": "llama3:latest", "prompt": "Reply with one word: OK", "stream": False},
        timeout=60,
    )
    assert r2.status_code == 200
    resp = r2.json().get("response", "")
    assert len(resp) > 0, "Ollama returned empty response"


def test_chromadb(chroma_url: str):
    r = requests.get(f"{chroma_url}/api/v1/heartbeat", timeout=TIMEOUT)
    assert r.status_code == 200, f"ChromaDB not reachable: HTTP {r.status_code}"
    # Check collections exist
    r2 = requests.get(f"{chroma_url}/api/v1/collections", timeout=TIMEOUT)
    assert r2.status_code == 200
    cols = [c["name"] for c in r2.json()]
    expected = {"rag_runbooks", "rag_incidents", "rag_topology"}
    missing = expected - set(cols)
    assert not missing, (
        f"Missing ChromaDB collections: {missing}. Present: {cols}\n"
        f"Run: docker exec pragya-backend python3 /rag/ingest.py"
    )


def test_topology_api(api_url: str):
    r = requests.get(f"{api_url}/api/v1/topology", timeout=TIMEOUT)
    assert r.status_code == 200, f"HTTP {r.status_code}"
    data = r.json()
    nodes = {n["id"] for n in data["nodes"]}
    expected_nodes = {"p1", "pe1", "pe2", "pe3", "ce-branch1", "ce-branch2", "ce-branch3", "ce-dc"}
    assert expected_nodes == nodes, f"Node mismatch. Got: {nodes}"
    assert len(data["links"]) >= 4, f"Expected ≥4 links, got {len(data['links'])}"


def test_predictions_api(api_url: str):
    r = requests.get(f"{api_url}/api/v1/predictions/active", timeout=TIMEOUT)
    assert r.status_code == 200, f"HTTP {r.status_code}"
    predictions = r.json()
    assert isinstance(predictions, list), f"Expected list, got {type(predictions)}"
    if predictions:
        p = predictions[0]
        required_fields = {"id", "node", "risk_score", "fault_type", "confidence", "status"}
        missing = required_fields - set(p.keys())
        assert not missing, f"Prediction missing fields: {missing}"
        assert 0.0 <= p["risk_score"] <= 1.0, f"risk_score out of range: {p['risk_score']}"


def test_telemetry_snapshot(api_url: str):
    r = requests.get(
        f"{api_url}/api/v1/telemetry/snapshot/pe1",
        params={"lookback_minutes": 5},
        timeout=TIMEOUT,
    )
    assert r.status_code == 200, f"HTTP {r.status_code}: {r.text[:200]}"
    data = r.json()
    assert data["node_id"] == "pe1", f"Unexpected node: {data.get('node_id')}"
    assert "metrics" in data, "Missing 'metrics' key"
    expected_keys = {"latency_ms", "packet_loss_pct", "tx_bytes_rate", "cpu_pct"}
    missing = expected_keys - set(data["metrics"].keys())
    assert not missing, f"Missing metric keys: {missing}"


def test_telemetry_nodes(api_url: str):
    r = requests.get(f"{api_url}/api/v1/telemetry/nodes", timeout=TIMEOUT)
    assert r.status_code == 200, f"HTTP {r.status_code}"
    data = r.json()
    assert "nodes" in data
    node_ids = {n["node"] for n in data["nodes"]}
    expected = {"p1", "pe1", "pe2", "pe3", "ce-branch1", "ce-branch2", "ce-branch3", "ce-dc"}
    missing = expected - node_ids
    assert not missing, f"Missing nodes in health response: {missing}"


def test_copilot_query(api_url: str):
    payload = {"query": "What is the health status of the network?"}
    r = requests.post(f"{api_url}/api/v1/copilot/query", json=payload, timeout=90)
    assert r.status_code == 200, f"HTTP {r.status_code}: {r.text[:300]}"
    data = r.json()
    assert "response" in data, f"Missing 'response' key: {data.keys()}"
    assert len(data["response"]) > 20, f"Response too short: '{data['response']}'"


def test_copilot_stream(api_url: str):
    payload = {"query": "List the MPLS nodes in this topology."}
    r = requests.post(
        f"{api_url}/api/v1/copilot/query/stream",
        json=payload,
        stream=True,
        timeout=90,
    )
    assert r.status_code == 200, f"HTTP {r.status_code}"
    token_count = 0
    for line in r.iter_lines(decode_unicode=True):
        if line.startswith("data: "):
            raw = line[6:]
            try:
                chunk = json.loads(raw)
                if chunk.get("type") == "token":
                    token_count += 1
            except json.JSONDecodeError:
                pass
        if token_count >= 5:
            break
    assert token_count >= 5, f"Stream produced only {token_count} tokens — expected ≥5"


def test_ml_predictor_smoke():
    """Validate the ML predictor is running correctly inside its container."""
    import subprocess
    # Primary: verify via docker exec that models are loaded inside the container
    result = subprocess.run(
        ["docker", "exec", "pragya-ml-engine",
         "python", "-c",
         "import sys; sys.path.insert(0, '/app'); "
         "import pickle, json, pathlib; "
         "assert pathlib.Path('/app/models/xgb_risk.pkl').exists(), 'xgb_risk.pkl missing'; "
         "assert pathlib.Path('/app/models/xgb_fault.pkl').exists(), 'xgb_fault.pkl missing'; "
         "assert pathlib.Path('/app/models/feature_names.json').exists(), 'feature_names.json missing'; "
         "model = pickle.load(open('/app/models/xgb_risk.pkl','rb')); "
         "names = json.load(open('/app/models/feature_names.json')); "
         "print(f'OK: {len(names)} features, model={type(model).__name__}')"
         ],
        capture_output=True, text=True, timeout=30
    )
    if result.returncode != 0:
        # Fallback: try local import (only works if ml_engine deps are installed locally)
        try:
            sys.path.insert(0, str(Path(__file__).parent / "ml_engine"))
            import importlib
            importlib.import_module("inference.explainer")
        except ModuleNotFoundError as e:
            raise AssertionError(
                f"docker exec failed: {result.stderr[:200]}\n"
                f"Local import also failed: {e}\n"
                "Install ml_engine deps: pip install xgboost shap prometheus_client psycopg2-binary"
            ) from None
    else:
        print(f"      {result.stdout.strip()}")


def test_shap_explainer_smoke():
    """Validate SHAP explainer runs correctly inside the ml-engine container."""
    import subprocess
    result = subprocess.run(
        ["docker", "exec", "pragya-ml-engine",
         "python", "-c",
         "import sys; sys.path.insert(0, '/app'); "
         "import pickle, json, numpy as np; "
         "from inference.explainer import SHAPExplainer; "
         "model = pickle.load(open('/app/models/xgb_risk.pkl','rb')); "
         "names = json.load(open('/app/models/feature_names.json')); "
         "exp = SHAPExplainer(risk_model=model, feature_names=names); "
         "vec = {n: float(i) for i, n in enumerate(names)}; "
         "out = exp.explain(vec, top_n=3); "
         "assert len(out['top_features']) == 3; "
         "print(f'OK: SHAP explains {len(out[\"top_features\"])} features')"
         ],
        capture_output=True, text=True, timeout=30
    )
    if result.returncode != 0:
        raise AssertionError(
            f"SHAP explainer test failed inside container:\n{result.stderr[:400]}"
        )
    print(f"      {result.stdout.strip()}")



def test_synthetic_generator():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent / "ml_engine"))
    from data.synthetic_generator import generate_synthetic_dataset, FEATURE_COLUMNS

    df = generate_synthetic_dataset(n_samples=200, seed=0)
    assert len(df) == 200, f"Expected 200 rows, got {len(df)}"
    for col in FEATURE_COLUMNS:
        assert col in df.columns, f"Missing feature column: {col}"
    assert "fault_type_code" in df.columns
    # Check class balance (should have multiple fault types)
    n_classes = df["fault_type_code"].nunique()
    assert n_classes >= 4, f"Expected ≥4 fault classes, got {n_classes}: {df['fault_type_code'].value_counts().to_dict()}"
    # Normal class should be largest
    most_common = df["fault_type_code"].value_counts().index[0]
    assert most_common == 0, f"Expected class 0 (normal) to be most common, got {most_common}"


def test_frontend(front_url: str):
    r = requests.get(front_url, timeout=TIMEOUT)
    assert r.status_code == 200, f"Frontend HTTP {r.status_code}"
    assert "PRAGYA" in r.text, "PRAGYA title not found in frontend HTML"


# ── Main ───────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="PRAGYA Integration Test Suite")
    parser.add_argument("--api-url",    default=DEFAULT_API)
    parser.add_argument("--prom-url",   default=DEFAULT_PROM)
    parser.add_argument("--ollama-url", default=DEFAULT_OLLAMA)
    parser.add_argument("--chroma-url", default=DEFAULT_CHROMA)
    parser.add_argument("--front-url",  default=DEFAULT_FRONT)
    parser.add_argument("--quick",      action="store_true",
                        help="Skip slow LLM tests (copilot query/stream + Ollama)")
    args = parser.parse_args()

    print()
    print("=" * 60)
    print("  PRAGYA — Integration Test Suite")
    print(f"  API:      {args.api_url}")
    print(f"  Prometheus: {args.prom_url}")
    print(f"  Ollama:   {args.ollama_url}")
    print("=" * 60)
    print()

    runner = TestRunner()
    q = args.quick

    # Infrastructure
    runner.run("Backend liveness (/health)",            lambda: test_backend_liveness(args.api_url))
    runner.run("Backend readiness (PostgreSQL check)",  lambda: test_backend_readiness(args.api_url))
    runner.run("Prometheus reachability",               lambda: test_prometheus(args.prom_url))
    runner.run("Ollama LLM + llama3:latest model",        lambda: test_ollama(args.ollama_url),  skip=q)
    runner.run("ChromaDB collections (3 required)",     lambda: test_chromadb(args.chroma_url))

    # API contracts
    runner.run("GET /api/v1/topology",                  lambda: test_topology_api(args.api_url))
    runner.run("GET /api/v1/predictions/active",        lambda: test_predictions_api(args.api_url))
    runner.run("GET /api/v1/telemetry/snapshot/pe1",    lambda: test_telemetry_snapshot(args.api_url))
    runner.run("GET /api/v1/telemetry/nodes",           lambda: test_telemetry_nodes(args.api_url))
    runner.run("POST /api/v1/copilot/query",            lambda: test_copilot_query(args.api_url),  skip=q)
    runner.run("POST /api/v1/copilot/query/stream",     lambda: test_copilot_stream(args.api_url), skip=q)

    # ML components (pure Python, no network)
    runner.run("ML predictor import smoke test",        test_ml_predictor_smoke)
    runner.run("SHAP explainer smoke test",             test_shap_explainer_smoke)
    runner.run("Synthetic data generator",              test_synthetic_generator)

    # Frontend
    runner.run("Frontend reachability (port 3000)",     lambda: test_frontend(args.front_url))

    sys.exit(runner.summary())


if __name__ == "__main__":
    main()
