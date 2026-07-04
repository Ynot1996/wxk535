"""Provider-agnostic LLM layer.

Any OpenAI-compatible endpoint (Groq / OpenRouter / Gemini / DeepSeek / Ollama)
is configured entirely by environment variables — reproducibility commitment
"version-pinned models" is enforced by requiring an explicit model string:

    RL_BASE_URL   e.g. https://openrouter.ai/api/v1
    RL_API_KEY    provider key
    RL_MODEL      pinned string, e.g. deepseek/deepseek-chat-v3-0324

MockLLM replays scripted responses so the entire pipeline (graph wiring,
sandbox, metrics, all four conditions) is testable offline without a key.
"""
from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass, field
from typing import List, Optional

CODE_FENCE = re.compile(r"```(?:python)?\s*\n(.*?)```", re.DOTALL)


def extract_code(text: str) -> str:
    m = CODE_FENCE.search(text)
    return (m.group(1) if m else text).strip()


@dataclass
class LLMResponse:
    text: str
    prompt_tokens: int
    completion_tokens: int
    latency_s: float


class BaseLLM:
    def chat(self, system: str, user: str, temperature: float = 0.0,
             seed: Optional[int] = None) -> LLMResponse:
        raise NotImplementedError


class OpenAICompatibleLLM(BaseLLM):
    def __init__(self):
        from openai import OpenAI
        self.model = os.environ["RL_MODEL"]
        self.client = OpenAI(base_url=os.environ.get("RL_BASE_URL"),
                             api_key=os.environ["RL_API_KEY"])

    def chat(self, system, user, temperature=0.0, seed=None) -> LLMResponse:
        t0 = time.time()
        kwargs = dict(model=self.model, temperature=temperature,
                      messages=[{"role": "system", "content": system},
                                {"role": "user", "content": user}])
        if seed is not None:
            kwargs["seed"] = seed  # honoured by some providers; logged anyway
        resp = self.client.chat.completions.create(**kwargs)
        u = resp.usage
        return LLMResponse(resp.choices[0].message.content or "",
                           getattr(u, "prompt_tokens", 0) if u else 0,
                           getattr(u, "completion_tokens", 0) if u else 0,
                           time.time() - t0)


@dataclass
class MockLLM(BaseLLM):
    responses: List[str] = field(default_factory=list)
    _i: int = 0

    def chat(self, system, user, temperature=0.0, seed=None) -> LLMResponse:
        text = self.responses[min(self._i, len(self.responses) - 1)]
        self._i += 1
        return LLMResponse(text, len(user) // 4, len(text) // 4, 0.0)


def make_llm(mock_responses: Optional[List[str]] = None) -> BaseLLM:
    return MockLLM(responses=mock_responses) if mock_responses is not None \
        else OpenAICompatibleLLM()
