"""Module registry — auto-discovers all analysis modules."""

from __future__ import annotations

from argus.modules.base import AnalysisModule
from argus.modules.trend import TrendModule
from argus.modules.elliott_wave import ElliottWaveModule
from argus.modules.volume import VolumeModule
from argus.modules.funding import FundingModule
from argus.modules.levels import LevelsModule
from argus.modules.news import NewsModule


def get_all_modules() -> list[AnalysisModule]:
    """Return instances of all registered analysis modules."""
    return [
        TrendModule(),
        ElliottWaveModule(),
        VolumeModule(),
        FundingModule(),
        LevelsModule(),
        NewsModule(),
    ]
