"""
HEXA OS - Summarization Engine
==================================
AI-powered text summarization for emails, messages,
articles, documents, and conversations.
"""

import asyncio
import re
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class SummaryResult:
    """Result of a summarization operation."""
    original_length: int = 0
    summary_length: int = 0
    summary: str = ""
    key_points: list[str] = field(default_factory=list)
    sentiment: str = "neutral"
    topics: list[str] = field(default_factory=list)
    action_items: list[str] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)
    source_type: str = ""
    compression_ratio: float = 0.0

    def to_dict(self) -> dict:
        return {
            "original_length": self.original_length,
            "summary_length": self.summary_length,
            "summary": self.summary,
            "key_points": self.key_points,
            "sentiment": self.sentiment,
            "topics": self.topics,
            "action_items": self.action_items,
            "entities": self.entities,
            "source_type": self.source_type,
            "compression_ratio": self.compression_ratio,
        }


class SummarizationEngine:
    """AI-powered text summarization.

    Capabilities:
    - Email summarization
    - Message/chat summarization
    - Article summarization
    - Document summarization
    - Meeting notes summarization
    - Key point extraction
    - Action item detection
    - Sentiment analysis
    - Topic extraction
    - Entity recognition
    """

    def __init__(self, db=None, config=None, llm_client=None) -> None:
        self.db = db
        self.config = config
        self.llm_client = llm_client
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the summarization engine."""
        if self._initialized:
            return
        self._initialized = True
        logger.info("Summarization Engine initialized")

    async def summarize(
        self,
        text: str,
        source_type: str = "text",
        max_sentences: int = 3,
        extract_key_points: bool = True,
        detect_sentiment: bool = True,
        extract_actions: bool = True,
    ) -> SummaryResult:
        """Summarize any text content."""
        if not text or not text.strip():
            return SummaryResult(source_type=source_type)

        result = SummaryResult(
            original_length=len(text),
            source_type=source_type,
        )

        # Use LLM if available
        if self.llm_client:
            result = await self._llm_summarize(text, source_type, max_sentences)
        else:
            # Fallback to extractive summarization
            result.summary = self._extractive_summary(text, max_sentences)

        # Extract key points
        if extract_key_points:
            result.key_points = self._extract_key_points(text)

        # Sentiment analysis
        if detect_sentiment:
            result.sentiment = self._analyze_sentiment(text)

        # Topic extraction
        result.topics = self._extract_topics(text)

        # Action item detection
        if extract_actions:
            result.action_items = self._extract_action_items(text)

        # Entity extraction
        result.entities = self._extract_entities(text)

        result.summary_length = len(result.summary)
        if result.original_length > 0:
            result.compression_ratio = round(
                result.summary_length / result.original_length, 2
            )

        return result

    async def summarize_email(
        self, subject: str, body: str, sender: str = ""
    ) -> SummaryResult:
        """Summarize an email."""
        full_text = f"Subject: {subject}\nFrom: {sender}\n\n{body}"
        result = await self.summarize(
            full_text, source_type="email", max_sentences=3
        )
        # Add email-specific context
        result.topics.insert(0, f"Email from {sender}" if sender else "Email")
        return result

    async def summarize_conversation(
        self, messages: list[dict], max_turns: int = 50
    ) -> SummaryResult:
        """Summarize a conversation/chat."""
        text_parts = []
        for msg in messages[-max_turns:]:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            text_parts.append(f"{role}: {content}")

        full_text = "\n".join(text_parts)
        return await self.summarize(
            full_text, source_type="conversation", max_sentences=5
        )

    async def summarize_article(self, text: str) -> SummaryResult:
        """Summarize a news article or document."""
        return await self.summarize(
            text, source_type="article", max_sentences=4
        )

    async def summarize_meeting(self, transcript: str) -> SummaryResult:
        """Summarize meeting notes or transcript."""
        result = await self.summarize(
            transcript, source_type="meeting", max_sentences=5
        )
        # Meetings always need action items
        result.action_items = self._extract_action_items(transcript)
        return result

    async def _llm_summarize(
        self, text: str, source_type: str, max_sentences: int
    ) -> SummaryResult:
        """Use LLM for high-quality summarization."""
        result = SummaryResult(
            original_length=len(text),
            source_type=source_type,
        )

        # Truncate if too long for context
        truncated = text[:8000]

        prompt = f"""Summarize the following {source_type} in {max_sentences} sentences.
