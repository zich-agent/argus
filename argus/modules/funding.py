"""Funding Rate & Open Interest module — HyperLiquid perps microstructure."""

from __future__ import annotations

from argus.data.types import MarketData, ModuleResult
from argus.modules.base import AnalysisModule


class FundingModule(AnalysisModule):
    @property
    def name(self) -> str:
        return "funding_oi"

    def analyze(self, data: MarketData) -> ModuleResult:
        f = data.funding
        if f is None:
            return ModuleResult(
                name=self.name, bias="neutral", confidence=0,
                summary="No funding data available",
                detail="Funding data not available for this ticker.",
            )

        rate = f.funding_rate
        oi = f.open_interest
        mark = f.mark_price

        details: list[str] = []
        score = 0.0

        # Funding rate interpretation
        annualized = rate * 3 * 365 * 100  # 8h rate -> annualized %
        details.append(f"Funding rate: {rate:.6f} ({annualized:+.1f}% annualized)")
        details.append(f"Open interest: ${oi:,.0f}")
        details.append(f"Mark price: ${mark:,.2f}")

        if rate > 0.0005:
            details.append("High positive funding — longs paying shorts, crowded long")
            score -= 0.5  # contrarian bearish
        elif rate > 0.0001:
            details.append("Moderately positive funding — slight long bias")
            score -= 0.2
        elif rate < -0.0005:
            details.append("Negative funding — shorts paying longs, crowded short")
            score += 0.5  # contrarian bullish
        elif rate < -0.0001:
            details.append("Moderately negative funding — slight short bias")
            score += 0.2
        else:
            details.append("Funding near neutral — no strong positioning signal")

        # OI context (we can't compare to history without historical data,
        # but we note the absolute level)
        if oi > 0:
            oi_to_price = oi / mark if mark > 0 else 0
            details.append(f"OI/Price ratio: {oi_to_price:,.0f}")

        bias = "bullish" if score > 0.2 else ("bearish" if score < -0.2 else "neutral")
        confidence = min(100, int(abs(score) * 60))

        return ModuleResult(
            name=self.name,
            bias=bias,
            confidence=confidence,
            summary=f"Funding: {bias} ({confidence}%) — rate {rate:.6f}",
            detail="\n".join(details),
            data={"funding_rate": rate, "oi": oi, "mark": mark, "annualized_pct": annualized},
        )
