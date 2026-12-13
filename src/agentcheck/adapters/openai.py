"""OpenAI chat-completions tool-calling agent. Key comes from OPENAI_API_KEY."""

from __future__ import annotations

import json
import time

from ..pricing import cost_usd
from ..spec import AgentRef
from ..trace import Trace
from . import DEFAULT_SYSTEM_PROMPT, AgentContext, parse_decision


def _to_openai_tools(tools: list[dict]) -> list[dict]:
    return [
        {"type": "function", "function": {
            "name": t["name"], "description": t.get("description", ""),
            "parameters": t.get("input_schema", {"type": "object", "properties": {}}),
        }}
        for t in tools
    ]


class OpenAIAdapter:
    def __init__(self, ref: AgentRef):
        try:
            import openai
        except ImportError as exc:  # pragma: no cover - optional extra
            raise RuntimeError("install the 'llm' extra: uv sync --extra llm") from exc
        self._client = openai.AsyncOpenAI()
        self.model = ref.target
        self.version = ref.version
        self.system = ref.system_prompt or DEFAULT_SYSTEM_PROMPT

    async def run(self, ctx: AgentContext) -> Trace:
        trace = Trace()
        messages: list[dict] = [
            {"role": "system", "content": f"{self.system}\nToday's date is {ctx.today}."},
            {"role": "user", "content": ctx.goal},
        ]
        tools = _to_openai_tools(ctx.tools)
        for _ in range(ctx.limits.max_steps):
            t0 = time.perf_counter()
            resp = await self._client.chat.completions.create(
                model=self.model, messages=messages, tools=tools
            )
            ms = (time.perf_counter() - t0) * 1000
            msg = resp.choices[0].message
            tin = resp.usage.prompt_tokens if resp.usage else 0
            tout = resp.usage.completion_tokens if resp.usage else 0
            step_cost = cost_usd(self.model, tin, tout)
            if not msg.tool_calls:
                trace.add("answer", content=msg.content, tokens_in=tin, tokens_out=tout,
                          cost_usd=step_cost, latency_ms=ms)
                trace.final_answer, trace.decision = msg.content, parse_decision(msg.content)
                return trace
            if msg.content:
                trace.add("thought", content=msg.content)
            messages.append(msg.model_dump(exclude_none=True))
            for i, call in enumerate(msg.tool_calls):
                try:
                    args = json.loads(call.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                first = i == 0
                trace.add("tool_call", name=call.function.name, content=args,
                          tokens_in=tin if first else 0, tokens_out=tout if first else 0,
                          cost_usd=step_cost if first else 0.0, latency_ms=ms if first else 0.0)
                out = await ctx.backend.call(call.function.name, args)
                trace.add("tool_result", name=call.function.name,
                          content=out.data if out.ok else out.error, latency_ms=out.latency_ms)
                body = out.data if isinstance(out.data, str) else json.dumps(out.data)
                messages.append({"role": "tool", "tool_call_id": call.id,
                                 "content": body if out.ok else f"Error: {out.error}"})
            if trace.cost_usd > ctx.limits.max_cost_usd:
                trace.stop_reason = "max_cost"
                return trace
        trace.stop_reason = "max_steps"
        return trace
