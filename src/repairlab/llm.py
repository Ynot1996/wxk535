"""Provider-agnostic LLM layer (ladder v3: multi-turn message support).

Any OpenAI-compatible endpoint (Groq / OpenRouter / Gemini / DeepSeek / Ollama)
is configured entirely by environment variables:

    RL_BASE_URL   e.g. https://openrouter.ai/api/v1
    RL_API_KEY    provider key
    RL_MODEL      pinned string, e.g. deepseek/deepseek-chat-v3-0324

`chat_messages` is the primary interface: it takes a full message list, which
is how stateful (full-history) conditions are implemented. `chat` remains as
a single-turn convenience wrapper. MockLLM replays scripted responses so the
entire pipeline is testable offline without a key.
"""
from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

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
    def chat_messages(self, system: str, messages: List[Dict[str, str]],
                      temperature: float = 0.0) -> LLMResponse:
        raise NotImplementedError

    def chat(self, system: str, user: str,
             temperature: float = 0.0) -> LLMResponse:
        return self.chat_messages(system, [{"role": "user", "content": user}],
                                  temperature=temperature)


class OpenAICompatibleLLM(BaseLLM):
    def __init__(self):
        from openai import OpenAI
        self.model = os.environ["RL_MODEL"]
        self.client = OpenAI(base_url=os.environ.get("RL_BASE_URL"),
                             api_key=os.environ["RL_API_KEY"])

    def chat_messages(self, system, messages, temperature=0.0) -> LLMResponse:
        import openai
        t0 = time.time()
        delay = 15
        for attempt in range(5):
            try:
                resp = self.client.chat.completions.create(
                    model=self.model, temperature=temperature,
                    messages=[{"role": "system", "content": system}, *messages])
                break
            except openai.RateLimitError as e:
                if attempt == 4:
                    raise
                print(f"[llm] 429 rate limit; retry {attempt + 1}/4 "
                      f"in {delay}s ({e})")
                time.sleep(delay)
                delay = min(delay * 2, 120)
        u = resp.usage
        return LLMResponse(resp.choices[0].message.content or "",
                           getattr(u, "prompt_tokens", 0) if u else 0,
                           getattr(u, "completion_tokens", 0) if u else 0,
                           time.time() - t0)


@dataclass
class MockLLM(BaseLLM):
    responses: List[str] = field(default_factory=list)
    _i: int = 0
    calls: List[Dict] = field(default_factory=list)   # recorded for tests

    def chat_messages(self, system, messages, temperature=0.0) -> LLMResponse:
        self.calls.append({"system": system, "messages": messages})
        text = self.responses[min(self._i, len(self.responses) - 1)]
        self._i += 1
        n_in = sum(len(m["content"]) for m in messages) // 4
        return LLMResponse(text, n_in, len(text) // 4, 0.0)


def make_llm(mock_responses: Optional[List[str]] = None) -> BaseLLM:
    return MockLLM(responses=mock_responses) if mock_responses is not None \
        else OpenAICompatibleLLM()
