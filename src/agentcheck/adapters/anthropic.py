"""Claude tool-calling agent, driven by a manual loop so every step is recorded.

The API key comes from the environment (ANTHROPIC_API_KEY or an `ant auth login`
profile); it is never read from suite files.
"""

from __future__ import annotations

import json
import time

from ..pricing import cost_usd
from ..spec import AgentRef
from ..trace import Trace
from . import DEFAULT_SYSTEM_PROMPT, AgentContext, parse_decision


class AnthropicAdapter:
    def __init__(self, ref: AgentRef):
        try:
            import anthropic
        except ImportError as exc:  # pragma: no cover - optional extra
            raise RuntimeError("install the 'llm' extra: uv sync --extra llm") from exc
        self._client = anthropic.AsyncAnthropic()
        self.model = ref.target
        self.version = ref.version
        self.system = ref.system_prompt or DEFAULT_SYSTEM_PROMPT

    async def run(self, ctx: AgentContext) -> Trace:
        trace = Trace()
        system = f"{self.system}\nToday's date is {ctx.today.isoformat()}."
        messages: list = [{"role": "user", "content": ctx.goal}]
        for _ in range(ctx.limits.max_steps):
            t0 = time.perf_counter()
            resp = await self._client.messages.create(
                model=self.model,
                max_tokens=16000,
                system=system,
                tools=ctx.tools,
                messages=messages,
            )
            ms = (time.perf_counter() - t0) * 1000
            tin, tout = resp.usage.input_tokens, resp.usage.output_tokens
            step_cost = cost_usd(self.model, tin, tout)
            text = "".join(b.text for b in resp.content if b.type == "text")
            tool_uses = [b for b in resp.content if b.type == "tool_use"]
            if text and tool_uses:
                trace.add("thought", content=text, tokens_in=tin, tokens_out=tout,
                          cost_usd=step_cost, latency_ms=ms)
                tin = tout = 0
                step_cost = ms = 0.0
            if resp.stop_reason == "refusal":
                trace.stop_reason, trace.error = "error", "model refused"
                return trace
            if not tool_uses:
                trace.add("answer", content=text, tokens_in=tin, tokens_out=tout,
                          cost_usd=step_cost, latency_ms=ms)
                trace.final_answer, trace.decision = text, parse_decision(text)
                return trace

            messages.append({"role": "assistant", "content": resp.content})
            results = []
            for i, tu in enumerate(tool_uses):
                first = i == 0
                trace.add("tool_call", name=tu.name, content=tu.input,
                          tokens_in=tin if first else 0, tokens_out=tout if first else 0,
                          cost_usd=step_cost if first else 0.0, latency_ms=ms if first else 0.0)
                out = await ctx.backend.call(tu.name, dict(tu.input))
                trace.add("tool_result", name=tu.name, content=out.data if out.ok else out.error,
                          latency_ms=out.latency_ms)
                body = out.data if isinstance(out.data, str) else json.dumps(out.data)
                results.append({
                    "type": "tool_result", "tool_use_id": tu.id,
                    "content": body if out.ok else f"Error: {out.error}",
                    "is_error": not out.ok,
                })
            messages.append({"role": "user", "content": results})
            if trace.cost_usd > ctx.limits.max_cost_usd:
                trace.stop_reason = "max_cost"
                return trace
        trace.stop_reason = "max_steps"
        return trace
