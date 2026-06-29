"""
HEXA OS - AI Hub
=====================
Central AI model management. Routes requests to the best
available model (local Ollama, OpenAI, Anthropic, etc.).
"""

import asyncio
import json
import time
from typing import Optional, Any
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class AIModel:
    """An available AI model."""
    name: str = ""
    provider: str = ""  # ollama, openai, anthropic, local
    model_id: str = ""
    is_available: bool = False
    supports_chat: bool = True
    supports_completion: bool = True
    supports_embedding: bool = False
    max_tokens: int = 4096
    cost_per_1k_input: float = 0.0
    cost_per_1k_output: float = 0.0
    latency_ms: float = 0.0
    description: str = ""

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "provider": self.provider,
            "model_id": self.model_id,
            "is_available": self.is_available,
            "supports_chat": self.supports_chat,
            "supports_completion": self.supports_completion,
            "supports_embedding": self.supports_embedding,
            "max_tokens": self.max_tokens,
            "cost_per_1k_input": self.cost_per_1k_input,
            "cost_per_1k_output": self.cost_per_1k_output,
            "latency_ms": self.latency_ms,
            "description": self.description,
        }


@dataclass
class AIResponse:
    """Response from an AI model."""
    text: str = ""
    model: str = ""
    provider: str = ""
    tokens_used: int = 0
    latency_ms: float = 0.0
    cost: float = 0.0
    finish_reason: str = ""
    cached: bool = False

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "model": self.model,
            "provider": self.provider,
            "tokens_used": self.tokens_used,
            "latency_ms": self.latency_ms,
            "cost": self.cost,
            "finish_reason": self.finish_reason,
            "cached": self.cached,
        }


