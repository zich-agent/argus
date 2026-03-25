"""Data models for trade logging and positions."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from argus.data.types import Verdict


@dataclass
class TradeRecord:
    """One Argus analysis run, logged for history."""
    ticker: str
    timestamp: str                  # ISO format
    verdict: str                    # BUY/SELL/HOLD
    confidence: int
    reasoning_summary: str          # First 200 chars of reasoning
    invalidation: str
    module_summaries: dict[str, str]  # module_name -> summary
    debate_rounds: int
    price_at_analysis: float = 0.0


@dataclass
class Position:
    """User's current position in a ticker."""
    ticker: str
    side: str                       # "long" or "short"
    entry_price: float
    size: float                     # In base units or USD
    leverage: float = 1.0
    stop_loss: float | None = None
    take_profit: float | None = None
    opened_at: str = ""             # ISO format
    notes: str = ""
