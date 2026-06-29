"""PRAGYA — AI Copilot Service (Prediction + RAG + LLM)

Central orchestration service that combines:
  1. SHAP-grounded prediction context from PostgreSQL
  2. Semantic RAG retrieval from ChromaDB knowledge base
  3. Phi-3 (Ollama) LLM generation — all fully offline
"""
import logging
from typing import AsyncGenerator, Optional

from sqlalchemy.orm import Session

from .rag_svc import RAGService
from .ollama_svc import OllamaService

log = logging.getLogger(__name__)

# ── System prompt ─────────────────────────────────────────────────────────────
_SYSTEM_PROMPT = """You are PRAGYA, an expert AI Network Operations Center (NOC) Copilot.
You are running fully offline in an air-gapped secure network environment.
You have access to real-time network telemetry and a curated knowledge base of runbooks and past incidents.

Your role:
- Explain network anomalies and predicted risks clearly to NOC operators
- Provide step-by-step diagnostic and remediation guidance
- Reference specific commands (vtysh, docker exec, tc, ping) relevant to the FRRouting / Containerlab environment
- Be concise and structured: use bullet points and numbered steps
- Only cite information from the provided context — do not hallucinate facts

If the provided context does not contain enough information to fully answer the query,
state clearly what additional diagnostics are needed."""


class CopilotService:
    def __init__(self, rag_svc: RAGService, ollama_svc: OllamaService):
        self.rag = rag_svc
        self.ollama = ollama_svc

    # ------------------------------------------------------------------
    # Prompt construction
    # ------------------------------------------------------------------

    def _build_alert_context(self, prediction) -> str:
        """Format a prediction DB object into a structured alert block."""
        if not prediction:
            return ""

        lines = [
            "## Active Network Prediction Alert",
            f"- **Node**: `{prediction.node}`",
            f"- **Predicted Issue**: `{prediction.fault_type}`",
            f"- **Risk Score**: {prediction.risk_score:.2f} "
            f"(Confidence: {prediction.confidence:.0%})",
        ]

        if prediction.time_to_impact_seconds:
            tti_min = prediction.time_to_impact_seconds // 60
            tti_sec = prediction.time_to_impact_seconds % 60
            lines.append(
                f"- **Estimated Time to Impact**: {tti_min}m {tti_sec}s"
            )

        if prediction.top_features:
            lines.append("- **Key contributing signals (SHAP):**")
            for feat in prediction.top_features[:4]:
                label = feat.get("label", feat.get("feature", ""))
                direction = feat.get("direction", "elevated")
                value = feat.get("value", 0)
                # Format value based on metric type
                feature_key = feat.get("feature", "")
                if "latency" in feature_key:
                    val_str = f"{value:.1f} ms"
                elif "loss" in feature_key:
                    val_str = f"{value:.2f}%"
                elif "bytes" in feature_key:
                    val_str = f"{value / 1e6:.2f} MB/s"
                elif "cpu" in feature_key:
                    val_str = f"{value:.1f}%"
                else:
                    val_str = f"{value:.4f}"
                lines.append(f"  * {label.capitalize()}: {val_str} → {direction}")

        return "\n".join(lines)

    def _build_prompt(
        self,
        query: str,
        rag_context: str,
        alert_context: str = "",
    ) -> str:
        parts = [_SYSTEM_PROMPT, ""]

        if alert_context:
            parts.append(alert_context)
            parts.append("")

        if rag_context:
            parts.append(rag_context)
            parts.append("")

        parts.append(f"## Operator Query\n{query}")
        parts.append("")
        parts.append(
            "## Your Response\n"
            "Provide a structured, actionable response. "
            "Include specific CLI commands where relevant."
        )
        return "\n".join(parts)

    # ------------------------------------------------------------------
    # Query (non-streaming)
    # ------------------------------------------------------------------

    async def query(self, query: str, prediction=None) -> dict:
        """Execute a full RAG + LLM query cycle and return the response dict."""
        log.info("Copilot query: %s (prediction_id=%s)",
                 query[:80], getattr(prediction, "id", None))

        rag_results = self.rag.retrieve(query, top_k=3)
        rag_context = self.rag.format_context(rag_results)
        alert_context = self._build_alert_context(prediction)
        prompt = self._build_prompt(query, rag_context, alert_context)

        try:
            response_text = await self.ollama.generate(prompt)
        except Exception as exc:
            log.error("Ollama generation failed: %s", exc)
            response_text = (
                "⚠️ LLM service unavailable. "
                "Ensure Ollama is running and the phi3:mini model is loaded.\n\n"
                f"**Retrieved context (unformatted):**\n{rag_context}"
            )

        return {
            "response": response_text,
            "sources": self.rag.get_sources(rag_results),
            "prediction_id": getattr(prediction, "id", None),
        }

    # ------------------------------------------------------------------
    # Streaming query (Server-Sent Events)
    # ------------------------------------------------------------------

    async def query_stream(
        self, query: str, prediction=None
    ) -> AsyncGenerator[str, None]:
        """Stream LLM tokens as they are generated."""
        log.info("Copilot stream query: %s", query[:80])

        rag_results = self.rag.retrieve(query, top_k=3)
        rag_context = self.rag.format_context(rag_results)
        alert_context = self._build_alert_context(prediction)
        prompt = self._build_prompt(query, rag_context, alert_context)
        sources = self.rag.get_sources(rag_results)

        # Yield sources as a structured first chunk so the UI can display them
        import json
        yield json.dumps({"type": "sources", "data": sources})

        try:
            async for chunk in self.ollama.generate_stream(prompt):
                yield json.dumps({"type": "token", "data": chunk})
        except Exception as exc:
            log.error("Ollama stream failed: %s", exc)
            yield json.dumps({
                "type": "error",
                "data": "LLM service unavailable. Check Ollama container status."
            })
