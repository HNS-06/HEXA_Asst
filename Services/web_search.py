"""
HEXA OS - Web Search Engine
================================
Internet search capability using multiple search providers.
Returns formatted results with titles, URLs, and snippets.
"""

import asyncio
import json
import re
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class SearchResult:
    """A single search result."""
    title: str = ""
    url: str = ""
    snippet: str = ""
    source: str = ""
    rank: int = 0

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "url": self.url,
            "snippet": self.snippet,
            "source": self.source,
            "rank": self.rank,
        }


@dataclass
class SearchResponse:
    """Complete search response."""
    query: str = ""
    results: list[SearchResult] = field(default_factory=list)
    total_results: int = 0
    search_time_ms: float = 0.0
    provider: str = ""
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        return {
            "query": self.query,
            "results": [r.to_dict() for r in self.results],
            "total_results": self.total_results,
            "search_time_ms": self.search_time_ms,
            "provider": self.provider,
            "timestamp": self.timestamp.isoformat(),
        }


class WebSearchEngine:
    """Web search engine for HEXA OS.

    Capabilities:
    - Multi-provider search (Google, DuckDuckGo, Bing)
    - Result formatting and ranking
    - News search
    - Image search
    - Search suggestions/autocomplete
    - Result caching
    """

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._cache: dict[str, SearchResponse] = {}
        self._cache_ttl = 300  # 5 minutes
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the web search engine."""
        if self._initialized:
            return
        self._initialized = True
        logger.info("Web Search Engine initialized")

    async def search(
        self,
        query: str,
        provider: str = "duckduckgo",
        max_results: int = 10,
    ) -> SearchResponse:
        """Perform a web search."""
        import time
        start = time.time()

        # Check cache
        cache_key = f"{provider}:{query}"
        if cache_key in self._cache:
            cached = self._cache[cache_key]
            if (datetime.now() - cached.timestamp).total_seconds() < self._cache_ttl:
                return cached

        # Perform search
        if provider == "google":
            response = await self._search_google(query, max_results)
        elif provider == "bing":
            response = await self._search_bing(query, max_results)
        else:
            response = await self._search_duckduckgo(query, max_results)

        response.search_time_ms = round((time.time() - start) * 1000, 1)
        response.query = query
        response.provider = provider

        # Cache result
        self._cache[cache_key] = response

        return response

    async def _search_duckduckgo(
        self, query: str, max_results: int
    ) -> SearchResponse:
        """Search using DuckDuckGo Instant Answer API."""
        import aiohttp

        response = SearchResponse(query=query, provider="duckduckgo")

        try:
            url = "https://api.duckduckgo.com/"
            params = {"q": query, "format": "json", "no_html": 1, "skip_disambig": 1}

            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, params=params, timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status != 200:
                        return response
                    data = await resp.json()

            # Extract results
            rank = 0

            # Abstract (main result)
            abstract = data.get("AbstractText", "")
            if abstract:
                rank += 1
                response.results.append(SearchResult(
                    title=data.get("Heading", query),
                    url=data.get("AbstractURL", ""),
                    snippet=abstract,
                    source=data.get("AbstractSource", ""),
                    rank=rank,
                ))

            # Related topics
            for topic in data.get("RelatedTopics", [])[:max_results - rank]:
                if isinstance(topic, dict) and "Text" in topic:
                    rank += 1
                    response.results.append(SearchResult(
                        title=topic.get("Text", "")[:100],
                        url=topic.get("FirstURL", ""),
                        snippet=topic.get("Text", ""),
                        source="DuckDuckGo",
                        rank=rank,
                    ))

            # Answer
            answer = data.get("Answer", "")
            if answer:
                rank += 1
                response.results.insert(0, SearchResult(
                    title="Answer",
                    url="",
                    snippet=answer,
                    source="DuckDuckGo",
                    rank=0,
                ))

            response.total_results = len(response.results)

        except Exception as e:
            logger.error(f"DuckDuckGo search error: {e}")

        return response

    async def _search_google(
        self, query: str, max_results: int
    ) -> SearchResponse:
        """Search using Google Custom Search (requires API key)."""
        import aiohttp
        import os

        response = SearchResponse(query=query, provider="google")
        api_key = os.environ.get("GOOGLE_SEARCH_API_KEY", "")
        cx = os.environ.get("GOOGLE_SEARCH_CX", "")

        if not api_key or not cx:
            logger.warning("Google Search API key not configured, falling back to DuckDuckGo")
            return await self._search_duckduckgo(query, max_results)

        try:
            url = "https://www.googleapis.com/customsearch/v1"
            params = {
                "key": api_key,
                "cx": cx,
                "q": query,
                "num": min(max_results, 10),
            }

            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, params=params, timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status != 200:
                        return response
                    data = await resp.json()

            for i, item in enumerate(data.get("items", [])[:max_results]):
                response.results.append(SearchResult(
                    title=item.get("title", ""),
                    url=item.get("link", ""),
                    snippet=item.get("snippet", ""),
                    source=item.get("displayLink", ""),
                    rank=i + 1,
                ))

            response.total_results = int(data.get("searchInformation", {}).get("totalResults", 0))

        except Exception as e:
            logger.error(f"Google search error: {e}")

        return response

    async def _search_bing(
        self, query: str, max_results: int
    ) -> SearchResponse:
        """Search using Bing (scraping approach)."""
        import aiohttp

        response = SearchResponse(query=query, provider="bing")

        try:
            url = "https://www.bing.com/search"
            params = {"q": query, "count": max_results}
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, params=params, headers=headers,
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status != 200:
                        return response
                    html = await resp.text()

            # Parse Bing results with regex
            title_pattern = r'<h2><a href="(.*?)"[^>]*>(.*?)</a></h2>'
            snippet_pattern = r'<p class="b_lineclamp.*?">(.*?)</p>'

            titles = re.findall(title_pattern, html, re.DOTALL)
            snippets = re.findall(snippet_pattern, html, re.DOTALL)

            for i, (url_match, title) in enumerate(titles[:max_results]):
                clean_title = re.sub(r'<.*?>', '', title)
                snippet = re.sub(r'<.*?>', '', snippets[i]) if i < len(snippets) else ""
                response.results.append(SearchResult(
                    title=clean_title,
                    url=url_match,
                    snippet=snippet,
                    source="Bing",
                    rank=i + 1,
                ))

            response.total_results = len(response.results)

        except Exception as e:
            logger.error(f"Bing search error: {e}")

        return response

    async def search_news(
        self, query: str, max_results: int = 5
    ) -> SearchResponse:
        """Search for recent news."""
        return await self.search(f"{query} news", max_results=max_results)

    async def search_images(
        self, query: str, max_results: int = 5
    ) -> SearchResponse:
        """Search for images."""
        return await self.search(f"{query} images", max_results=max_results)

    async def get_suggestions(self, query: str) -> list[str]:
        """Get search suggestions/autocomplete."""
        import aiohttp

        try:
            url = "https://suggestqueries.google.com/complete/search"
            params = {"client": "firefox", "q": query}

            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, params=params, timeout=aiohttp.ClientTimeout(total=5)
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        return data[1][:8] if len(data) > 1 else []
        except Exception:
            pass
        return []

    async def fetch_url(self, url: str, max_chars: int = 5000) -> Optional[str]:
        """Fetch and extract text content from a URL."""
        import aiohttp
        from html.parser import HTMLParser

        class TextExtractor(HTMLParser):
            def __init__(self):
                super().__init__()
                self.text = []
                self._skip = False

            def handle_starttag(self, tag, attrs):
                if tag in ("script", "style", "nav", "footer", "header"):
                    self._skip = True

            def handle_endtag(self, tag):
                if tag in ("script", "style", "nav", "footer", "header"):
                    self._skip = False

            def handle_data(self, data):
                if not self._skip:
                    text = data.strip()
                    if text:
                        self.text.append(text)

        try:
            headers = {"User-Agent": "Mozilla/5.0 (compatible; HEXA-OS/1.0)"}
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, headers=headers, timeout=aiohttp.ClientTimeout(total=15)
                ) as resp:
                    if resp.status != 200:
                        return None
                    html = await resp.text()

            extractor = TextExtractor()
            extractor.feed(html)
            full_text = " ".join(extractor.text)
            return full_text[:max_chars]

        except Exception as e:
            logger.error(f"URL fetch error: {e}")
            return None

    def clear_cache(self) -> None:
        """Clear the search cache."""
        self._cache.clear()

    def get_status(self) -> dict:
        """Get engine status."""
        return {
            "initialized": self._initialized,
            "cache_size": len(self._cache),
            "providers": ["duckduckgo", "google", "bing"],
        }
