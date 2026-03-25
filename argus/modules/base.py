"""Base interface for all analysis modules."""

from __future__ import annotations

from abc import ABC, abstractmethod

from argus.data.types import MarketData, ModuleResult


class AnalysisModule(ABC):
    """
    Every analysis module implements this interface.
    Modules are pure functions of data — no LLM calls, no side effects.
    (Exception: NewsModule uses LLM for search, clearly marked.)
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique module identifier."""
        ...

    @abstractmethod
    def analyze(self, data: MarketData) -> ModuleResult:
        """
        Run analysis on market data.
        Must return a ModuleResult with bias, confidence, and detail text.
        """
        ...
