"""
PRAGYA RAG — Knowledge Base Ingestion Script
Reads all Markdown documents from knowledge_base/, embeds them using
the nomic-embed-text model via Ollama, and upserts into ChromaDB.

Usage:
    python ingest.py
    python ingest.py --kb-dir ./knowledge_base --chroma-url http://localhost:8001
"""

import argparse
import hashlib
import logging
import os
import re
from pathlib import Path
from typing import Generator

import chromadb
import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
log = logging.getLogger("rag-ingest")

CHROMA_URL = os.environ.get("CHROMADB_URL", "http://localhost:8001")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "nomic-embed-text")
KB_DIR = Path(__file__).parent / "knowledge_base"
CHUNK_SIZE = 500      # characters per chunk
CHUNK_OVERLAP = 100   # overlap between chunks

COLLECTIONS = {
    "runbooks": "rag_runbooks",
    "incidents": "rag_incidents",
    "topology": "rag_topology",
}


def get_embedding(text: str) -> list[float]:
    """Get embedding vector from Ollama. Tries /api/embed first (newer), then /api/embeddings."""
    import urllib.request
    import json
    for endpoint in ["/api/embed", "/api/embeddings"]:
        try:
            payload = {"model": EMBEDDING_MODEL}
            if endpoint == "/api/embed":
                payload["input"] = text
            else:
                payload["prompt"] = text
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
            log.warning("Embedding error on %s: %s", endpoint, e)
            continue
    raise RuntimeError(f"Could not get embedding from Ollama at {OLLAMA_URL}")


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE,
               overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Split text into overlapping chunks safely without infinite looping."""
    if len(text) <= chunk_size:
        return [text.strip()] if len(text.strip()) > 50 else []

    chunks = []
    start = 0
    while start < len(text):
        if len(text) - start <= chunk_size:
            chunks.append(text[start:].strip())
            break
        end = start + chunk_size
        chunk = text[start:end]
        # Try to end at a sentence or paragraph boundary
        for boundary in ["\n\n", "\n", ". "]:
            last = chunk.rfind(boundary)
            if last > chunk_size // 2:
                chunk = chunk[:last + len(boundary)]
                break
        chunks.append(chunk.strip())
        start += len(chunk) - overlap
    return [c for c in chunks if len(c) > 50]


def doc_id(file_path: Path, chunk_idx: int) -> str:
    """Generate a stable document ID."""
    content = f"{file_path.name}::{chunk_idx}"
    return hashlib.md5(content.encode()).hexdigest()


def ingest_directory(collection: chromadb.Collection, directory: Path,
                     category: str):
    """Ingest all .md files from a directory into ChromaDB."""
    md_files = list(directory.glob("**/*.md"))
    log.info("Found %d documents in %s", len(md_files), directory)

    total_chunks = 0
    for file_path in md_files:
        text = file_path.read_text(encoding="utf-8")
        chunks = chunk_text(text)
        log.info("  %s → %d chunks", file_path.name, len(chunks))

        ids, embeddings, documents, metadatas = [], [], [], []

        for idx, chunk in enumerate(chunks):
            cid = doc_id(file_path, idx)
            try:
                emb = get_embedding(chunk)
            except Exception:
                log.warning("Skipping chunk %d of %s (embedding failed)", idx, file_path.name)
                continue

            ids.append(cid)
            embeddings.append(emb)
            documents.append(chunk)
            metadatas.append({
                "source": file_path.name,
                "category": category,
                "chunk_index": idx,
                "file_path": str(file_path),
            })

        if ids:
            # Upsert in batches of 100
            batch_size = 100
            for i in range(0, len(ids), batch_size):
                collection.upsert(
                    ids=ids[i:i+batch_size],
                    embeddings=embeddings[i:i+batch_size],
                    documents=documents[i:i+batch_size],
                    metadatas=metadatas[i:i+batch_size],
                )
            total_chunks += len(ids)

    log.info("Ingested %d total chunks for category '%s'.", total_chunks, category)
    return total_chunks


def main(kb_dir: Path, chroma_url: str):
    log.info("Connecting to ChromaDB at %s", chroma_url)

    # Parse host and port robustly from URL like http://chromadb:8000
    url_no_scheme = chroma_url.replace("http://", "").replace("https://", "")
    if ":" in url_no_scheme:
        chroma_host, chroma_port_str = url_no_scheme.rsplit(":", 1)
        chroma_port = int(chroma_port_str.split("/")[0])  # strip any path
    else:
        chroma_host = url_no_scheme
        chroma_port = 8000

    client = chromadb.HttpClient(host=chroma_host, port=chroma_port)
    log.info("ChromaDB connected: %s", client.heartbeat())

    log.info("Ensuring embedding model '%s' is available in Ollama...", EMBEDDING_MODEL)
    try:
        # Check if model is already present
        existing = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5).json()
        model_names = [m["name"] for m in existing.get("models", [])]
        if any(EMBEDDING_MODEL in n for n in model_names):
            log.info("Embedding model already present — skipping pull.")
        else:
            log.info("Pulling %s ...", EMBEDDING_MODEL)
            requests.post(f"{OLLAMA_URL}/api/pull",
                          json={"name": EMBEDDING_MODEL}, timeout=300).raise_for_status()
            log.info("Embedding model ready.")
    except Exception as e:
        log.warning("Could not verify/pull embedding model: %s. Continuing anyway.", e)

    # Create/get collections
    collections_map = {}
    for category, collection_name in COLLECTIONS.items():
        col = client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )
        collections_map[category] = col
        log.info("Collection '%s' ready (%d existing docs).", collection_name, col.count())

    # Ingest each category
    for category, collection in collections_map.items():
        category_dir = kb_dir / category
        if category_dir.exists():
            ingest_directory(collection, category_dir, category)
        else:
            log.warning("Directory %s not found, skipping.", category_dir)

    log.info("✓ Knowledge base ingestion complete.")
    for category, col in collections_map.items():
        log.info("  [%s] %d document chunks indexed.", category, col.count())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PRAGYA RAG Ingestion")
    parser.add_argument("--kb-dir", type=Path, default=KB_DIR)
    parser.add_argument("--chroma-url", default=CHROMA_URL)
    args = parser.parse_args()
    main(args.kb_dir, args.chroma_url)
