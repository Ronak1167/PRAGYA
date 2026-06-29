"""PRAGYA — RAG Service Wrapper (refactored)

Uses the RAGRetriever from rag/retriever.py via a clean package import
path rather than the fragile sys.path injection in the original version.
The backend container mounts the rag/ directory at /rag, so we configure
PYTHONPATH in docker-compose to include it.
"""
import logging
import os
from ..core.config import settings

log = logging.getLogger(__name__)

CHROMA_URL = os.environ.get("CHROMADB_URL", settings.chromadb_url)
OLLAMA_URL = os.environ.get("OLLAMA_URL", settings.ollama_url)
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", settings.embedding_model)


class RAGService:
    """
    Thin wrapper around RAGRetriever. Handles lazy initialisation so that
    missing ChromaDB on startup does not crash the entire backend.
    """

    def __init__(self):
        self._retriever = None
        self._init_error: str | None = None
        self._try_init()

    def _try_init(self):
        try:
            from retriever import RAGRetriever  # /rag is on PYTHONPATH
            self._retriever = RAGRetriever(chroma_url=CHROMA_URL)
        except Exception as exc:
            self._init_error = str(exc)
            log.warning(
                "RAGRetriever unavailable (ChromaDB may not be running yet): %s", exc
            )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def retrieve(self, query: str, top_k: int = 3) -> list[dict]:
        """Return top_k relevant chunks from the knowledge base."""
        if self._retriever is None:
            self._try_init()          # retry in case ChromaDB came up late
        if self._retriever is None:
            log.warning("RAG retriever unavailable — returning empty context.")
            return []
        try:
            return self._retriever.retrieve(query, top_k=top_k)
        except Exception as exc:
            log.error("RAG retrieval error: %s", exc)
            return []

    def format_context(self, results: list[dict]) -> str:
        """Format retrieved chunks into a structured LLM context block."""
        if not results:
            return "No relevant documentation found in the local knowledge base."

        lines = ["## Retrieved Knowledge Base Context\n"]
        for i, r in enumerate(results, 1):
            lines.append(
                f"### [{i}] Source: {r['source']} (relevance: {r.get('score', 0):.2f})"
            )
            lines.append(r["text"])
            lines.append("")
        return "\n".join(lines)

    def get_sources(self, results: list[dict]) -> list[str]:
        """Return unique source filenames from a result set."""
        seen: set[str] = set()
        sources: list[str] = []
        for r in results:
            s = r.get("source", "unknown")
            if s not in seen:
                seen.add(s)
                sources.append(s)
        return sources
