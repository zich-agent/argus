"""Provider-agnostic LLM client wrapping any OpenAI-compatible API."""

from __future__ import annotations

from openai import OpenAI

from argus.config import Config


class LLMClient:
    """Thin wrapper around OpenAI-compatible chat completions."""

    def __init__(self, config: Config) -> None:
        self._client = OpenAI(
            api_key=config.llm_api_key or "unused",
            base_url=config.llm_base_url,
        )
        self._model = config.llm_model
        self._temperature = config.llm_temperature

    def chat(
        self,
        system: str,
        user: str,
        temperature: float | None = None,
    ) -> str:
        """Single-turn chat completion. Returns assistant content."""
        resp = self._client.chat.completions.create(
            model=self._model,
            temperature=temperature if temperature is not None else self._temperature,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        return resp.choices[0].message.content or ""

    def chat_multi(
        self,
        messages: list[dict[str, str]],
        temperature: float | None = None,
    ) -> str:
        """Multi-turn chat completion. Returns assistant content."""
        resp = self._client.chat.completions.create(
            model=self._model,
            temperature=temperature if temperature is not None else self._temperature,
            messages=messages,
        )
        return resp.choices[0].message.content or ""
