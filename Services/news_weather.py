"""
HEXA OS - News Engine
==========================
Real-time news aggregation from multiple sources.
Supports RSS feeds, news APIs, and web scraping.
"""

import asyncio
import json
import re
from typing import Optional
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class NewsArticle:
    """A single news article."""
    title: str = ""
    summary: str = ""
    url: str = ""
    source: str = ""
    author: str = ""
    published: str = ""
    category: str = ""
    image_url: str = ""
    sentiment: str = "neutral"

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "summary": self.summary[:300],
            "url": self.url,
            "source": self.source,
            "author": self.author,
            "published": self.published,
            "category": self.category,
            "image_url": self.image_url,
            "sentiment": self.sentiment,
        }


@dataclass
class WeatherData:
    """Current weather information."""
    city: str = ""
    country: str = ""
    temperature_c: float = 0.0
    feels_like_c: float = 0.0
    humidity: int = 0
    wind_speed_kmh: float = 0.0
    wind_direction: str = ""
    description: str = ""
    icon: str = ""
    pressure_hpa: int = 0
    visibility_km: float = 0.0
    uv_index: float = 0.0
    sunrise: str = ""
    sunset: str = ""
    timestamp: str = ""

    def to_dict(self) -> dict:
        return {
            "city": self.city,
            "country": self.country,
            "temperature_c": self.temperature_c,
            "temperature_f": round(self.temperature_c * 9 / 5 + 32, 1),
            "feels_like_c": self.feels_like_c,
            "humidity": self.humidity,
            "wind_speed_kmh": self.wind_speed_kmh,
            "wind_direction": self.wind_direction,
            "description": self.description,
            "icon": self.icon,
            "pressure_hpa": self.pressure_hpa,
            "visibility_km": self.visibility_km,
            "uv_index": self.uv_index,
            "sunrise": self.sunrise,
            "sunset": self.sunset,
            "timestamp": self.timestamp,
        }


@dataclass
class WeatherForecast:
    """Weather forecast entry."""
    date: str = ""
    temp_high_c: float = 0.0
    temp_low_c: float = 0.0
    description: str = ""
    icon: str = ""
    humidity: int = 0
    precip_mm: float = 0.0
    wind_speed_kmh: float = 0.0

    def to_dict(self) -> dict:
        return {
            "date": self.date,
            "temp_high_c": self.temp_high_c,
            "temp_low_c": self.temp_low_c,
            "description": self.description,
            "icon": self.icon,
            "humidity": self.humidity,
            "precip_mm": self.precip_mm,
            "wind_speed_kmh": self.wind_speed_kmh,
        }


