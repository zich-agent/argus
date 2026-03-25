"""Trend & Momentum module — RSI, MACD, Moving Averages."""

from __future__ import annotations

import math
from dataclasses import dataclass

from argus.data.types import Candle, MarketData, ModuleResult, Timeframe
from argus.modules.base import AnalysisModule


def _ema(values: list[float], period: int) -> list[float]:
    """Exponential moving average."""
    if not values:
        return []
    k = 2.0 / (period + 1)
    result = [values[0]]
    for v in values[1:]:
        result.append(v * k + result[-1] * (1 - k))
    return result


def _sma(values: list[float], period: int) -> list[float]:
    """Simple moving average. Returns list aligned with input (NaN-padded)."""
    result: list[float] = []
    for i in range(len(values)):
        if i < period - 1:
            result.append(float("nan"))
        else:
            result.append(sum(values[i - period + 1 : i + 1]) / period)
    return result


def _rsi(closes: list[float], period: int = 14) -> float:
    """RSI of the most recent bar."""
    if len(closes) < period + 1:
        return 50.0  # neutral fallback
    deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    recent = deltas[-(period):]
    gains = [d for d in recent if d > 0]
    losses = [-d for d in recent if d < 0]
    avg_gain = sum(gains) / period if gains else 0.0001
    avg_loss = sum(losses) / period if losses else 0.0001
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def _macd(closes: list[float]) -> tuple[float, float, float]:
    """MACD line, signal line, histogram (last values)."""
    if len(closes) < 26:
        return 0.0, 0.0, 0.0
    ema12 = _ema(closes, 12)
    ema26 = _ema(closes, 26)
    macd_line = [a - b for a, b in zip(ema12, ema26)]
    signal = _ema(macd_line, 9)
    hist = macd_line[-1] - signal[-1]
    return macd_line[-1], signal[-1], hist


@dataclass
class TrendSnapshot:
    rsi: float
    macd_line: float
    macd_signal: float
    macd_hist: float
    sma_50: float
    sma_200: float
    ema_10: float
    close: float


def _compute_snapshot(candles: list[Candle]) -> TrendSnapshot | None:
    if len(candles) < 30:
        return None
    closes = [c.close for c in candles]
    rsi = _rsi(closes)
    macd_l, macd_s, macd_h = _macd(closes)
    sma50 = _sma(closes, 50)
    sma200 = _sma(closes, 200)
    ema10 = _ema(closes, 10)

    return TrendSnapshot(
        rsi=rsi,
        macd_line=macd_l,
        macd_signal=macd_s,
        macd_hist=macd_h,
        sma_50=sma50[-1] if not math.isnan(sma50[-1]) else closes[-1],
        sma_200=sma200[-1] if len(sma200) >= 200 and not math.isnan(sma200[-1]) else 0.0,
        ema_10=ema10[-1],
        close=closes[-1],
    )


class TrendModule(AnalysisModule):
    """RSI, MACD, moving averages across 1H/4H/1D."""

    @property
    def name(self) -> str:
        return "trend_momentum"

    def analyze(self, data: MarketData) -> ModuleResult:
        snapshots: dict[str, TrendSnapshot] = {}
        for tf in (Timeframe.H1, Timeframe.H4, Timeframe.D1):
            candles = data.candles.get(tf, [])
            snap = _compute_snapshot(candles)
            if snap:
                snapshots[tf.value] = snap

        if not snapshots:
            return ModuleResult(
                name=self.name,
                bias="neutral",
                confidence=0,
                summary="Insufficient data for trend analysis",
                detail="Not enough candles to compute indicators.",
            )

        # Score each timeframe
        scores: list[float] = []
        details: list[str] = []

        for tf_name, snap in snapshots.items():
            score = 0.0

            # RSI
            if snap.rsi > 70:
                score -= 1
            elif snap.rsi < 30:
                score += 1
            elif snap.rsi > 60:
                score += 0.3
            elif snap.rsi < 40:
                score -= 0.3

            # MACD
            if snap.macd_hist > 0:
                score += 0.5
            else:
                score -= 0.5

            # Price vs MAs
            if snap.close > snap.ema_10:
                score += 0.3
            else:
                score -= 0.3

            if snap.sma_50 > 0 and snap.close > snap.sma_50:
                score += 0.4
            elif snap.sma_50 > 0:
                score -= 0.4

            if snap.sma_200 > 0 and snap.close > snap.sma_200:
                score += 0.5
            elif snap.sma_200 > 0:
                score -= 0.5

            scores.append(score)
            details.append(
                f"{tf_name}: RSI {snap.rsi:.1f} | MACD hist {snap.macd_hist:+.2f} | "
                f"Close ${snap.close:,.2f} vs EMA10 ${snap.ema_10:,.2f} / "
                f"SMA50 ${snap.sma_50:,.2f} / SMA200 ${snap.sma_200:,.2f}"
            )

        # Weighted average (1D heaviest)
        weights = {"1H": 0.25, "4H": 0.35, "1D": 0.40}
        total = sum(
            s * weights.get(tf, 0.33)
            for s, tf in zip(scores, snapshots.keys())
        )
        w_sum = sum(weights.get(tf, 0.33) for tf in snapshots.keys())
        avg = total / w_sum if w_sum else 0

        if avg > 0.3:
            bias = "bullish"
        elif avg < -0.3:
            bias = "bearish"
        else:
            bias = "neutral"

        confidence = min(100, int(abs(avg) * 40))

        return ModuleResult(
            name=self.name,
            bias=bias,
            confidence=confidence,
            summary=f"Trend: {bias} ({confidence}%) — weighted score {avg:+.2f}",
            detail="\n".join(details),
            data={"snapshots": {k: vars(v) for k, v in snapshots.items()}, "weighted_score": avg},
        )
