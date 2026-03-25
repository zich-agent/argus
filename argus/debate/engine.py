"""Debate engine — runs N rounds of structured 4-agent argumentation."""

from __future__ import annotations

from argus.config import Config
from argus.data.types import DebateMessage, DebateResult, ModuleResult
from argus.debate.agents import ALL_AGENTS, AgentPersona
from argus.llm.client import LLMClient


class DebateEngine:
    """Orchestrates multi-round debate between bull and bear agents."""

    def __init__(self, llm: LLMClient, config: Config) -> None:
        self._llm = llm
        self._rounds = config.debate_rounds

    def run(
        self,
        ticker: str,
        module_results: list[ModuleResult],
        position_context: dict | None = None,
    ) -> DebateResult:
        """
        Run the full debate.
        Returns transcript of all messages across all rounds.
        """
        # Build the data brief that all agents see
        brief = self._build_brief(ticker, module_results, position_context)

        messages: list[DebateMessage] = []

        for round_num in range(1, self._rounds + 1):
            # Each agent argues in sequence, seeing all previous messages
            for agent in ALL_AGENTS:
                transcript = self._format_transcript(messages)
                response = self._get_agent_response(
                    agent, brief, transcript, round_num,
                )
                messages.append(DebateMessage(
                    agent=agent.id,
                    round=round_num,
                    content=response,
                ))

        return DebateResult(messages=messages, rounds_completed=self._rounds)

    def _build_brief(
        self,
        ticker: str,
        module_results: list[ModuleResult],
        position_context: dict | None,
    ) -> str:
        """Compile all module outputs into a single data brief."""
        sections = [f"# Market Data Brief: {ticker}\n"]

        for mr in module_results:
            sections.append(f"## {mr.name} — {mr.bias.upper()} ({mr.confidence}%)")
            sections.append(mr.detail)
            sections.append("")

        if position_context:
            sections.append("## User Position Context")
            for k, v in position_context.items():
                sections.append(f"- {k}: {v}")
            sections.append("")

        return "\n".join(sections)

    def _format_transcript(self, messages: list[DebateMessage]) -> str:
        """Format debate history for agent context."""
        if not messages:
            return "No previous arguments. You are opening the debate."

        lines = ["## Debate History\n"]
        for msg in messages:
            lines.append(f"**[Round {msg.round}] {msg.agent}:**")
            lines.append(msg.content)
            lines.append("")

        return "\n".join(lines)

    def _get_agent_response(
        self,
        agent: AgentPersona,
        brief: str,
        transcript: str,
        round_num: int,
    ) -> str:
        """Get one agent's response for one round."""
        user_msg = (
            f"Round {round_num} of {self._rounds}.\n\n"
            f"{brief}\n\n"
            f"{transcript}\n\n"
            f"Give your argument now. Be specific, use data, and counter opposing arguments."
        )

        return self._llm.chat(
            system=agent.system_prompt,
            user=user_msg,
            temperature=0.4,
        )