Also extract: key points (as a list), sentiment (positive/negative/neutral), topics, and any action items.

Text:
{truncated}

Respond in JSON format:
{{
  "summary": "...",
  "key_points": ["..."],
  "sentiment": "...",
  "topics": ["..."],
  "action_items": ["..."]
}}"""

        try:
            response = await self.llm_client.complete(prompt)
            # Parse JSON response
            import json
            if "```json" in response:
                response = response.split("```json")[1].split("```")[0]
            elif "```" in response:
                response = response.split("```")[1].split("```")[0]

            data = json.loads(response.strip())
            result.summary = data.get("summary", "")
            result.key_points = data.get("key_points", [])
            result.sentiment = data.get("sentiment", "neutral")
            result.topics = data.get("topics", [])
            result.action_items = data.get("action_items", [])
        except Exception as e:
            logger.warning(f"LLM summarization failed, using fallback: {e}")
            result.summary = self._extractive_summary(text, max_sentences)

        return result

    def _extractive_summary(self, text: str, max_sentences: int) -> str:
        """Extractive summarization - pick most important sentences."""
        sentences = re.split(r'[.!?]+', text)
        sentences = [s.strip() for s in sentences if len(s.strip()) > 20]

        if not sentences:
            return text[:500]

        if len(sentences) <= max_sentences:
            return ". ".join(sentences) + "."

        # Score sentences by importance
        scored = []
        word_freq = self._get_word_frequencies(text)

        for i, sentence in enumerate(sentences):
            words = sentence.lower().split()
            score = sum(word_freq.get(w, 0) for w in words) / max(len(words), 1)
            # Boost first and last sentences
            if i == 0:
                score *= 1.5
            if i == len(sentences) - 1:
                score *= 1.2
            scored.append((score, i, sentence))

        # Get top sentences in original order
        scored.sort(key=lambda x: x[0], reverse=True)
        top = sorted(scored[:max_sentences], key=lambda x: x[1])

        return ". ".join(s[2] for s in top) + "."

    def _get_word_frequencies(self, text: str) -> dict[str, float]:
        """Calculate word frequencies for importance scoring."""
        stop_words = {
            'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
            'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
            'should', 'may', 'might', 'shall', 'can', 'need', 'dare', 'ought',
            'used', 'to', 'of', 'in', 'for', 'on', 'with', 'at', 'by', 'from',
            'as', 'into', 'through', 'during', 'before', 'after', 'above', 'below',
            'between', 'out', 'off', 'over', 'under', 'again', 'further', 'then',
            'once', 'here', 'there', 'when', 'where', 'why', 'how', 'all', 'both',
            'each', 'few', 'more', 'most', 'other', 'some', 'such', 'no', 'nor',
            'not', 'only', 'own', 'same', 'so', 'than', 'too', 'very', 'just',
            'don', 'now', 'and', 'but', 'or', 'if', 'while', 'that', 'this',
            'these', 'those', 'what', 'which', 'who', 'whom', 'it', 'its',
        }

        words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
        freq: dict[str, float] = {}
        for word in words:
            if word not in stop_words:
                freq[word] = freq.get(word, 0) + 1

        # Normalize
        max_freq = max(freq.values()) if freq else 1
        return {k: v / max_freq for k, v in freq.items()}

    def _extract_key_points(self, text: str) -> list[str]:
        """Extract key points from text."""
        points = []
        sentences = re.split(r'[.!?]+', text)

        for sentence in sentences:
            s = sentence.strip()
            if len(s) < 30:
                continue
            # Look for important patterns
            if any(kw in s.lower() for kw in [
                'important', 'key', 'critical', 'essential', 'significant',
                'must', 'should', 'need to', 'have to', 'require',
                'first', 'second', 'third', 'finally', 'conclusion',
                'result', 'finding', 'discovery', 'breakthrough',
            ]):
                points.append(s[:200])

            if len(points) >= 5:
                break

        return points

    def _analyze_sentiment(self, text: str) -> str:
        """Simple sentiment analysis."""
        positive_words = {
            'good', 'great', 'excellent', 'amazing', 'wonderful', 'fantastic',
            'love', 'like', 'happy', 'pleased', 'excited', 'best', 'better',
            'success', 'successful', 'achieve', 'achievement', 'win', 'won',
            'positive', 'beautiful', 'brilliant', 'perfect', 'awesome',
            'thanks', 'thank', 'appreciate', 'grateful', 'glad',
        }
        negative_words = {
            'bad', 'terrible', 'awful', 'horrible', 'hate', 'dislike',
            'angry', 'sad', 'unhappy', 'disappointed', 'worst', 'worse',
            'fail', 'failure', 'error', 'bug', 'issue', 'problem',
            'negative', 'ugly', 'stupid', 'wrong', 'broken',
            'sorry', 'apologize', 'regret', 'unfortunately', 'sadly',
        }

        words = set(re.findall(r'\b\w+\b', text.lower()))
        pos_count = len(words & positive_words)
        neg_count = len(words & negative_words)

        if pos_count > neg_count * 1.5:
            return "positive"
        elif neg_count > pos_count * 1.5:
            return "negative"
        return "neutral"

    def _extract_topics(self, text: str) -> list[str]:
        """Extract main topics from text."""
        topics = []
        topic_keywords = {
            "meeting": ["meeting", "conference", "call", "discuss", "agenda"],
            "project": ["project", "milestone", "deadline", "deliverable", "sprint"],
            "budget": ["budget", "cost", "expense", "revenue", "financial"],
            "team": ["team", "staff", "employee", "hire", "recruit"],
            "technical": ["code", "software", "api", "database", "server", "deploy"],
            "marketing": ["marketing", "campaign", "brand", "customer", "market"],
            "sales": ["sales", "deal", "pipeline", "lead", "prospect"],
            "support": ["support", "ticket", "issue", "bug", "fix"],
            "design": ["design", "ui", "ux", "mockup", "wireframe", "prototype"],
            "security": ["security", "vulnerability", "encrypt", "auth", "password"],
        }

        text_lower = text.lower()
        for topic, keywords in topic_keywords.items():
            if any(kw in text_lower for kw in keywords):
                topics.append(topic)

        return topics[:5]

    def _extract_action_items(self, text: str) -> list[str]:
        """Extract action items from text."""
        actions = []
        patterns = [
            r'(?:please|pls)\s+(.+?)(?:\.|$)',
            r'(?:need to|have to|must)\s+(.+?)(?:\.|$)',
            r'(?:action item|todo|to-do):\s*(.+?)(?:\.|$)',
            r'(?:assign|assigned to)\s+(.+?)(?:\.|$)',
            r'(?:follow up|follow-up)\s+(?:on|with)\s+(.+?)(?:\.|$)',
            r'(?:deadline|due|by)\s+(.+?)(?:\.|$)',
            r'(?:schedule|set up|arrange)\s+(.+?)(?:\.|$)',
            r'(?:send|email|notify)\s+(.+?)(?:\.|$)',
            r'(?:create|make|build|write|draft)\s+(.+?)(?:\.|$)',
            r'(?:review|check|verify|validate)\s+(.+?)(?:\.|$)',
        ]

        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                clean = match.strip()[:200]
                if len(clean) > 10 and clean not in actions:
                    actions.append(clean)

        return actions[:10]

    def _extract_entities(self, text: str) -> list[str]:
        """Extract named entities (simple heuristic)."""
        entities = []

        # Capitalized words that aren't sentence starters
        sentences = text.split('.')
        for sentence in sentences:
            words = sentence.split()
            for i, word in enumerate(words):
                if (i > 0 and word[0:1].isupper() and
                        word.lower() not in {'the', 'a', 'an', 'i', 'we', 'they', 'he', 'she'}):
                    if len(word) > 2 and word not in entities:
                        entities.append(word)

        # Email addresses
        emails = re.findall(r'[\w.+-]+@[\w-]+\.[\w.-]+', text)
        entities.extend(emails)

        # URLs
        urls = re.findall(r'https?://\S+', text)
        entities.extend(urls[:3])

        return list(dict.fromkeys(entities))[:15]

    def get_status(self) -> dict:
        return {
            "initialized": self._initialized,
            "llm_available": self.llm_client is not None,
        }
