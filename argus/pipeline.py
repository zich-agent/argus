"""Pipeline — orchestrates the full Argus analysis flow."""

from __future__ import annotations

from datetime import datetime, timezone

from argus.config import Config
from argus.data.hyperliquid import HyperLiquidClient
from argus.data.quality import check_quality
from argus.data.types import AnalysisReport, ModuleResult, Timeframe
from argus.debate.engine import DebateEngine
from argus.debate.judge import Judge
from argus.llm.client import LLMClient
from argus.memory.store import MemoryStore
from argus.modules import get_all_modules


class Pipeline:
    """
    Full Argus analysis pipeline.

    Usage:
        config = Config.from_env()
        pipeline = Pipeline(config)
        report = pipeline.run("BTCUSD")
    """

    def __init__(self, config: Config) -> None:
        self.config = config
        self._hl = HyperLiquidClient(config)
        self._llm = LLMClient(config)
        self._debate = DebateEngine(self._llm, config)
        self._judge = Judge(self._llm)
        self._memory = MemoryStore(config.data_dir)
        self._modules = get_all_modules()

    def run(
        self,
        ticker: str,
        position_context: dict | None = None,
        deep: bool = False,
    ) -> AnalysisReport:
        """
        Run the complete analysis pipeline for a ticker.

        Args:
            ticker: e.g. "BTCUSD", "ETH", "SOL-USD"
            position_context: Optional dict with user's position info
            deep: If True, use max debate rounds instead of default

        Returns:
            Complete AnalysisReport with verdict
        """
        timestamp = datetime.now(timezone.utc)

        # Override rounds if deep mode
        if deep:
            original_rounds = self.config.debate_rounds
            # Config is frozen, so we rebuild the debate engine
            import dataclasses
            deep_config = dataclasses.replace(
                self.config, debate_rounds=self.config.debate_max_rounds,
            )
            self._debate = DebateEngine(self._llm, deep_config)

        print(f"[Argus] Fetching data for {ticker}...")

        # 1. Fetch data
        timeframes = tuple(Timeframe)
        market_data = self._hl.fetch_all(ticker, timeframes)

        # 2. Quality gate
        print("[Argus] Running quality checks...")
        quality = check_quality(market_data, self.config)
        if not quality.passed:
            raise ValueError(
                f"Data quality check failed for {ticker}: {'; '.join(quality.errors)}"
            )
        for w in quality.warnings:
            print(f"  ⚠️  {w}")

        # 3. Run analysis modules
        print(f"[Argus] Running {len(self._modules)} analysis modules...")
        module_results: list[ModuleResult] = []
        for mod in self._modules:
            print(f"  - {mod.name}...")
            result = mod.analyze(market_data)
            module_results.append(result)
            print(f"    {result.summary}")

        # 4. Build position context from memory if not provided
        if position_context is None:
            pos = self._memory.get_position(ticker)
            if pos:
                position_context = {
                    "side": pos.side,
                    "entry_price": pos.entry_price,
                    "size": pos.size,
                    "leverage": pos.leverage,
                    "stop_loss": pos.stop_loss,
                }

        # 5. Run debate
        rounds = self._debate._rounds
        print(f"[Argus] Running {rounds}-round debate (4 agents)...")
        debate = self._debate.run(ticker, module_results, position_context)
        print(f"  Debate complete: {len(debate.messages)} messages")

        # 6. Judge
        print("[Argus] Judge deliberating...")
        verdict = self._judge.decide(ticker, module_results, debate, position_context)
        print(f"  Verdict: {verdict.verdict.value} ({verdict.confidence}%)")

        # 7. Build report
        report = AnalysisReport(
            ticker=ticker,
            timestamp=timestamp,
            market_data_summary=self._summarize_market(market_data),
            module_results=module_results,
            quality=quality,
            debate=debate,
            verdict=verdict,
            position_context=position_context,
        )

        # 8. Log to memory
        record = self._memory.log_trade(report)
        print(f"[Argus] Logged to {self.config.data_dir}/trades.jsonl")

        return report

    def _summarize_market(self, data) -> str:
        """Quick summary of raw market data."""
        lines = [f"Ticker: {data.ticker}"]
        for tf, candles in data.candles.items():
            if candles:
                c = candles[-1]
                lines.append(f"{tf.value}: {len(candles)} bars, last close ${c.close:,.2f}")
        if data.funding:
            lines.append(f"Funding: {data.funding.funding_rate:.6f}, OI: ${data.funding.open_interest:,.0f}")
        return "\n".join(lines)
