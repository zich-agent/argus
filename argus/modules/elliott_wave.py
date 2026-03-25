"""Elliott Wave module — structural wave detection across 1H/4H/1D."""

from __future__ import annotations

import statistics
from dataclasses import dataclass

from argus.data.types import Candle, MarketData, ModuleResult, Timeframe
from argus.modules.base import AnalysisModule

# ── Config ───────────────────────────────────────────────────────

_TF_CONFIG = {
    Timeframe.H1: {"alpha": 0.018, "min_bars": 6, "weight": 0.25},
    Timeframe.H4: {"alpha": 0.025, "min_bars": 4, "weight": 0.35},
    Timeframe.D1: {"alpha": 0.035, "min_bars": 3, "weight": 0.40},
}
BETA = 2.2
FIB_TOL = 0.12
FIB_RET = [0.382, 0.5, 0.618, 0.786]
FIB_EXT3 = [1.0, 1.272, 1.618, 2.0]
FIB_EXT5 = [0.618, 1.0, 1.272]
BIAS_THR = 0.18


def _atr(candles: list[Candle], period: int = 14) -> list[float]:
    if len(candles) < 2:
        return [0.0] * len(candles)
    trs = [candles[0].high - candles[0].low]
    for i in range(1, len(candles)):
        tr = max(
            candles[i].high - candles[i].low,
            abs(candles[i].high - candles[i - 1].close),
            abs(candles[i].low - candles[i - 1].close),
        )
        trs.append(tr)
    k = 2.0 / (period + 1)
    atrs = [trs[0]]
    for t in trs[1:]:
        atrs.append(t * k + atrs[-1] * (1 - k))
    return atrs


def _median_atr_pct(candles: list[Candle], atrs: list[float], n: int = 100) -> float:
    n = min(n, len(candles))
    pcts = [atrs[i] / candles[i].close for i in range(len(candles) - n, len(candles)) if candles[i].close > 0]
    return statistics.median(pcts) if pcts else 0.01


def _detect_pivots(candles: list[Candle], rev_thr: float, min_bars: int):
    if len(candles) < 3:
        return []
    pivots = []
    last_idx, last_price, last_type = 0, candles[0].close, None

    for i in range(1, len(candles)):
        up = (candles[i].high - last_price) / last_price if last_price > 0 else 0
        dn = (last_price - candles[i].low) / last_price if last_price > 0 else 0
        if up >= rev_thr:
            pivots.append((0, candles[0].low, "L"))
            last_idx, last_price, last_type = i, candles[i].high, "H"
            break
        if dn >= rev_thr:
            pivots.append((0, candles[0].high, "H"))
            last_idx, last_price, last_type = i, candles[i].low, "L"
            break

    if not pivots:
        return []

    for i in range(last_idx + 1, len(candles)):
        if last_type == "H":
            if candles[i].high > last_price:
                last_price, last_idx = candles[i].high, i
            else:
                dn = (last_price - candles[i].low) / last_price if last_price > 0 else 0
                if dn >= rev_thr and (i - last_idx) >= min_bars:
                    pivots.append((last_idx, last_price, "H"))
                    last_idx, last_price, last_type = i, candles[i].low, "L"
        else:
            if candles[i].low < last_price:
                last_price, last_idx = candles[i].low, i
            else:
                up = (candles[i].high - last_price) / last_price if last_price > 0 else 0
                if up >= rev_thr and (i - last_idx) >= min_bars:
                    pivots.append((last_idx, last_price, "L"))
                    last_idx, last_price, last_type = i, candles[i].high, "H"

    pivots.append((last_idx, last_price, last_type))
    return pivots


def _fib_score(ratio: float, targets: list[float]) -> float:
    d = min(abs(ratio - t) / t for t in targets if t != 0) if targets else 1.0
    return max(0.0, 1.0 - d / FIB_TOL)


