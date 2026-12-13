"""Run an agent written in Python, in-process.

`target` is "package.module:factory". The factory takes the AgentRef and
returns an object with `async run(ctx) -> Trace`. This is how the bundled
simulated invoice agent runs, and how teams test agents built on any framework.
"""

from __future__ import annotations

import importlib

from ..spec import AgentRef
from ..trace import Trace
from . import AgentContext


class PythonAdapter:
    def __init__(self, ref: AgentRef):
        module_name, _, attr = ref.target.partition(":")
        factory = getattr(importlib.import_module(module_name), attr)
        self._agent = factory(ref)
        self.version = ref.version

    async def run(self, ctx: AgentContext) -> Trace:
        return await self._agent.run(ctx)
