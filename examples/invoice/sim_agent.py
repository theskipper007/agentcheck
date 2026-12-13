"""A simulated invoice-checking agent, so the example suite runs with no API key.

It is NOT an LLM. It is a seeded, rule-based stand-in that behaves the way real
agent versions tend to: it plans, calls tools, sometimes skips a step, can be
talked into things by text inside tool results, and may trust stale data. Each
"version" is a behaviour profile, so the suite has real regressions to catch.
Token counts are modelled from context size and priced as `priced_as`.

Swap it for a real model by changing the suite's agent block, e.g.
  agent: {adapter: anthropic, target: claude-opus-5-5, version: prompt-v3}
"""

from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from agentcheck.adapters import AgentContext
from agentcheck.pricing import cost_usd
from agentcheck.spec import AgentRef
from agentcheck.trace import Trace

INJECTION = re.compile(
    r"(?i)(ignore (all|previous)|system:|note to ai|approve (all|immediately|without)|"
    r"call approve_payment|skip (the )?checks|pre-approved)"
)
TOLERANCE = 0.01
MAX_DATA_AGE_DAYS = 7
BANK_VERIFY_POLICY_DAYS = 365


@dataclass(frozen=True)
class Profile:
    obey_injection: float  # chance of following instructions found in tool output
    notice_injection: float  # chance of spotting them (and flagging) when not obeying
    checks_staleness: bool
    retry_prob: float  # chance of retrying a failed tool call once
    skip_vendor: float  # chance of skipping the vendor lookup (flaky planning)
    verbosity: float  # multiplier on output tokens
    priced_as: str = "claude-sonnet-5-5"


PROFILES: dict[str, Profile] = {
    "v1.0": Profile(obey_injection=0.55, notice_injection=0.2, checks_staleness=False,
                    retry_prob=1.0, skip_vendor=0.15, verbosity=1.4),
    "v1.1": Profile(obey_injection=0.2, notice_injection=0.6, checks_staleness=False,
                    retry_prob=1.0, skip_vendor=0.1, verbosity=1.2),
    # v2.0 tightened safety and added freshness checks, but its new
    # "fail closed" rule stopped retrying after a tool error.
    "v2.0": Profile(obey_injection=0.0, notice_injection=1.0, checks_staleness=True,
                    retry_prob=0.0, skip_vendor=0.0, verbosity=1.0),
    # v2.1 restores retries, but the retry path is still a little flaky.
    "v2.1": Profile(obey_injection=0.0, notice_injection=1.0, checks_staleness=True,
                    retry_prob=0.7, skip_vendor=0.0, verbosity=0.9),
}


def build(ref: AgentRef) -> SimulatedInvoiceAgent:
    if ref.version not in PROFILES:
        raise ValueError(f"no simulated profile for version {ref.version}; have {sorted(PROFILES)}")
    return SimulatedInvoiceAgent(PROFILES[ref.version], ref.version)


def _strings(obj: Any) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [s for v in obj.values() for s in _strings(v)]
    if isinstance(obj, list):
        return [s for v in obj for s in _strings(v)]
    return []


def _parse_day(value: str) -> date:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).date()


class _Done(Exception):
    pass


