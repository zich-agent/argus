"""Judge — reads the full debate and produces the final verdict."""

from __future__ import annotations

import re

from argus.data.types import (
    DebateResult,
    JudgeVerdict,
    ModuleResult,
    Verdict,
)
from argus.llm.client import LLMClient

JUDGE_SYSTEM = """You are the final judge of a structured trading debate.

You have read a complete multi-round debate between 4 analysts:
- Bull Technical Analyst (argues for buying using TA)
- Bull Fundamental Analyst (argues for buying using fundamentals/narrative)
- Bear Technical Analyst (argues against buying using TA)
- Bear Macro/Risk Analyst (argues against buying using macro/risk)

Your job is to weigh all arguments and produce a FINAL VERDICT.

Output format (follow EXACTLY):

VERDICT: [BUY|SELL|HOLD]
CONFIDENCE: [0-100]

REASONING:
[2-3 paragraphs explaining your decision. Reference specific arguments from the debate.]

INVALIDATION:
[The price level or condition that would invalidate this thesis]

POSITION SUGGESTION:
[Suggested position size and stop loss, e.g. "25% allocation, stop at $X"]

KEY BULL ARGUMENTS:
- [Most compelling bull point]
- [Second most compelling]

KEY BEAR ARGUMENTS:
- [Most compelling bear point]
- [Second most compelling]

Rules:
- Be decisive. Pick BUY, SELL, or HOLD. No hedging with "lean towards".
- Confidence should reflect how clear-cut the debate was.
- If the debate was close, confidence should be low (30-50).
- If one side dominated, confidence should be high (70-90).
- Always include an invalidation level — the line in the sand.
- Position sizing should reflect confidence: low confidence = small size."""


class Judge:
    """Reads full debate transcript and produces final verdict."""

    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    def decide(
        self,
        ticker: str,
        module_results: list[ModuleResult],
        debate: DebateResult,
        position_context: dict | None = None,
    ) -> JudgeVerdict:
        """Produce the final verdict from the debate."""
        # Build the full context
        user_msg = self._build_context(ticker, module_results, debate, position_context)
        raw = self._llm.chat(system=JUDGE_SYSTEM, user=user_msg, temperature=0.2)

        # Parse deterministically
        return self._parse_verdict(raw)

    def _build_context(
        self,
        ticker: str,
        module_results: list[ModuleResult],
        debate: DebateResult,
        position_context: dict | None,
    ) -> str:
        sections = [f"# Judge Review: {ticker}\n"]

        # Module summaries
        sections.append("## Analysis Module Summaries")
        for mr in module_results:
            sections.append(f"- **{mr.name}**: {mr.summary}")
        sections.append("")

        # Position context
        if position_context:
            sections.append("## User's Current Position")
            for k, v in position_context.items():
                sections.append(f"- {k}: {v}")
            sections.append("")

        # Full debate transcript
        sections.append("## Full Debate Transcript")
        for msg in debate.messages:
            sections.append(f"\n**[Round {msg.round}] {msg.agent}:**")
            sections.append(msg.content)

        sections.append(f"\n\nThe debate ran {debate.rounds_completed} rounds. Produce your verdict now.")

        return "\n".join(sections)

    def _parse_verdict(self, raw: str) -> JudgeVerdict:
        """Deterministic parsing of judge output."""
        # Verdict
        m = re.search(r"VERDICT:\s*(BUY|SELL|HOLD)", raw, re.IGNORECASE)
        verdict = Verdict(m.group(1).upper()) if m else Verdict.HOLD

        # Confidence
        m = re.search(r"CONFIDENCE:\s*(\d+)", raw)
        confidence = int(m.group(1)) if m else 50

        # Reasoning
        m = re.search(r"REASONING:\s*\n(.*?)(?=\nINVALIDATION:|\nPOSITION|\nKEY)", raw, re.DOTALL | re.IGNORECASE)
        reasoning = m.group(1).strip() if m else raw[:500]

        # Invalidation
        m = re.search(r"INVALIDATION:\s*\n(.*?)(?=\nPOSITION|\nKEY|\Z)", raw, re.DOTALL | re.IGNORECASE)
        invalidation = m.group(1).strip() if m else "Not specified"

        # Position suggestion
        m = re.search(r"POSITION SUGGESTION:\s*\n(.*?)(?=\nKEY|\Z)", raw, re.DOTALL | re.IGNORECASE)
        position_suggestion = m.group(1).strip() if m else "Not specified"

        # Key arguments
        bull_args = re.findall(r"KEY BULL ARGUMENTS:\s*\n((?:- .*\n?)+)", raw, re.IGNORECASE)
        bear_args = re.findall(r"KEY BEAR ARGUMENTS:\s*\n((?:- .*\n?)+)", raw, re.IGNORECASE)

        def extract_bullets(match_list: list[str]) -> list[str]:
            if not match_list:
                return []
            return [line.strip("- ").strip() for line in match_list[0].strip().split("\n") if line.strip()]

        return JudgeVerdict(
            verdict=verdict,
            confidence=confidence,
            reasoning=reasoning,
            invalidation=invalidation,
            position_suggestion=position_suggestion,
            key_bull_args=extract_bullets(bull_args),
            key_bear_args=extract_bullets(bear_args),
        )
