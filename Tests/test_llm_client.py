"""
HEXA OS - Test Suite for LLM Client
======================================
Tests the Ollama and OpenAI LLM clients, ensuring graceful degradation,
proper mock responses, and correct client factory selection.
"""

import sys
import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

# Add project root directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from AI_Core.llm_client import OllamaClient, OpenAIClient, LLMClientFactory
from AI_Core.config_manager import config


class TestOllamaClient:
    """Unit tests for the Ollama client."""

    @pytest.mark.asyncio
    async def test_ollama_is_available_true(self):
        """Test is_available returns True when Ollama server is responding."""
        client = OllamaClient()
        with patch("httpx.AsyncClient.get") as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_get.return_value = mock_response

            available = await client.is_available()
            assert available is True
            mock_get.assert_called_once_with(client.url)

    @pytest.mark.asyncio
    async def test_ollama_is_available_false(self):
        """Test is_available returns False when Ollama server is offline."""
        client = OllamaClient()
        with patch("httpx.AsyncClient.get") as mock_get:
            mock_get.side_effect = Exception("Connection refused")

            available = await client.is_available()
            assert available is False

    @pytest.mark.asyncio
    async def test_ollama_complete_success(self):
        """Test complete() generates response when Ollama is available."""
        client = OllamaClient()
        with patch.object(client, "is_available", return_value=True):
            with patch.object(client, "_request_with_retry") as mock_request:
                mock_response = MagicMock()
                mock_response.json.return_value = {"response": "This is a test response"}
                mock_request.return_value = mock_response

                result = await client.complete("Test prompt")
                assert result == "This is a test response"
                mock_request.assert_called_once_with(
                    "POST",
                    "/api/generate",
                    {
                        "model": client.model,
                        "prompt": "Test prompt",
                        "stream": False
                    }
                )

    @pytest.mark.asyncio
    async def test_ollama_chat_success(self):
        """Test chat() generates response when Ollama is available."""
        client = OllamaClient()
        messages = [{"role": "user", "content": "Hello"}]
        with patch.object(client, "is_available", return_value=True):
            with patch.object(client, "_request_with_retry") as mock_request:
                mock_response = MagicMock()
                mock_response.json.return_value = {
                    "message": {"role": "assistant", "content": "Hi there"}
                }
                mock_request.return_value = mock_response

                result = await client.chat(messages)
                assert result == "Hi there"
                mock_request.assert_called_once_with(
                    "POST",
                    "/api/chat",
                    {
                        "model": client.model,
                        "messages": messages,
                        "stream": False
                    }
                )

    @pytest.mark.asyncio
    async def test_ollama_embed_success(self):
        """Test embed() returns embeddings list when Ollama is available."""
        client = OllamaClient()
        with patch.object(client, "is_available", return_value=True):
            with patch.object(client, "_request_with_retry") as mock_request:
                mock_response = MagicMock()
                mock_response.json.return_value = {"embeddings": [[0.1, 0.2, 0.3]]}
                mock_request.return_value = mock_response

                result = await client.embed("Text")
                assert result == [0.1, 0.2, 0.3]


class TestOpenAIClient:
    """Unit tests for the OpenAI fallback client."""

    @pytest.mark.asyncio
    async def test_openai_is_available(self):
        """Test is_available returns true when api key is present."""
        client = OpenAIClient()
        # Explicitly configure key
        client.api_key = "test-key"
        with patch("AI_Core.llm_client.AsyncOpenAI") as mock_openai:
            client.client = mock_openai.return_value
            assert await client.is_available() is True


class TestLLMClientFactory:
    """Unit tests for the LLM client factory."""

    def test_factory_returns_ollama_client(self):
        """Test factory returns OllamaClient by default."""
        client = LLMClientFactory.get_client(config)
        assert isinstance(client, OllamaClient)
