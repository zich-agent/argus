# Argus — AI Trading Desk

**Argus** (the hundred-eyed giant) — sees every angle before making a decision.

## Overview

Open-source AI trading analysis tool. Give it a ticker, it runs a structured multi-agent debate and returns a verdict with full reasoning.

## Pipeline

```
User: "argus BTCUSD"
    │
    ▼
┌─────────────────────────────┐
│  1. DATA LAYER              │
│  HyperLiquid API            │
│  OHLCV (1H/4H/1D)          │
│  Funding rate, OI, liqs     │
│  Data quality gate          │
└─────────────┬───────────────┘
              ▼
┌─────────────────────────────┐
│  2. ANALYSIS MODULES        │
│  (run in parallel)          │
│  - Elliott Wave             │
│  - Trend & Momentum         │
│  - Volume Profile           │
│  - Funding & OI             │
│  - Support / Resistance     │
│  - News & Fundamentals      │
└─────────────┬───────────────┘
              ▼
┌─────────────────────────────┐
│  3. DEBATE ENGINE           │
│  4 agents, N rounds         │
│  Bull-Technical             │
│  Bull-Fundamental           │
│  Bear-Technical             │
│  Bear-Macro                 │
└─────────────┬───────────────┘
              ▼
┌─────────────────────────────┐
│  4. JUDGE                   │
│  Reads full debate           │
│  Weighs arguments           │
│  Outputs verdict + sizing   │
└─────────────┬───────────────┘
              ▼
┌─────────────────────────────┐
│  5. MEMORY                  │
│  Trade log (all verdicts)   │
│  User positions             │
│  Historical accuracy        │
└─────────────────────────────┘
```

## Directory Structure

```
argus/
├── argus/                  # Core package
│   ├── __init__.py
│   ├── cli.py              # Entry point
│   ├── config.py           # Configuration
│   ├── pipeline.py         # Orchestrates the full pipeline
│   │
│   ├── data/               # Data layer
│   │   ├── __init__.py
│   │   ├── hyperliquid.py  # HyperLiquid API client
│   │   ├── quality.py      # Data quality gate
│   │   └── types.py        # Data models (OHLCV, FundingRate, etc.)
│   │
│   ├── modules/            # Analysis modules (pluggable)
│   │   ├── __init__.py
│   │   ├── base.py         # Module interface
│   │   ├── elliott_wave.py
│   │   ├── trend.py        # RSI, MACD, MAs
│   │   ├── volume.py       # Volume profile
│   │   ├── funding.py      # Funding rate + OI
│   │   ├── levels.py       # Support / resistance
│   │   └── news.py         # Web search for fundamentals
│   │
│   ├── debate/             # Debate engine
│   │   ├── __init__.py
│   │   ├── engine.py       # Runs the debate rounds
│   │   ├── agents.py       # Agent definitions (bull/bear personas)
│   │   └── judge.py        # Final verdict
│   │
│   ├── memory/             # Persistence layer
│   │   ├── __init__.py
│   │   ├── store.py        # Trade log, positions, history
│   │   └── models.py       # Data models for trades/positions
│   │
│   └── llm/                # LLM abstraction
│       ├── __init__.py
│       └── client.py       # Provider-agnostic LLM client
│
├── tests/                  # Tests
├── data/                   # Runtime data (trade logs, etc.)
├── pyproject.toml          # Package config
├── README.md
└── LICENSE                 # MIT
```

## Design Principles

1. **Zero vendor lock-in** — LLM client wraps any OpenAI-compatible API
2. **Every module is independent** — add/remove without touching core
3. **Deterministic where possible** — TA calculations never use LLM
4. **Memory is append-only** — full audit trail, nothing deleted
5. **Type-safe** — dataclasses/Pydantic throughout
6. **Testable** — every component has a clear interface
