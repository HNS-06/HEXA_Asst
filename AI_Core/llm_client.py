"""
HEXA OS - LLM Client
========================
Provides asynchronous interfaces for interacting with LLM providers.
Supports Ollama (primary local engine) and OpenAI (cloud/compatible fallback)
with built-in retry mechanisms and seamless graceful degradation.
"""

import asyncio
import os
from typing import Optional, Any, Union
from loguru import logger

# Guard imports for optional dependencies
try:
    import httpx
except ImportError:
    logger.warning("httpx package is not installed. Remote LLM calls will fail.")
    httpx = None

try:
    from openai import AsyncOpenAI
except ImportError:
    logger.warning("openai package is not installed. OpenAI fallback will be unavailable.")
    AsyncOpenAI = None


class OpenAIClient:
    """Fallback LLM client that calls OpenAI or OpenAI-compatible APIs."""

    def __init__(self, config=None) -> None:
        self.config = config
        
        # Read API key from config or environment variables
        self.api_key = ""
        if config and hasattr(config, "llm"):
            self.api_key = config.llm.openai_api_key
        if not self.api_key:
            self.api_key = os.getenv("OPENAI_API_KEY", "")

        # Base URL for custom/local OpenAI-compatible endpoints (e.g. LM Studio, vLLM)
        self.base_url = os.getenv("OPENAI_BASE_URL", None)

        self.model = "gpt-4o-mini"
        self.embedding_model = "text-embedding-3-small"
        self.timeout = 30
        
        if config and hasattr(config, "llm"):
            self.timeout = getattr(config.llm, "timeout_seconds", 30)

        # Initialize the OpenAI client if library is present
        if AsyncOpenAI and self.api_key:
            self.client = AsyncOpenAI(api_key=self.api_key, base_url=self.base_url)
        else:
            self.client = None

    async def is_available(self) -> bool:
        """Check if the OpenAI client is configured and importable."""
        return AsyncOpenAI is not None and self.client is not None and bool(self.api_key)

    async def complete(self, prompt: str, **kwargs) -> str:
        """Generate a text completion for a single prompt."""
        if not await self.is_available():
            logger.error("OpenAIClient: OpenAI library or API key is not configured.")
            return "Error: OpenAI fallback is not configured."

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                timeout=self.timeout,
                **kwargs
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            logger.error(f"OpenAIClient complete request failed: {e}")
            return f"Error: OpenAI request failed ({e})"

    async def chat(self, messages: list[dict[str, str]], **kwargs) -> str:
        """Perform a multi-turn chat completion."""
        if not await self.is_available():
            logger.error("OpenAIClient: OpenAI library or API key is not configured.")
            return "Error: OpenAI fallback is not configured."

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                timeout=self.timeout,
                **kwargs
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            logger.error(f"OpenAIClient chat request failed: {e}")
            return f"Error: OpenAI request failed ({e})"

    async def embed(self, text: str, **kwargs) -> list[float]:
        """Generate vector embeddings for a given text input."""
        if not await self.is_available():
            logger.error("OpenAIClient: OpenAI library or API key is not configured.")
            return []

        try:
            response = await self.client.embeddings.create(
                model=self.embedding_model,
                input=text,
                timeout=self.timeout,
                **kwargs
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"OpenAIClient embedding request failed: {e}")
            return []


