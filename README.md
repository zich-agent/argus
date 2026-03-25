# Argus — AI Trading Desk

**Multi-agent debate engine for crypto trading analysis.**

Give Argus a ticker. It fetches data from HyperLiquid, runs 6 analysis modules, then 4 AI agents debate the trade in structured rounds. A judge delivers the final verdict.

## Quick Start

```bash
pip install -e .
export OPENAI_API_KEY=sk-...
argus BTCUSD
```

## How It Works

1. **Data Layer** — Fetches OHLCV (1H/4H/1D), funding rates, and open interest from HyperLiquid
2. **Quality Gate** — Validates data sufficiency before analysis
3. **6 Analysis Modules** (all run independently):
   - Trend & Momentum (RSI, MACD, MAs)
   - Elliott Wave (structural wave detection)
   - Volume Profile (volume trends and divergences)
   - Funding & OI (perps microstructure)
   - Support & Resistance (key price levels)
   - News & Fundamentals (recent headlines)
4. **4-Agent Debate** (3 rounds default, 5 with `--deep`):
   - Bull Technical Analyst
   - Bull Fundamental Analyst
   - Bear Technical Analyst
   - Bear Macro/Risk Analyst
5. **Judge** — Reads the full debate, weighs arguments, outputs BUY/SELL/HOLD with confidence, invalidation level, and position sizing

## CLI Options

```bash
argus BTCUSD              # Standard analysis (3 rounds)
argus ETH --deep          # Deep analysis (5 rounds)
argus SOL --rounds 4      # Custom round count
argus BTC --model gpt-4o  # Override model
argus DOGE --json         # JSON output
```

## Configuration

All via environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | required | API key for LLM |
| `OPENAI_BASE_URL` | OpenAI | Base URL (use any OpenAI-compatible API) |
| `ARGUS_MODEL` | gpt-4o | LLM model |
| `ARGUS_DEBATE_ROUNDS` | 3 | Default debate rounds |
| `ARGUS_DATA_DIR` | ./data | Where trade logs are stored |

## Adding Modules

1. Create `argus/modules/my_module.py`
2. Implement `AnalysisModule` (see `base.py`)
3. Add to `registry.py`

Every module receives `MarketData` and returns a `ModuleResult`. No LLM calls in modules (except NewsModule).

## Memory

All analysis runs are logged to `data/trades.jsonl` (append-only). Positions can be tracked in `data/positions.json`.

## License

MIT