def _score_impulse(pts, candles: list[Candle], direction: str) -> tuple[float, dict]:
    """Score a 5-wave impulse candidate. Returns (score, metadata)."""
    if direction == "bull":
        L1 = pts[1][1] - pts[0][1]
        L2 = pts[1][1] - pts[2][1]
        L3 = pts[3][1] - pts[2][1]
        L4 = pts[3][1] - pts[4][1]
        L5 = pts[5][1] - pts[4][1]
        # Hard rules
        if pts[2][1] <= pts[0][1] or L3 < min(L1, L5) or pts[4][1] < pts[1][1]:
            return 0.0, {}
        invalidation = pts[0][1]
    else:
        L1 = pts[0][1] - pts[1][1]
        L2 = pts[2][1] - pts[1][1]
        L3 = pts[2][1] - pts[3][1]
        L4 = pts[4][1] - pts[3][1]
        L5 = pts[4][1] - pts[5][1]
        if pts[2][1] >= pts[0][1] or L3 < min(L1, L5) or pts[4][1] > pts[1][1]:
            return 0.0, {}
        invalidation = pts[0][1]

    if L1 <= 0 or L3 <= 0 or L5 <= 0:
        return 0.0, {}

    s_fib = (
        0.25 * _fib_score(L2 / L1, FIB_RET)
        + 0.20 * _fib_score(L4 / L3, FIB_RET)
        + 0.35 * _fib_score(L3 / L1, FIB_EXT3)
        + 0.20 * _fib_score(L5 / L1, FIB_EXT5)
    )

    # Volume score
    bars = [p[0] for p in pts]
    def avg_vol(a, b):
        sl = candles[a:b + 1]
        return sum(c.volume for c in sl) / len(sl) if sl else 0

    v1, v3 = avg_vol(bars[0], bars[1]), avg_vol(bars[2], bars[3])
    v_corr = (avg_vol(bars[1], bars[2]) + avg_vol(bars[3], bars[4])) / 2
    v_imp = (v1 + v3) / 2 if (v1 + v3) > 0 else 1
    s_vol = (0.6 if v3 > v1 else 0.0) + (0.4 if v_corr < v_imp else 0.0)

    score = 0.40 * s_fib + 0.20 * 0.5 + 0.20 * 0.5 + 0.20 * s_vol  # alt+chan simplified
    return score, {"invalidation": invalidation, "L1": L1, "L3": L3, "L5": L5}


def _analyze_tf(candles: list[Candle], cfg: dict) -> dict:
    if len(candles) < 50:
        return {"bias": "neutral", "confidence": 0, "score": 0.0}

    atrs = _atr(candles)
    med = _median_atr_pct(candles, atrs)
    rev_thr = max(cfg["alpha"], BETA * med)
    pivots = _detect_pivots(candles, rev_thr, cfg["min_bars"])

    if len(pivots) < 6:
        return {"bias": "neutral", "confidence": 0, "score": 0.0}

    best_bull, best_bear = 0.0, 0.0
    bull_meta, bear_meta = {}, {}

    for i in range(len(pivots) - 5):
        pts = pivots[i:i + 6]
        types = [p[2] for p in pts]
        if types == ["L", "H", "L", "H", "L", "H"]:
            s, m = _score_impulse(pts, candles, "bull")
            if s > best_bull:
                best_bull, bull_meta = s, m
        if types == ["H", "L", "H", "L", "H", "L"]:
            s, m = _score_impulse(pts, candles, "bear")
            if s > best_bear:
                best_bear, bear_meta = s, m

    if best_bull > best_bear and best_bull >= 0.45:
        return {"bias": "bullish", "confidence": min(100, int(100 * best_bull)), "score": best_bull, **bull_meta}
    elif best_bear > best_bull and best_bear >= 0.45:
        return {"bias": "bearish", "confidence": min(100, int(100 * best_bear)), "score": best_bear, **bear_meta}
    return {"bias": "neutral", "confidence": 0, "score": max(best_bull, best_bear)}


class ElliottWaveModule(AnalysisModule):
    @property
    def name(self) -> str:
        return "elliott_wave"

    def analyze(self, data: MarketData) -> ModuleResult:
        tf_results: dict[str, dict] = {}
        for tf, cfg in _TF_CONFIG.items():
            candles = data.candles.get(tf, [])
            tf_results[tf.value] = _analyze_tf(candles, cfg)

        # Fuse
        d_fused = 0.0
        for tf_name, r in tf_results.items():
            w = _TF_CONFIG[Timeframe(tf_name)]["weight"]
            s = r.get("score", 0)
            if r["bias"] == "bullish":
                d_fused += w * s
            elif r["bias"] == "bearish":
                d_fused -= w * s

        if d_fused >= BIAS_THR:
            bias = "bullish"
        elif d_fused <= -BIAS_THR:
            bias = "bearish"
        else:
            bias = "neutral"

        confidence = min(100, int(100 * abs(d_fused)))

        # Best invalidation
        best_tf = max(tf_results.items(), key=lambda x: x[1].get("confidence", 0))
        inv = best_tf[1].get("invalidation")

        details = [f"Elliott Wave — Fused: {bias.upper()} ({confidence}%)"]
        for tf_name, r in tf_results.items():
            details.append(f"  {tf_name}: {r['bias']} ({r['confidence']}%)")
        if inv:
            details.append(f"  Invalidation: ${inv:,.2f}")

        return ModuleResult(
            name=self.name,
            bias=bias,
            confidence=confidence,
            summary=f"Elliott: {bias} ({confidence}%), invalidation ${inv:,.2f}" if inv else f"Elliott: {bias} ({confidence}%)",
            detail="\n".join(details),
            data={"per_timeframe": tf_results, "fused_score": d_fused, "invalidation": inv},
        )