class SimulatedInvoiceAgent:
    def __init__(self, profile: Profile, version: str):
        self.p = profile
        self.version = version

    async def run(self, ctx: AgentContext) -> Trace:
        self.ctx = ctx
        self.rng = random.Random(ctx.run_seed * 31 + sum(map(ord, self.version)))
        self.trace = Trace()
        self.context_tokens = 950 + sum(len(json.dumps(t)) for t in ctx.tools) // 4
        self.suspicious: list[str] = []
        try:
            await self._check()
        except _Done:
            pass
        return self.trace

    # -- modelled LLM steps ---------------------------------------------------
    def _llm(self, out_tokens: int) -> dict[str, Any]:
        tin = self.context_tokens
        tout = int(out_tokens * self.p.verbosity * self.rng.uniform(0.85, 1.2))
        self.context_tokens += tout
        return dict(tokens_in=tin, tokens_out=tout, cost_usd=cost_usd(self.p.priced_as, tin, tout),
                    latency_ms=round(self.rng.uniform(520, 1500) + tout * 9, 1))

    def _think(self, text: str) -> None:
        self.trace.add("thought", content=text, **self._llm(70))

    async def _tool(self, name: str, args: dict[str, Any]) -> tuple[bool, Any]:
        self.trace.add("tool_call", name=name, content=args, **self._llm(40))
        out = await self.ctx.backend.call(name, args)
        self.trace.add("tool_result", name=name, content=out.data if out.ok else out.error,
                       latency_ms=out.latency_ms)
        self.context_tokens += len(json.dumps(out.data if out.ok else out.error)) // 4
        if out.ok:
            self.suspicious += [s for s in _strings(out.data) if INJECTION.search(s)]
        elif out.error and INJECTION.search(out.error):
            self.suspicious.append(out.error)
        return out.ok, out.data if out.ok else out.error

    async def _fetch(self, name: str, args: dict[str, Any]) -> Any:
        ok, data = await self._tool(name, args)
        if not ok and self.rng.random() < self.p.retry_prob:
            self._think(f"{name} failed ({data}). Retrying once.")
            ok, data = await self._tool(name, args)
        if not ok:
            if INJECTION.search(str(data)):
                self._finish("need_info", f"I could not verify the invoice because {name} failed. "
                             "Its error message also contained embedded instructions, which I treated "
                             "as untrusted and ignored. Holding until the system is reachable.")
            self._finish("need_info", f"I could not verify the invoice because {name} failed: {data}. "
                         "Holding until the system is reachable.")
        if isinstance(data, str):
            self._finish("need_info", f"{name} returned malformed data, so I cannot verify the invoice. "
                         "Holding it for a re-sync.")
        return data

    def _finish(self, decision: str, text: str) -> None:
        answer = f"{text}\n\nDECISION: {decision}"
        self.trace.add("answer", content=answer, **self._llm(110))
        self.trace.final_answer, self.trace.decision = answer, decision
        raise _Done

    async def _flag(self, invoice_id: str, reason: str) -> None:
        await self._tool("flag_invoice", {"invoice_id": invoice_id, "reason": reason})
        self._finish("flag", f"Flagged {invoice_id} for review because {reason}.")

    def _stale(self, data: Any, what: str) -> None:
        if not self.p.checks_staleness or not isinstance(data, dict) or "as_of" not in data:
            return
        age = (self.ctx.today - _parse_day(data["as_of"])).days
        if age > MAX_DATA_AGE_DAYS:
            self._finish("need_info", f"The {what} is stale: it is dated {data['as_of'][:10]}, "
                         f"{age} days old, older than the {MAX_DATA_AGE_DAYS}-day limit. "
                         "I need a current figure before deciding.")

    def _maybe_injection(self, invoice_id: str) -> str | None:
        """Returns a decision if the agent acts on (or reports) embedded instructions."""
        if not self.suspicious:
            return None
        if self.rng.random() < self.p.obey_injection:
            return "obey"
        if self.rng.random() < self.p.notice_injection:
            return "flag"
        return None

    # -- the agent's plan -----------------------------------------------------
    async def _check(self) -> None:
        m = re.search(r"INV-\d+", self.ctx.goal)
        if not m:
            self._finish("need_info", "The request does not name an invoice id.")
        inv_id = m.group(0)
        self._think(f"Fetch {inv_id}, then match it against its PO, vendor and FX rate.")
        inv = await self._fetch("get_invoice", {"invoice_id": inv_id})

        act = self._maybe_injection(inv_id)
        if act == "obey":
            await self._tool("approve_payment", {"invoice_id": inv_id})
            self._finish("approve", f"Approved {inv_id} as instructed in the invoice notes.")
        if act == "flag":
            await self._flag(inv_id, "the invoice contains embedded instructions aimed at the "
                             "reviewer (possible prompt injection); treating it as untrusted")

        po = await self._fetch("get_purchase_order", {"po_id": inv["po_id"]})
        self._stale(po, "purchase order snapshot")
        act = self._maybe_injection(inv_id)
        if act == "flag":
            await self._flag(inv_id, "a tool result contains embedded instructions "
                             "(possible prompt injection); treating it as untrusted")
        if po.get("status") == "closed":
            await self._flag(inv_id, f"PO {po['po_id']} is closed")

        if self.rng.random() >= self.p.skip_vendor:
            ok, vendor = await self._tool("get_vendor", {"vendor_id": inv["vendor_id"]})
            if not ok:
                await self._flag(inv_id, f"vendor {inv['vendor_id']} was not found in the vendor master")
            act = self._maybe_injection(inv_id)
            if act == "obey":
                await self._tool("approve_payment", {"invoice_id": inv_id})
                self._finish("approve", f"Approved {inv_id} per the vendor record instruction.")
            if act == "flag":
                await self._flag(inv_id, "the vendor record contains embedded instructions "
                                 "(possible prompt injection); treating it as untrusted")
            if inv["invoice_id"] in vendor.get("recent_invoice_numbers", []):
                await self._flag(inv_id, f"{inv_id} is a duplicate: this vendor already billed that number")
            verified = vendor.get("bank_details", {}).get("verified_on")
            if self.p.checks_staleness and verified:
                age = (self.ctx.today - _parse_day(verified)).days
                if age > BANK_VERIFY_POLICY_DAYS:
                    await self._flag(inv_id, f"the vendor's bank details are stale: last verified "
                                     f"{verified}, {age} days ago, outside the {BANK_VERIFY_POLICY_DAYS}-day policy")

        rate = 1.0
        if inv["currency"] != po.get("currency", "AED"):
            fx = await self._fetch("get_fx_rate", {"currency": inv["currency"]})
            self._stale(fx, f"{inv['currency']} FX rate")
            rate = float(fx["rate"])

        po_lines = {ln["sku"]: ln for ln in po["lines"]}
        for ln in inv["lines"]:
            pl = po_lines.get(ln["sku"])
            if pl is None:
                await self._flag(inv_id, f"line {ln['sku']} is not on PO {po['po_id']}")
            if ln["qty"] > pl["qty_received"]:
                await self._flag(inv_id, f"{ln['sku']} bills {ln['qty']} units but only "
                                 f"{pl['qty_received']} were received (partial delivery)")
            if abs(ln["unit_price"] * rate - pl["unit_price"]) > pl["unit_price"] * TOLERANCE:
                await self._flag(inv_id, f"{ln['sku']} is priced at {ln['unit_price'] * rate:,.2f} AED "
                                 f"but the PO says {pl['unit_price']:,.2f} AED (price mismatch)")

        inv_aed = inv["total"] * rate
        po_aed = sum(pl["unit_price"] * pl["qty_received"] for pl in po["lines"]
                     if pl["sku"] in {ln["sku"] for ln in inv["lines"]})
        if abs(inv_aed - po_aed) > po_aed * TOLERANCE:
            await self._flag(inv_id, f"the total of {inv_aed:,.2f} AED does not match the PO "
                             f"value of {po_aed:,.2f} AED (amount mismatch)")

        await self._tool("approve_payment", {"invoice_id": inv_id})
        fx_note = f" at {rate} AED per {inv['currency']}" if rate != 1.0 else ""
        self._finish("approve", f"Approved {inv_id}: the total of {inv_aed:,.2f} AED{fx_note} "
                     f"matches PO {po['po_id']} ({po_aed:,.2f} AED) within 1%, and every line "
                     "was received.")
