"""Global configuration for Argus."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Config:
    """Immutable runtime configuration."""

    # LLM
    llm_model: str = "gpt-4o"
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_temperature: float = 0.3

    # Debate
    debate_rounds: int = 3
    debate_max_rounds: int = 5

    # Data
    hyperliquid_base_url: str = "https://api.hyperliquid.xyz"
    timeframes: tuple[str, ...] = ("1H", "4H", "1D")
    min_candles: int = 50
    min_volume_usd: float = 10_000.0

    # Memory
    data_dir: Path = field(default_factory=lambda: Path("data"))

    def __post_init__(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def from_env(cls) -> Config:
        """Build config from environment variables."""
        return cls(
            llm_model=os.getenv("ARGUS_MODEL", "gpt-4o"),
            llm_base_url=os.getenv("ARGUS_LLM_BASE_URL") or os.getenv("OPENAI_BASE_URL"),
            llm_api_key=os.getenv("ARGUS_API_KEY") or os.getenv("OPENAI_API_KEY"),
            llm_temperature=float(os.getenv("ARGUS_TEMPERATURE", "0.3")),
            debate_rounds=int(os.getenv("ARGUS_DEBATE_ROUNDS", "3")),
            data_dir=Path(os.getenv("ARGUS_DATA_DIR", "data")),
        )