class OllamaClient:
    """Primary LLM client using local Ollama REST API, with fallback to OpenAI."""

    def __init__(self, config=None) -> None:
        self.config = config
        
        # Read parameters from config
        self.url = "http://localhost:11434"
        self.model = "llama3.1"
        self.embedding_model = "nomic-embed-text"
        self.timeout = 30
        self.max_retries = 3

        if config and hasattr(config, "llm"):
            self.url = getattr(config.llm, "ollama_url", "http://localhost:11434")
            self.model = getattr(config.llm, "default_model", "llama3.1")
            self.embedding_model = getattr(config.llm, "embedding_model", "nomic-embed-text")
            self.timeout = getattr(config.llm, "timeout_seconds", 30)
            self.max_retries = getattr(config.llm, "max_retries", 3)

        # Fallback OpenAI client
        self.fallback_client = OpenAIClient(config)

    async def is_available(self) -> bool:
        """Check if local Ollama server is reachable."""
        if not httpx:
            return False
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                response = await client.get(self.url)
                return response.status_code == 200
        except Exception:
            return False

    async def _request_with_retry(self, method: str, endpoint: str, json_data: dict) -> httpx.Response:
        """Execute a request to Ollama with retry logic and exponential backoff."""
        if not httpx:
            raise RuntimeError("httpx package is not installed.")

        last_err = None
        for attempt in range(self.max_retries):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    url = f"{self.url.rstrip('/')}{endpoint}"
                    if method.upper() == "POST":
                        response = await client.post(url, json=json_data)
                    else:
                        response = await client.get(url)
                    response.raise_for_status()
                    return response
            except Exception as e:
                last_err = e
                logger.warning(f"Ollama connection attempt {attempt + 1}/{self.max_retries} failed: {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
        raise last_err

    async def complete(self, prompt: str, **kwargs) -> str:
        """Generate text completion. Fallback to OpenAI if Ollama is offline."""
        if await self.is_available():
            try:
                payload = {
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    **kwargs
                }
                response = await self._request_with_retry("POST", "/api/generate", payload)
                return response.json().get("response", "")
            except Exception as e:
                logger.warning(f"Ollama complete request failed, falling back to OpenAI: {e}")
        else:
            logger.info("Ollama is unavailable, attempting OpenAI fallback for completion.")

        # Clean/filter Ollama-specific keys from kwargs for OpenAI API
        clean_kwargs = {k: v for k, v in kwargs.items() if k in ("temperature", "top_p", "max_tokens", "n", "stop")}
        return await self.fallback_client.complete(prompt, **clean_kwargs)

    async def chat(self, messages: list[dict[str, str]], **kwargs) -> str:
        """Execute chat completion. Fallback to OpenAI if Ollama is offline."""
        if await self.is_available():
            try:
                payload = {
                    "model": self.model,
                    "messages": messages,
                    "stream": False,
                    **kwargs
                }
                response = await self._request_with_retry("POST", "/api/chat", payload)
                return response.json().get("message", {}).get("content", "")
            except Exception as e:
                logger.warning(f"Ollama chat request failed, falling back to OpenAI: {e}")
        else:
            logger.info("Ollama is unavailable, attempting OpenAI fallback for chat.")

        clean_kwargs = {k: v for k, v in kwargs.items() if k in ("temperature", "top_p", "max_tokens", "n", "stop")}
        return await self.fallback_client.chat(messages, **clean_kwargs)

    async def embed(self, text: str, **kwargs) -> list[float]:
        """Generate embeddings. Fallback to OpenAI if Ollama is offline."""
        if await self.is_available():
            try:
                # 1. Try newer /api/embed API (standard in recent Ollama versions)
                try:
                    payload = {
                        "model": self.embedding_model,
                        "input": text,
                        **kwargs
                    }
                    response = await self._request_with_retry("POST", "/api/embed", payload)
                    data = response.json()
                    if "embeddings" in data and data["embeddings"]:
                        return data["embeddings"][0]
                    if "embedding" in data:
                        return data["embedding"]
                except Exception as ex:
                    logger.debug(f"Ollama /api/embed failed, trying /api/embeddings: {ex}")

                # 2. Try older /api/embeddings API fallback
                payload = {
                    "model": self.embedding_model,
                    "prompt": text,
                    **kwargs
                }
                response = await self._request_with_retry("POST", "/api/embeddings", payload)
                return response.json().get("embedding", [])

            except Exception as e:
                logger.warning(f"Ollama embedding request failed, falling back to OpenAI: {e}")
        else:
            logger.info("Ollama is unavailable, attempting OpenAI fallback for embedding.")

        clean_kwargs = {k: v for k, v in kwargs.items() if k in ("encoding_format", "dimensions", "user")}
        return await self.fallback_client.embed(text, **clean_kwargs)


class LLMClientFactory:
    """Factory to construct the appropriate LLM client from current settings."""

    @staticmethod
    def get_client(config=None) -> Union[OllamaClient, OpenAIClient]:
        """Return the client instance configured by the config."""
        provider = "ollama"
        if config and hasattr(config, "llm"):
            provider = getattr(config.llm, "provider", "ollama").lower()

        if provider == "openai":
            logger.info("Initializing OpenAIClient as configured primary LLM.")
            return OpenAIClient(config)
        elif provider == "ollama":
            logger.info("Initializing OllamaClient as configured primary LLM.")
            return OllamaClient(config)
        else:
            logger.warning(f"Unsupported LLM provider '{provider}', falling back to Ollama.")
            return OllamaClient(config)
