"""Volume Profile module — volume trends and anomalies."""

from __future__ import annotations

from argus.data.types import MarketData, ModuleResult, Timeframe
from argus.modules.base import AnalysisModule


class VolumeModule(AnalysisModule):
    @property
    def name(self) -> str:
        return "volume_profile"

    def analyze(self, data: MarketData) -> ModuleResult:
        details: list[str] = []
        scores: list[float] = []

        for tf in (Timeframe.H1, Timeframe.H4, Timeframe.D1):
            candles = data.candles.get(tf, [])
            if len(candles) < 20:
                continue

            volumes = [c.volume for c in candles]
            closes = [c.close for c in candles]

            # Recent vs average volume
            avg_20 = sum(volumes[-20:]) / 20
            avg_5 = sum(volumes[-5:]) / 5
            ratio = avg_5 / avg_20 if avg_20 > 0 else 1.0

            # Price-volume divergence: price up + volume down = weak
            price_change = (closes[-1] - closes[-5]) / closes[-5] if closes[-5] > 0 else 0
            vol_change = (avg_5 - avg_20) / avg_20 if avg_20 > 0 else 0

            score = 0.0
            notes: list[str] = []

            if ratio > 1.5:
                notes.append("volume surge (5d/20d ratio {:.1f}x)".format(ratio))
                score += 0.5 if price_change > 0 else -0.3
            elif ratio < 0.5:
                notes.append("volume drying up ({:.1f}x)".format(ratio))
                score -= 0.3

            # Divergence check
            if price_change > 0.02 and vol_change < -0.2:
                notes.append("bearish divergence: price up, volume declining")
                score -= 0.5
            elif price_change < -0.02 and vol_change > 0.2:
                notes.append("potential capitulation: price down on rising volume")
                score -= 0.3  # bearish but may signal bottom

            scores.append(score)
            details.append(
                f"{tf.value}: 5d/20d vol ratio {ratio:.2f} | "
                f"price {price_change:+.1%} | vol {vol_change:+.1%}"
                + (f" — {', '.join(notes)}" if notes else "")
            )

        if not scores:
            return ModuleResult(
                name=self.name, bias="neutral", confidence=0,
                summary="Insufficient volume data", detail="",
            )

        avg = sum(scores) / len(scores)
        bias = "bullish" if avg > 0.2 else ("bearish" if avg < -0.2 else "neutral")
        confidence = min(100, int(abs(avg) * 60))

        return ModuleResult(
            name=self.name,
            bias=bias,
            confidence=confidence,
            summary=f"Volume: {bias} ({confidence}%)",
            detail="\n".join(details),
            data={"scores": scores, "avg_score": avg},
        )
