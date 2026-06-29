"""PRAGYA — Ollama LLM Service"""
import json
import logging
import httpx
from typing import AsyncGenerator
from ..core.config import settings

log = logging.getLogger(__name__)


class OllamaService:
    def __init__(self):
        self.url = settings.ollama_url
        self.model = settings.ollama_model

    async def generate(self, prompt: str) -> str:
        """Generate a complete response."""
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False
                },
                timeout=120.0
            )
            resp.raise_for_status()
            return resp.json()["response"]

    async def generate_stream(self, prompt: str) -> AsyncGenerator[str, None]:
        """Generate a streaming response (Server-Sent Events style)."""
        async with httpx.AsyncClient() as client:
            async with client.stream(
                "POST",
                f"{self.url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": True
                },
                timeout=120.0
            ) as response:
                response.raise_for_status()
                async for chunk in response.aiter_lines():
                    if not chunk:
                        continue
                    try:
                        data = json.loads(chunk)
                        if "response" in data:
                            yield data["response"]
                    except json.JSONDecodeError:
                        log.warning(f"Failed to parse chunk: {chunk}")