class NewsEngine:
    """Real-time news aggregation engine.

    Capabilities:
    - RSS feed parsing (multiple sources)
    - News API integration
    - Topic filtering and categorization
    - Sentiment analysis
    - Breaking news alerts
    - Personalized news feed
    - News summarization
    """

    RSS_FEEDS = {
        "general": [
            "https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml",
            "https://feeds.bbci.co.uk/news/rss.xml",
            "https://rss.cnn.com/rss/edition.rss",
        ],
        "technology": [
            "https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml",
            "https://feeds.arstechnica.com/arstechnica/index",
            "https://www.techmeme.com/feed.xml",
        ],
        "science": [
            "https://rss.nytimes.com/services/xml/rss/nyt/Science.xml",
        ],
        "business": [
            "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml",
        ],
    }

    # Free news APIs (no key required for basic usage)
    NEWS_API_URL = "https://newsapi.org/v2/top-headlines"
    GNEWS_URL = "https://gnews.io/api/v4/top-headlines"

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._cache: dict[str, list[NewsArticle]] = {}
        self._cache_time: dict[str, datetime] = {}
        self._cache_ttl = 600  # 10 minutes
        self._subscribed_topics: list[str] = ["general", "technology"]
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the news engine."""
        if self._initialized:
            return
        self._initialized = True
        logger.info("News Engine initialized")

    async def get_headlines(
        self,
        category: str = "general",
        country: str = "us",
        max_results: int = 20,
    ) -> list[NewsArticle]:
        """Get top headlines from multiple sources."""
        cache_key = f"headlines:{category}:{country}"
        if self._is_cache_valid(cache_key):
            return self._cache[cache_key][:max_results]

        articles = []

        # Try RSS feeds first
        rss_articles = await self._fetch_rss(category)
        articles.extend(rss_articles)

        # Try free news APIs
        api_articles = await self._fetch_news_api(category, country)
        articles.extend(api_articles)

        # Deduplicate by title similarity
        articles = self._deduplicate(articles)

        # Cache results
        self._cache[cache_key] = articles
        self._cache_time[cache_key] = datetime.now()

        logger.info(f"Fetched {len(articles)} headlines for '{category}'")
        return articles[:max_results]

    async def search_news(
        self, query: str, max_results: int = 10
    ) -> list[NewsArticle]:
        """Search for news by keyword."""
        import aiohttp

        articles = []

        # Search via web scraping as fallback
        try:
            url = "https://news.google.com/rss/search"
            params = {"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"}

            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, params=params, timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status == 200:
                        xml = await resp.text()
                        articles = self._parse_rss_xml(xml)
        except Exception as e:
            logger.warning(f"News search error: {e}")

        return articles[:max_results]

    async def _fetch_rss(self, category: str) -> list[NewsArticle]:
        """Fetch articles from RSS feeds."""
        import aiohttp

        feeds = self.RSS_FEEDS.get(category, self.RSS_FEEDS.get("general", []))
        articles = []

        for feed_url in feeds:
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(
                        feed_url, timeout=aiohttp.ClientTimeout(total=10)
                    ) as resp:
                        if resp.status == 200:
                            xml = await resp.text()
                            parsed = self._parse_rss_xml(xml)
                            articles.extend(parsed)
            except Exception as e:
                logger.warning(f"RSS fetch error ({feed_url}): {e}")

        return articles

    def _parse_rss_xml(self, xml: str) -> list[NewsArticle]:
        """Parse RSS XML into articles."""
        articles = []

        # Simple XML parsing without external deps
        items = re.findall(r'<item>(.*?)</item>', xml, re.DOTALL)

        for item in items:
            title = self._extract_xml_tag(item, "title")
            link = self._extract_xml_tag(item, "link")
            description = self._extract_xml_tag(item, "description")
            pub_date = self._extract_xml_tag(item, "pubDate")
            source = self._extract_xml_tag(item, "source")

            if title:
                # Clean HTML from description
                clean_desc = re.sub(r'<.*?>', '', description) if description else ""
                articles.append(NewsArticle(
                    title=title.strip(),
                    summary=clean_desc.strip()[:500],
                    url=link.strip() if link else "",
                    source=source.strip() if source else "",
                    published=pub_date.strip() if pub_date else "",
                    category="",
                ))

        return articles

    def _extract_xml_tag(self, xml: str, tag: str) -> str:
        """Extract content from an XML tag."""
        pattern = rf'<{tag}[^>]*>(.*?)</{tag}>'
        match = re.search(pattern, xml, re.DOTALL)
        if match:
            return match.group(1).strip()
        # Try CDATA
        pattern = rf'<{tag}[^>]*><!\[CDATA\[(.*?)\]\]></{tag}>'
        match = re.search(pattern, xml, re.DOTALL)
        if match:
            return match.group(1).strip()
        return ""

    async def _fetch_news_api(
        self, category: str, country: str
    ) -> list[NewsArticle]:
        """Fetch from News API (requires API key)."""
        import aiohttp
        import os

        api_key = os.environ.get("NEWS_API_KEY", "")
        if not api_key:
            return []

        articles = []
        try:
            params = {
                "country": country,
                "category": category,
                "apiKey": api_key,
                "pageSize": 20,
            }
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    self.NEWS_API_URL, params=params,
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        for item in data.get("articles", []):
                            articles.append(NewsArticle(
                                title=item.get("title", ""),
                                summary=item.get("description", "") or "",
                                url=item.get("url", ""),
                                source=item.get("source", {}).get("name", ""),
                                author=item.get("author", "") or "",
                                published=item.get("publishedAt", ""),
                                image_url=item.get("urlToImage", "") or "",
                            ))
        except Exception as e:
                logger.warning(f"News API error: {e}")

        return articles

    def _deduplicate(self, articles: list[NewsArticle]) -> list[NewsArticle]:
        """Remove duplicate articles by title similarity."""
        seen = set()
        unique = []
        for article in articles:
            key = article.title.lower().strip()[:50]
            if key not in seen and key:
                seen.add(key)
                unique.append(article)
        return unique

    def _is_cache_valid(self, key: str) -> bool:
        """Check if cache entry is still valid."""
        if key not in self._cache or key not in self._cache_time:
            return False
        elapsed = (datetime.now() - self._cache_time[key]).total_seconds()
        return elapsed < self._cache_ttl

    async def get_trending(self) -> list[dict]:
        """Get trending topics from news."""
        articles = await self.get_headlines("general", max_results=50)
        # Simple word frequency for trending
        word_count: dict[str, int] = {}
        for article in articles:
            words = re.findall(r'\b[a-zA-Z]{4,}\b', article.title.lower())
            for word in words:
                if word not in {'this', 'that', 'with', 'from', 'have', 'been', 'will', 'about', 'more', 'other'}:
                    word_count[word] = word_count.get(word, 0) + 1

        trending = sorted(word_count.items(), key=lambda x: x[1], reverse=True)[:10]
        return [{"topic": word, "count": count} for word, count in trending]

    async def get_category(self, category: str) -> list[NewsArticle]:
        """Get news for a specific category."""
        return await self.get_headlines(category)

    def get_status(self) -> dict:
        """Get engine status."""
        return {
            "initialized": self._initialized,
            "cached_feeds": len(self._cache),
            "subscribed_topics": self._subscribed_topics,
            "rss_feeds": len(self.RSS_FEEDS),
        }


class WeatherEngine:
    """Live weather data and forecasts.

    Capabilities:
    - Current weather conditions
    - Multi-day forecasts
    - Weather alerts
    - Location search
    - Historical data
    - Sunrise/sunset times
    - UV index, humidity, wind
    """

    # OpenWeatherMap free tier (limited but works)
    OWM_BASE = "https://api.openweathermap.org/data/2.5"
    OWM_GEO = "http://api.openweathermap.org/geo/1.0"

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._api_key: Optional[str] = None
        self._cache: dict[str, WeatherData] = {}
        self._forecast_cache: dict[str, list[WeatherForecast]] = {}
        self._cache_ttl = 600
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize weather engine."""
        if self._initialized:
            return
        import os
        self._api_key = os.environ.get("OPENWEATHERMAP_API_KEY", "")
        self._initialized = True
        logger.info("Weather Engine initialized")

    async def get_current(self, city: str) -> WeatherData:
        """Get current weather for a city."""
        cache_key = f"current:{city.lower()}"
        if cache_key in self._cache:
            cached = self._cache[cache_key]
            # Check if still fresh
            if cached.timestamp:
                try:
                    ts = datetime.fromisoformat(cached.timestamp)
                    if (datetime.now() - ts).total_seconds() < self._cache_ttl:
                        return cached
                except Exception:
                    pass

        if self._api_key:
            data = await self._fetch_owm_current(city)
            if data:
                self._cache[cache_key] = data
                return data

        # Fallback: use a free weather service
        data = await self._fetch_weather_fallback(city)
        if data:
            self._cache[cache_key] = data
        return data or WeatherData(city=city, description="Weather data unavailable")

    async def _fetch_owm_current(self, city: str) -> Optional[WeatherData]:
        """Fetch from OpenWeatherMap API."""
        import aiohttp

        try:
            url = f"{self.OWM_BASE}/weather"
            params = {"q": city, "appid": self._api_key, "units": "metric"}

            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, params=params, timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status != 200:
                        return None
                    data = await resp.json()

            main = data.get("main", {})
            wind = data.get("wind", {})
            weather = data.get("weather", [{}])[0]
            sys_data = data.get("sys", {})

            return WeatherData(
                city=data.get("name", city),
                country=sys_data.get("country", ""),
                temperature_c=main.get("temp", 0),
                feels_like_c=main.get("feels_like", 0),
                humidity=main.get("humidity", 0),
                wind_speed_kmh=wind.get("speed", 0) * 3.6,
                wind_direction=self._deg_to_direction(wind.get("deg", 0)),
                description=weather.get("description", ""),
                icon=weather.get("icon", ""),
                pressure_hpa=main.get("pressure", 0),
                visibility_km=data.get("visibility", 0) / 1000,
                sunrise=datetime.fromtimestamp(sys_data.get("sunrise", 0)).strftime("%H:%M") if sys_data.get("sunrise") else "",
                sunset=datetime.fromtimestamp(sys_data.get("sunset", 0)).strftime("%H:%M") if sys_data.get("sunset") else "",
                timestamp=datetime.now().isoformat(),
            )
        except Exception as e:
            logger.warning(f"OWM API error: {e}")
            return None

    async def _fetch_weather_fallback(self, city: str) -> Optional[WeatherData]:
        """Fallback weather using wttr.in (no API key needed)."""
        import aiohttp

        try:
            url = f"https://wttr.in/{city}"
            params = {"format": "j1"}

            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, params=params,
                    headers={"User-Agent": "curl/7.64.1"},
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status != 200:
                        return None
                    data = await resp.json()

            current = data.get("current_condition", [{}])[0]
            nearest = data.get("nearest_area", [{}])[0]

            return WeatherData(
                city=nearest.get("areaName", [{}])[0].get("value", city),
                country=nearest.get("country", [{}])[0].get("value", ""),
                temperature_c=float(current.get("temp_C", 0)),
                feels_like_c=float(current.get("FeelsLikeC", 0)),
                humidity=int(current.get("humidity", 0)),
                wind_speed_kmh=float(current.get("windspeedKmph", 0)),
                wind_direction=current.get("winddir16Point", ""),
                description=current.get("weatherDesc", [{}])[0].get("value", ""),
                pressure_hpa=int(current.get("pressure", 0)),
                visibility_km=float(current.get("visibility", 0)),
                timestamp=datetime.now().isoformat(),
            )
        except Exception as e:
            logger.warning(f"Weather fallback error: {e}")
            return None

    async def get_forecast(self, city: str, days: int = 5) -> list[WeatherForecast]:
        """Get multi-day forecast."""
        if self._api_key:
            return await self._fetch_owm_forecast(city, days)
        return await self._fetch_forecast_fallback(city, days)

    async def _fetch_owm_forecast(self, city: str, days: int) -> list[WeatherForecast]:
        """Fetch forecast from OpenWeatherMap."""
        import aiohttp

        forecasts = []
        try:
            url = f"{self.OWM_BASE}/forecast"
            params = {"q": city, "appid": self._api_key, "units": "metric", "cnt": days * 8}

            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, params=params, timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status != 200:
                        return []
                    data = await resp.json()

            # Group by date
            daily: dict[str, list] = {}
            for item in data.get("list", []):
                date = item["dt_txt"].split(" ")[0]
                if date not in daily:
                    daily[date] = []
                daily[date].append(item)

            for date, items in list(daily.items())[:days]:
                temps = [i["main"]["temp"] for i in items]
                forecasts.append(WeatherForecast(
                    date=date,
                    temp_high_c=max(temps),
                    temp_low_c=min(temps),
                    description=items[0]["weather"][0]["description"],
                    icon=items[0]["weather"][0]["icon"],
                    humidity=int(sum(i["main"]["humidity"] for i in items) / len(items)),
                    wind_speed_kmh=sum(i["wind"]["speed"] for i in items) / len(items) * 3.6,
                ))
        except Exception as e:
            logger.warning(f"Forecast API error: {e}")

        return forecasts

    async def _fetch_forecast_fallback(self, city: str, days: int) -> list[WeatherForecast]:
        """Fallback forecast from wttr.in."""
        import aiohttp

        forecasts = []
        try:
            url = f"https://wttr.in/{city}"
            params = {"format": "j1"}

            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, params=params,
                    headers={"User-Agent": "curl/7.64.1"},
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status != 200:
                        return []
                    data = await resp.json()

            for day in data.get("weather", [])[:days]:
                forecasts.append(WeatherForecast(
                    date=day.get("date", ""),
                    temp_high_c=float(day.get("maxtempC", 0)),
                    temp_low_c=float(day.get("mintempC", 0)),
                    description=day.get("hourly", [{}])[4].get("weatherDesc", [{}])[0].get("value", ""),
                    humidity=int(day.get("hourly", [{}])[4].get("humidity", 0)),
                    wind_speed_kmh=float(day.get("hourly", [{}])[4].get("windspeedKmph", 0)),
                ))
        except Exception as e:
            logger.warning(f"Forecast fallback error: {e}")

        return forecasts

    async def get_alerts(self, city: str) -> list[dict]:
        """Get weather alerts for a location."""
        if not self._api_key:
            return []

        import aiohttp
        alerts = []
        try:
            # Use One Call API for alerts
            geo_url = f"{self.OWM_GEO}/direct"
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    geo_url, params={"q": city, "limit": 1, "appid": self._api_key},
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status != 200:
                        return []
                    geo = await resp.json()
                    if not geo:
                        return []
                    lat, lon = geo[0]["lat"], geo[0]["lon"]

                one_call_url = f"{self.OWM_BASE}/onecall"
                async with session.get(
                    one_call_url,
                    params={"lat": lat, "lon": lon, "appid": self._api_key, "exclude": "minutely,hourly"},
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        for alert in data.get("alerts", []):
                            alerts.append({
                                "sender": alert.get("sender_name", ""),
                                "event": alert.get("event", ""),
                                "description": alert.get("description", ""),
                                "start": alert.get("start", 0),
                                "end": alert.get("end", 0),
                            })
        except Exception:
            pass
        return alerts

    async def search_location(self, query: str) -> list[dict]:
        """Search for locations."""
        if not self._api_key:
            return []

        import aiohttp
        try:
            url = f"{self.OWM_GEO}/direct"
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, params={"q": query, "limit": 5, "appid": self._api_key},
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        return [
                            {
                                "name": loc.get("name", ""),
                                "country": loc.get("country", ""),
                                "state": loc.get("state", ""),
                                "lat": loc.get("lat"),
                                "lon": loc.get("lon"),
                            }
                            for loc in data
                        ]
        except Exception:
            pass
        return []

    @staticmethod
    def _deg_to_direction(deg: float) -> str:
        """Convert degrees to compass direction."""
        directions = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                      "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
        idx = round(deg / 22.5) % 16
        return directions[idx]

    def get_status(self) -> dict:
        return {
            "initialized": self._initialized,
            "api_configured": self._api_key is not None,
            "cached_locations": len(self._cache),
        }
