"""News & Fundamentals module — web search for recent headlines."""

from __future__ import annotations

import subprocess
import json

from argus.data.types import MarketData, ModuleResult
from argus.modules.base import AnalysisModule

# Ticker to human-readable name
_NAMES = {
    "BTC": "Bitcoin", "ETH": "Ethereum", "SOL": "Solana",
    "BNB": "BNB", "DOGE": "Dogecoin", "XRP": "XRP",
    "AVAX": "Avalanche", "ARB": "Arbitrum", "OP": "Optimism",
    "MATIC": "Polygon", "LINK": "Chainlink", "UNI": "Uniswap",
}


def _normalize_coin(ticker: str) -> str:
    t = ticker.upper().replace("-", "")
    for suffix in ("USD", "USDT", "USDC", "PERP"):
        if t.endswith(suffix):
            t = t[: -len(suffix)]
    return t


def _search_news(query: str, limit: int = 6) -> list[str]:
    """Search Google News RSS for headlines."""
    cmd = (
        f'curl -s "https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en" '
        f'2>/dev/null | python3 -c "import sys,re; text=sys.stdin.read(); '
        f"titles=re.findall(r'<title>(.*?)</title>',text); "
        f"[print(t) for t in titles[1:{limit+1}]]\""
    )
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=12)
        return [h.strip() for h in result.stdout.strip().split("\n") if h.strip()]
    except Exception:
        return []


class NewsModule(AnalysisModule):
    """Fetches recent news headlines. This is the only module that uses external calls."""

    @property
    def name(self) -> str:
        return "news_fundamentals"

    def analyze(self, data: MarketData) -> ModuleResult:
        coin = _normalize_coin(data.ticker)
        name = _NAMES.get(coin, coin)

        headlines = _search_news(f"{name} cryptocurrency news")

        if not headlines:
            return ModuleResult(
                name=self.name, bias="neutral", confidence=0,
                summary=f"No recent news found for {name}",
                detail=f"Search returned no results for {name}.",
            )

        detail = f"Recent headlines for {name}:\n" + "\n".join(f"• {h}" for h in headlines)

        return ModuleResult(
            name=self.name,
            bias="neutral",  # Headlines need NLP for bias; stay neutral
            confidence=0,
            summary=f"{len(headlines)} recent headlines for {name}",
            detail=detail,
            data={"headlines": headlines, "coin": coin, "name": name},
        )
