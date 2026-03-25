"""Support & Resistance module — key price levels from recent structure."""

from __future__ import annotations

from collections import Counter

from argus.data.types import Candle, MarketData, ModuleResult, Timeframe
from argus.modules.base import AnalysisModule


def _find_levels(candles: list[Candle], round_pct: float = 0.005) -> list[tuple[float, int]]:
    """
    Find support/resistance by clustering highs and lows.
    Returns sorted list of (price_level, touch_count).
    """
    if not candles:
        return []

    # Collect all swing points (highs and lows)
    prices: list[float] = []
    for c in candles:
        prices.append(c.high)
        prices.append(c.low)

    # Round to clusters
    current_price = candles[-1].close
    bucket_size = current_price * round_pct  # e.g. 0.5% of price

    if bucket_size <= 0:
        return []

    clusters: Counter[int] = Counter()
    for p in prices:
        bucket = int(p / bucket_size)
        clusters[bucket] += 1

    # Convert back to price levels, keep only significant (3+ touches)
    levels: list[tuple[float, int]] = []
    for bucket, count in clusters.most_common(20):
        if count >= 3:
            level_price = bucket * bucket_size + bucket_size / 2
            levels.append((level_price, count))

    levels.sort(key=lambda x: x[0])
    return levels


class LevelsModule(AnalysisModule):
    @property
    def name(self) -> str:
        return "support_resistance"

    def analyze(self, data: MarketData) -> ModuleResult:
        # Use 4H candles as primary (good balance of noise vs structure)
        candles = data.candles.get(Timeframe.H4, [])
        if len(candles) < 50:
            candles = data.candles.get(Timeframe.D1, [])

        if len(candles) < 20:
            return ModuleResult(
                name=self.name, bias="neutral", confidence=0,
                summary="Insufficient data for S/R levels",
                detail="",
            )

        current = candles[-1].close
        levels = _find_levels(candles)

        if not levels:
            return ModuleResult(
                name=self.name, bias="neutral", confidence=0,
                summary="No significant S/R levels detected",
                detail="",
            )

        # Classify levels relative to current price
        supports = [(p, c) for p, c in levels if p < current * 0.995]
        resistances = [(p, c) for p, c in levels if p > current * 1.005]

        details: list[str] = [f"Current price: ${current:,.2f}"]

        if resistances:
            nearest_r = resistances[0]  # closest above
            details.append(f"Nearest resistance: ${nearest_r[0]:,.2f} ({nearest_r[1]} touches)")
            for p, c in resistances[:3]:
                details.append(f"  R: ${p:,.2f} ({c} touches)")

        if supports:
            nearest_s = supports[-1]  # closest below
            details.append(f"Nearest support: ${nearest_s[0]:,.2f} ({nearest_s[1]} touches)")
            for p, c in reversed(supports[-3:]):
                details.append(f"  S: ${p:,.2f} ({c} touches)")

        # Bias: closer to support = more bullish (room to run), closer to resistance = bearish
        score = 0.0
        if resistances and supports:
            dist_to_r = (resistances[0][0] - current) / current
            dist_to_s = (current - supports[-1][0]) / current
            if dist_to_r > dist_to_s * 2:
                score += 0.3  # lots of room above
            elif dist_to_s > dist_to_r * 2:
                score -= 0.3  # pinned near resistance
            details.append(f"Distance to resistance: {dist_to_r:.1%} | to support: {dist_to_s:.1%}")

        bias = "bullish" if score > 0.15 else ("bearish" if score < -0.15 else "neutral")
        confidence = min(100, int(abs(score) * 80))

        return ModuleResult(
            name=self.name,
            bias=bias,
            confidence=confidence,
            summary=f"S/R: {bias} ({confidence}%) — {len(supports)} supports, {len(resistances)} resistances",
            detail="\n".join(details),
            data={
                "supports": [(p, c) for p, c in supports[-5:]],
                "resistances": [(p, c) for p, c in resistances[:5]],
                "current": current,
            },
        )
