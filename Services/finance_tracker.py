"""
HEXA OS - Finance Tracker
================================
Stock prices, crypto tracking,
expense logging, and budget alerts.
"""

import asyncio
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class StockQuote:
    """Stock/crypto quote."""
    symbol: str = ""
    name: str = ""
    price: float = 0.0
    change: float = 0.0
    change_percent: float = 0.0
    volume: int = 0
    market_cap: float = 0.0
    high_24h: float = 0.0
    low_24h: float = 0.0

    def to_dict(self) -> dict:
        return {
            "symbol": self.symbol, "name": self.name, "price": self.price,
            "change": round(self.change, 2), "change_percent": round(self.change_percent, 2),
            "volume": self.volume, "market_cap": self.market_cap,
            "high_24h": self.high_24h, "low_24h": self.low_24h,
        }


class FinanceTracker:
    """Finance tracking engine.

    Capabilities:
    - Stock price lookup
    - Cryptocurrency prices
    - Expense tracking
    - Budget management
    - Portfolio tracking
    - Price alerts
    - Financial news
    """

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._expenses: list[dict] = []
        self._watchlist: list[str] = []
        self._budgets: dict[str, float] = {}
        self._initialized = False

    async def initialize(self) -> None:
        if self._initialized:
            return
        self._initialized = True
        logger.info("Finance Tracker initialized")

    async def get_stock_price(self, symbol: str) -> Optional[StockQuote]:
        """Get stock price quote."""
        import aiohttp
        try:
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status != 200:
                        return None
                    data = await resp.json()
                    result = data["chart"]["result"][0]
                    meta = result["meta"]
                    return StockQuote(
                        symbol=symbol,
                        name=meta.get("shortName", symbol),
                        price=meta.get("regularMarketPrice", 0),
                        change=meta.get("regularMarketChange", 0),
                        change_percent=meta.get("regularMarketChangePercent", 0),
                        volume=meta.get("regularMarketVolume", 0),
                    )
        except Exception as e:
            logger.warning(f"Stock price error: {e}")
            return None

    async def get_crypto_price(self, symbol: str) -> Optional[StockQuote]:
        """Get cryptocurrency price."""
        import aiohttp
        try:
            coin_id = symbol.lower().replace(" ", "-")
            url = f"https://api.coingecko.com/api/v3/simple/price"
            params = {"ids": coin_id, "vs_currencies": "usd", "include_24hr_vol": "true", "include_24hr_change": "true"}
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status != 200:
                        return None
                    data = await resp.json()
                    if coin_id in data:
                        d = data[coin_id]
                        return StockQuote(
                            symbol=symbol, name=symbol,
                            price=d.get("usd", 0),
                            change_percent=d.get("usd_24h_change", 0),
                            volume=d.get("usd_24h_vol", 0),
                        )
        except Exception:
            pass
        return None

    async def get_market_summary(self) -> dict:
        """Get market summary with major indices."""
        indices = ["^GSPC", "^DJI", "^IXIC"]
        quotes = {}
        for idx in indices:
            q = await self.get_stock_price(idx)
            if q:
                quotes[idx] = q.to_dict()
        return quotes

    async def add_expense(self, amount: float, category: str, description: str = "") -> dict:
        expense = {
            "amount": amount, "category": category, "description": description,
            "date": datetime.now().isoformat(),
        }
        self._expenses.append(expense)
        return expense

    async def get_expenses(self, days: int = 30) -> list[dict]:
        cutoff = datetime.now().timestamp() - (days * 86400)
        return [e for e in self._expenses if datetime.fromisoformat(e["date"]).timestamp() > cutoff]

    async def get_expense_summary(self, days: int = 30) -> dict:
        expenses = await self.get_expenses(days)
        by_category = {}
        total = 0
        for e in expenses:
            cat = e["category"]
            by_category[cat] = by_category.get(cat, 0) + e["amount"]
            total += e["amount"]
        return {"total": round(total, 2), "by_category": by_category, "count": len(expenses)}

    def get_status(self) -> dict:
        return {"initialized": self._initialized, "expenses_tracked": len(self._expenses)}
