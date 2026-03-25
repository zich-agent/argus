"""Analysis modules — pluggable technical and fundamental analysis."""

from argus.modules.base import AnalysisModule
from argus.modules.registry import get_all_modules

__all__ = ["AnalysisModule", "get_all_modules"]
