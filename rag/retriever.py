"""
PRAGYA RAG — Semantic Retriever
Queries ChromaDB collections to retrieve relevant document chunks
for a given query string. Used by the backend copilot service.
"""

import logging
import os
from typing import Optional

import chromadb
import requests

log = logging.getLogger(__name__)

CHROMA_URL = os.environ.get("CHROMADB_URL", "http://localhost:8001")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "nomic-embed-text")

COLLECTION_NAMES = {
    "runbooks": "rag_runbooks",
    "incidents": "rag_incidents",
    "topology": "rag_topology",
}


class RAGRetriever:
    """Semantic search over all PRAGYA knowledge base collections."""

    def __init__(self, chroma_url: str = CHROMA_URL):
        url_no_scheme = chroma_url.replace("http://", "").replace("https://", "")
        if ":" in url_no_scheme:
            host, port_str = url_no_scheme.rsplit(":", 1)
            port = int(port_str.split("/")[0])
        else:
            host, port = url_no_scheme, 8000
        self.client = chromadb.HttpClient(host=host, port=port)
        self._collections: dict = {}
        self._init_collections()

    def _init_collections(self):
        for category, name in COLLECTION_NAMES.items():
            try:
                col = self.client.get_or_create_collection(
                    name=name,
                    metadata={"hnsw:space": "cosine"}
                )
                self._collections[category] = col
            except Exception as e:
                log.warning("Could not initialize collection %s: %s", name, e)

    def _embed(self, text: str) -> list[float]:
        """Generate embedding using Ollama (tries /api/embed then /api/embeddings)."""
        import urllib.request
        import json
        for endpoint, payload_key in [("/api/embed", "input"), ("/api/embeddings", "prompt")]:
            try:
                payload = {"model": EMBEDDING_MODEL, payload_key: text}
                req = urllib.request.Request(
                    f"{OLLAMA_URL}{endpoint}",
                    data=json.dumps(payload).encode('utf-8'),
                    headers={'Content-Type': 'application/json'}
                )
                with urllib.request.urlopen(req, timeout=30) as response:
                    data = json.loads(response.read().decode('utf-8'))
                if "embeddings" in data:
                    return data["embeddings"][0]
                if "embedding" in data:
                    return data["embedding"]
            except Exception as e:
                continue
        raise RuntimeError(f"Could not get embedding from Ollama at {OLLAMA_URL}")

    def retrieve(self, query: str, top_k: int = 5,
                 categories: Optional[list[str]] = None) -> list[dict]:
        """
        Retrieve top_k most relevant document chunks for the query.
        
        Args:
            query: Natural language query string
            top_k: Number of results to return per collection
            categories: Which collections to search (None = all)
        
        Returns:
            List of dicts: {text, source, category, score, chunk_index}
        """
        if not query.strip():
            return []

        try:
            query_embedding = self._embed(query)
        except Exception as e:
            log.error("Embedding failed: %s", e)
            return []

        search_in = categories or list(COLLECTION_NAMES.keys())
        results = []

        for category in search_in:
            col = self._collections.get(category)
            if col is None:
                continue
            if col.count() == 0:
                log.debug("Collection %s is empty, skipping.", category)
                continue

            try:
                resp = col.query(
                    query_embeddings=[query_embedding],
                    n_results=min(top_k, col.count()),
                    include=["documents", "metadatas", "distances"]
                )
                for doc, meta, dist in zip(
                    resp["documents"][0],
                    resp["metadatas"][0],
                    resp["distances"][0]
                ):
                    results.append({
                        "text": doc,
                        "source": meta.get("source", "unknown"),
                        "category": category,
                        "score": round(1 - dist, 4),  # cosine similarity
                        "chunk_index": meta.get("chunk_index", 0),
                    })
            except Exception as e:
                log.error("Query failed for collection %s: %s", category, e)

        # Sort by score descending, return top_k overall
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]

    def format_context(self, results: list[dict]) -> str:
        """Format retrieved chunks into a structured LLM context block."""
        if not results:
            return "No relevant documentation found in the knowledge base."

        lines = ["## Retrieved Knowledge Base Context\n"]
        for i, r in enumerate(results, 1):
            lines.append(f"### [{i}] Source: {r['source']} (relevance: {r['score']:.2f})")
            lines.append(r["text"])
            lines.append("")

        return "\n".join(lines)

    def get_sources(self, results: list[dict]) -> list[str]:
        """Extract unique source filenames from results."""
        seen = set()
        sources = []
        for r in results:
            s = r["source"]
            if s not in seen:
                seen.add(s)
                sources.append(s)
        return sources
