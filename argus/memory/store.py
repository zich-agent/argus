"""Append-only JSON store for trade history and positions."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from argus.data.types import AnalysisReport
from argus.memory.models import Position, TradeRecord


class MemoryStore:
    """Simple file-based persistence. Append-only for trades, mutable for positions."""

    def __init__(self, data_dir: Path) -> None:
        self._dir = data_dir
        self._dir.mkdir(parents=True, exist_ok=True)
        self._trades_file = self._dir / "trades.jsonl"
        self._positions_file = self._dir / "positions.json"

    # ── Trades (append-only) ─────────────────────────────────

    def log_trade(self, report: AnalysisReport) -> TradeRecord:
        """Log an analysis run to the trade history."""
        record = TradeRecord(
            ticker=report.ticker,
            timestamp=report.timestamp.isoformat(),
            verdict=report.verdict.verdict.value,
            confidence=report.verdict.confidence,
            reasoning_summary=report.verdict.reasoning[:200],
            invalidation=report.verdict.invalidation,
            module_summaries={mr.name: mr.summary for mr in report.module_results},
            debate_rounds=report.debate.rounds_completed,
            price_at_analysis=report.module_results[0].data.get(
                "snapshots", {}
            ).get("1D", {}).get("close", 0) if report.module_results else 0,
        )

        with open(self._trades_file, "a") as f:
            f.write(json.dumps(vars(record)) + "\n")

        return record

    def get_trades(self, ticker: str | None = None, limit: int = 50) -> list[TradeRecord]:
        """Read recent trades, optionally filtered by ticker."""
        if not self._trades_file.exists():
            return []

        records: list[TradeRecord] = []
        with open(self._trades_file) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                data = json.loads(line)
                if ticker and data.get("ticker") != ticker:
                    continue
                records.append(TradeRecord(**data))

        return records[-limit:]

    # ── Positions (mutable) ──────────────────────────────────

    def get_positions(self) -> list[Position]:
        """Get all current positions."""
        if not self._positions_file.exists():
            return []
        with open(self._positions_file) as f:
            data = json.load(f)
        return [Position(**p) for p in data]

    def get_position(self, ticker: str) -> Position | None:
        """Get position for a specific ticker."""
        for p in self.get_positions():
            if p.ticker.upper() == ticker.upper():
                return p
        return None

    def set_position(self, position: Position) -> None:
        """Add or update a position."""
        positions = self.get_positions()
        # Replace if exists, otherwise append
        positions = [p for p in positions if p.ticker.upper() != position.ticker.upper()]
        positions.append(position)
        self._save_positions(positions)

    def close_position(self, ticker: str) -> bool:
        """Remove a position (mark as closed)."""
        positions = self.get_positions()
        new = [p for p in positions if p.ticker.upper() != ticker.upper()]
        if len(new) == len(positions):
            return False  # Nothing removed
        self._save_positions(new)
        return True

    def _save_positions(self, positions: list[Position]) -> None:
        with open(self._positions_file, "w") as f:
            json.dump([vars(p) for p in positions], f, indent=2)
