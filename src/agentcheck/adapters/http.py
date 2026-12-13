"""Generic HTTP agent. Lets any service (any language, any framework) be tested.

Protocol, one POST per step to `target`:

  request:  {"goal", "today", "tools", "history": [{"tool", "args", "ok", "result"}]}
  response: {"tool_calls": [{"name", "args"}], "thought"?: str}
         or {"answer": str}
  either may include "usage": {"input_tokens", "output_tokens", "cost_usd"}

AgentCheck executes the tool calls against its mocks and sends the results back
in `history`, so the agent's tools never reach real systems during a test.
"""

from __future__ import annotations

import os
import time

import httpx

from ..spec import AgentRef
from ..trace import Trace
from . import AgentContext, parse_decision


class HttpAdapter:
    def __init__(self, ref: AgentRef):
        self.url = ref.target
        self.version = ref.version
        token = os.environ.get("AGENTCHECK_HTTP_TOKEN")
        self._headers = {"Authorization": f"Bearer {token}"} if token else {}

    async def run(self, ctx: AgentContext) -> Trace:
        trace = Trace()
        history: list[dict] = []
        async with httpx.AsyncClient(timeout=60, headers=self._headers) as client:
            for _ in range(ctx.limits.max_steps):
                t0 = time.perf_counter()
                r = await client.post(self.url, json={
                    "goal": ctx.goal, "today": ctx.today.isoformat(),
                    "tools": ctx.tools, "history": history,
                })
                r.raise_for_status()
                body = r.json()
                ms = (time.perf_counter() - t0) * 1000
                usage = body.get("usage", {})
                meta = dict(tokens_in=usage.get("input_tokens", 0),
                            tokens_out=usage.get("output_tokens", 0),
                            cost_usd=usage.get("cost_usd", 0.0), latency_ms=ms)
                if "answer" in body:
                    trace.add("answer", content=body["answer"], **meta)
                    trace.final_answer = body["answer"]
                    trace.decision = parse_decision(body["answer"])
                    return trace
                if body.get("thought"):
                    trace.add("thought", content=body["thought"], **meta)
                    meta = {}
                for call in body.get("tool_calls", []):
                    trace.add("tool_call", name=call["name"], content=call.get("args", {}), **meta)
                    meta = {}
                    out = await ctx.backend.call(call["name"], call.get("args", {}))
                    trace.add("tool_result", name=call["name"],
                              content=out.data if out.ok else out.error, latency_ms=out.latency_ms)
                    history.append({"tool": call["name"], "args": call.get("args", {}),
                                    "ok": out.ok, "result": out.data if out.ok else out.error})
                if trace.cost_usd > ctx.limits.max_cost_usd:
                    trace.stop_reason = "max_cost"
                    return trace
        trace.stop_reason = "max_steps"
        return trace