class AIHub:
    """Central AI model manager.

    Capabilities:
    - Multi-provider support (Ollama, OpenAI, Anthropic)
    - Automatic model selection based on task
    - Request routing and fallback
    - Response caching
    - Usage tracking and cost estimation
    - Model health monitoring
    - Rate limiting
    - Prompt management
    """

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self.models: dict[str, AIModel] = {}
        self._providers: dict[str, Any] = {}
        self._cache: dict[str, AIResponse] = {}
        self._cache_ttl = 300
        self._usage_log: list[dict] = []
        self._initialized = False
        self._primary_provider = "ollama"

    async def initialize(self) -> None:
        """Initialize AI Hub and discover available models."""
        if self._initialized:
            return

        # Detect available providers
        await self._detect_ollama()
        await self._detect_openai()
        await self._detect_anthropic()

        self._initialized = True
        available = sum(1 for m in self.models.values() if m.is_available)
        logger.info(f"AI Hub initialized ({available} models available)")

    async def _detect_ollama(self) -> None:
        """Detect Ollama models."""
        import aiohttp

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    "http://localhost:11434/api/tags",
                    timeout=aiohttp.ClientTimeout(total=5)
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        for model in data.get("models", []):
                            name = model.get("name", "")
                            self.models[f"ollama:{name}"] = AIModel(
                                name=name,
                                provider="ollama",
                                model_id=name,
                                is_available=True,
                                supports_chat=True,
                                supports_completion=True,
                                max_tokens=4096,
                                cost_per_1k_input=0.0,
                                cost_per_1k_output=0.0,
                                description=f"Ollama local model: {name}",
                            )
                        logger.info(f"Detected {len(data.get('models', []))} Ollama models")
        except Exception:
            logger.debug("Ollama not available")

    async def _detect_openai(self) -> None:
        """Detect OpenAI API key."""
        import os
        import aiohttp

        api_key = os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            return

        self._providers["openai"] = api_key

        # Add known OpenAI models
        openai_models = [
            ("gpt-4o", "GPT-4o", "Most capable model", 128000, 0.005, 0.015),
            ("gpt-4o-mini", "GPT-4o Mini", "Fast and affordable", 128000, 0.00015, 0.0006),
            ("gpt-4-turbo", "GPT-4 Turbo", "High intelligence", 128000, 0.01, 0.03),
            ("gpt-3.5-turbo", "GPT-3.5 Turbo", "Fastest", 16385, 0.0005, 0.0015),
            ("text-embedding-3-small", "Embedding Small", "Text embeddings", 8191, 0.00002, 0),
            ("text-embedding-3-large", "Embedding Large", "Text embeddings", 8191, 0.00013, 0),
        ]

        for model_id, name, desc, tokens, cost_in, cost_out in openai_models:
            is_embed = "embedding" in model_id
            self.models[f"openai:{model_id}"] = AIModel(
                name=name,
                provider="openai",
                model_id=model_id,
                is_available=True,
                supports_chat=not is_embed,
                supports_completion=not is_embed,
                supports_embedding=is_embed,
                max_tokens=tokens,
                cost_per_1k_input=cost_in,
                cost_per_1k_output=cost_out,
                description=desc,
            )

        logger.info("OpenAI API detected")

    async def _detect_anthropic(self) -> None:
        """Detect Anthropic API key."""
        import os

        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not api_key:
            return

        self._providers["anthropic"] = api_key

        anthropic_models = [
            ("claude-sonnet-4-20250514", "Claude Sonnet 4", "Balanced performance", 200000, 0.003, 0.015),
            ("claude-3-5-haiku-20241022", "Claude 3.5 Haiku", "Fast and efficient", 200000, 0.001, 0.005),
            ("claude-3-opus-20240229", "Claude 3 Opus", "Most capable", 200000, 0.015, 0.075),
        ]

        for model_id, name, desc, tokens, cost_in, cost_out in anthropic_models:
            self.models[f"anthropic:{model_id}"] = AIModel(
                name=name,
                provider="anthropic",
                model_id=model_id,
                is_available=True,
                supports_chat=True,
                supports_completion=True,
                max_tokens=tokens,
                cost_per_1k_input=cost_in,
                cost_per_1k_output=cost_out,
                description=desc,
            )

        logger.info("Anthropic API detected")

    async def complete(
        self,
        prompt: str,
        model: Optional[str] = None,
        max_tokens: int = 2000,
        temperature: float = 0.7,
        system_prompt: Optional[str] = None,
        use_cache: bool = True,
    ) -> AIResponse:
        """Generate a completion using the best available model."""
        start = time.time()

        # Check cache
        cache_key = f"{model or 'auto'}:{prompt[:200]}"
        if use_cache and cache_key in self._cache:
            cached = self._cache[cache_key]
            if (datetime.now() - datetime.fromisoformat(
                str(datetime.now().date())
            )).total_seconds() < self._cache_ttl:
                cached.cached = True
                return cached

        # Select model
        if not model:
            model_key = self._select_best_model("chat")
        else:
            model_key = model if ":" in model else f"ollama:{model}"

        model_info = self.models.get(model_key)

        if not model_info or not model_info.is_available:
            # Fallback to any available model
            for key, m in self.models.items():
                if m.is_available and m.supports_chat:
                    model_key = key
                    model_info = m
                    break

        if not model_info:
            return AIResponse(
                text="No AI models available. Please configure Ollama or set OPENAI_API_KEY.",
                latency_ms=(time.time() - start) * 1000,
            )

        # Route to provider
        try:
            if model_info.provider == "ollama":
                response = await self._ollama_complete(
                    model_info.model_id, prompt, max_tokens, temperature, system_prompt
                )
            elif model_info.provider == "openai":
                response = await self._openai_complete(
                    model_info.model_id, prompt, max_tokens, temperature, system_prompt
                )
            elif model_info.provider == "anthropic":
                response = await self._anthropic_complete(
                    model_info.model_id, prompt, max_tokens, temperature, system_prompt
                )
            else:
                response = AIResponse(text="Unknown provider")

            response.model = model_info.name
            response.provider = model_info.provider
            response.latency_ms = round((time.time() - start) * 1000, 1)

            # Estimate cost
            if model_info.cost_per_1k_input > 0:
                tokens_est = len(prompt.split()) * 1.3  # rough estimate
                response.cost = (tokens_est / 1000) * model_info.cost_per_1k_input

            # Cache response
            if use_cache:
                self._cache[cache_key] = response

            # Log usage
            self._usage_log.append({
                "model": model_key,
                "tokens": response.tokens_used,
                "latency_ms": response.latency_ms,
                "cost": response.cost,
                "timestamp": datetime.now().isoformat(),
            })

            return response

        except Exception as e:
            logger.error(f"AI completion error ({model_key}): {e}")
            return AIResponse(
                text=f"Error: {str(e)}",
                model=model_info.name,
                provider=model_info.provider,
                latency_ms=(time.time() - start) * 1000,
            )

    async def _ollama_complete(
        self, model: str, prompt: str, max_tokens: int,
        temperature: float, system_prompt: Optional[str]
    ) -> AIResponse:
        """Complete using Ollama."""
        import aiohttp

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        async with aiohttp.ClientSession() as session:
            async with session.post(
                "http://localhost:11434/api/chat",
                json={
                    "model": model,
                    "messages": messages,
                    "stream": False,
                    "options": {
                        "temperature": temperature,
                        "num_predict": max_tokens,
                    },
                },
                timeout=aiohttp.ClientTimeout(total=120)
            ) as resp:
                if resp.status != 200:
                    error = await resp.text()
                    return AIResponse(text=f"Ollama error: {error}")

                data = await resp.json()
                return AIResponse(
                    text=data.get("message", {}).get("content", ""),
                    tokens_used=data.get("eval_count", 0),
                )

    async def _openai_complete(
        self, model: str, prompt: str, max_tokens: int,
        temperature: float, system_prompt: Optional[str]
    ) -> AIResponse:
        """Complete using OpenAI API."""
        import aiohttp

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        api_key = self._providers.get("openai", "")

        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "messages": messages,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                },
                timeout=aiohttp.ClientTimeout(total=60)
            ) as resp:
                if resp.status != 200:
                    error = await resp.text()
                    return AIResponse(text=f"OpenAI error: {error}")

                data = await resp.json()
                choice = data.get("choices", [{}])[0]
                usage = data.get("usage", {})

                return AIResponse(
                    text=choice.get("message", {}).get("content", ""),
                    tokens_used=usage.get("total_tokens", 0),
                    finish_reason=choice.get("finish_reason", ""),
                )

    async def _anthropic_complete(
        self, model: str, prompt: str, max_tokens: int,
        temperature: float, system_prompt: Optional[str]
    ) -> AIResponse:
        """Complete using Anthropic API."""
        import aiohttp

        api_key = self._providers.get("anthropic", "")

        body = {
            "model": model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system_prompt:
            body["system"] = system_prompt

        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json=body,
                timeout=aiohttp.ClientTimeout(total=60)
            ) as resp:
                if resp.status != 200:
                    error = await resp.text()
                    return AIResponse(text=f"Anthropic error: {error}")

                data = await resp.json()
                content = data.get("content", [{}])[0].get("text", "")
                usage = data.get("usage", {})

                return AIResponse(
                    text=content,
                    tokens_used=usage.get("input_tokens", 0) + usage.get("output_tokens", 0),
                    finish_reason=data.get("stop_reason", ""),
                )

    def _select_best_model(self, task_type: str = "chat") -> str:
        """Select the best available model for a task."""
        # Priority: local Ollama > OpenAI > Anthropic
        for key, model in self.models.items():
            if model.is_available and model.provider == "ollama":
                return key

        for key, model in self.models.items():
            if model.is_available and model.provider == "openai":
                if task_type == "chat" and model.model_id == "gpt-4o-mini":
                    return key

        for key, model in self.models.items():
            if model.is_available:
                return key

        return ""

    def list_models(self) -> list[AIModel]:
        """List all available models."""
        return list(self.models.values())

    def get_usage_stats(self) -> dict:
        """Get usage statistics."""
        total_cost = sum(u.get("cost", 0) for u in self._usage_log)
        total_tokens = sum(u.get("tokens", 0) for u in self._usage_log)
        avg_latency = (
            sum(u.get("latency_ms", 0) for u in self._usage_log) /
            max(len(self._usage_log), 1)
        )

        return {
            "total_requests": len(self._usage_log),
            "total_tokens": total_tokens,
            "total_cost": round(total_cost, 4),
            "avg_latency_ms": round(avg_latency, 1),
            "available_models": sum(1 for m in self.models.values() if m.is_available),
        }

    def get_status(self) -> dict:
        return {
            "initialized": self._initialized,
            "models_available": sum(1 for m in self.models.values() if m.is_available),
            "providers": list(self._providers.keys()),
            "primary_provider": self._primary_provider,
        }
