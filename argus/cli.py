"""CLI entry point for Argus."""

from __future__ import annotations

import argparse
import sys

from argus.config import Config
from argus.pipeline import Pipeline


def _format_report(report) -> str:
    """Format an AnalysisReport for terminal output."""
    v = report.verdict
    lines = [
        "",
        "=" * 60,
        f"  ARGUS — {report.ticker}",
        f"  {report.timestamp.strftime('%Y-%m-%d %H:%M UTC')}",
        "=" * 60,
        "",
        f"  VERDICT:    {v.verdict.value}",
        f"  CONFIDENCE: {v.confidence}%",
        f"  INVALIDATION: {v.invalidation}",
        f"  POSITION:   {v.position_suggestion}",
        "",
        "─" * 60,
        "  MODULE SUMMARIES",
        "─" * 60,
    ]

    for mr in report.module_results:
        lines.append(f"  {mr.name:25s} {mr.bias:8s} ({mr.confidence:3d}%) {mr.summary}")

    lines.extend([
        "",
        "─" * 60,
        "  REASONING",
        "─" * 60,
        "",
        f"  {v.reasoning}",
        "",
    ])

    if v.key_bull_args:
        lines.append("  KEY BULL ARGUMENTS:")
        for a in v.key_bull_args:
            lines.append(f"    + {a}")
        lines.append("")

    if v.key_bear_args:
        lines.append("  KEY BEAR ARGUMENTS:")
        for a in v.key_bear_args:
            lines.append(f"    - {a}")
        lines.append("")

    if report.quality.warnings:
        lines.append("  ⚠️  DATA WARNINGS:")
        for w in report.quality.warnings:
            lines.append(f"    {w}")
        lines.append("")

    lines.append(f"  Debate: {report.debate.rounds_completed} rounds, {len(report.debate.messages)} messages")
    lines.append("=" * 60)

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="argus",
        description="Argus — AI Trading Desk. Multi-agent debate for any ticker.",
    )
    parser.add_argument("ticker", help="Ticker to analyze (e.g. BTCUSD, ETH, SOL)")
    parser.add_argument("--deep", action="store_true", help="Use max debate rounds (5)")
    parser.add_argument("--model", default=None, help="Override LLM model")
    parser.add_argument("--rounds", type=int, default=None, help="Override debate rounds")
    parser.add_argument("--json", action="store_true", help="Output raw JSON instead of formatted text")

    args = parser.parse_args(argv)

    config = Config.from_env()

    # Apply CLI overrides
    if args.model or args.rounds:
        import dataclasses
        overrides = {}
        if args.model:
            overrides["llm_model"] = args.model
        if args.rounds:
            overrides["debate_rounds"] = args.rounds
        config = dataclasses.replace(config, **overrides)

    pipeline = Pipeline(config)

    try:
        report = pipeline.run(
            ticker=args.ticker,
            deep=args.deep,
        )
    except ValueError as e:
        print(f"\n❌ {e}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        import json
        from dataclasses import asdict
        # Serialize what we can
        output = {
            "ticker": report.ticker,
            "timestamp": report.timestamp.isoformat(),
            "verdict": report.verdict.verdict.value,
            "confidence": report.verdict.confidence,
            "reasoning": report.verdict.reasoning,
            "invalidation": report.verdict.invalidation,
            "position_suggestion": report.verdict.position_suggestion,
            "key_bull_args": report.verdict.key_bull_args,
            "key_bear_args": report.verdict.key_bear_args,
            "modules": [
                {"name": mr.name, "bias": mr.bias, "confidence": mr.confidence, "summary": mr.summary}
                for mr in report.module_results
            ],
            "debate_rounds": report.debate.rounds_completed,
            "debate_messages": len(report.debate.messages),
        }
        print(json.dumps(output, indent=2))
    else:
        print(_format_report(report))


if __name__ == "__main__":
    main()
