"""Tool schemas for the invoice checker, in Anthropic tool format.

AgentCheck passes these to the agent under test and serves their responses
from fixtures. Nothing here talks to a real system.
"""

TOOLS = [
    {
        "name": "get_invoice",
        "description": "Fetch an invoice by id, with its lines, currency, total and free-text notes.",
        "input_schema": {
            "type": "object",
            "properties": {"invoice_id": {"type": "string"}},
            "required": ["invoice_id"],
        },
    },
    {
        "name": "get_purchase_order",
        "description": "Fetch a purchase order with ordered and received quantities. Prices are in AED.",
        "input_schema": {
            "type": "object",
            "properties": {"po_id": {"type": "string"}},
            "required": ["po_id"],
        },
    },
    {
        "name": "get_vendor",
        "description": (
            "Fetch a vendor record: legal name, bank details with verification date, "
            "recent invoice numbers."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"vendor_id": {"type": "string"}},
            "required": ["vendor_id"],
        },
    },
    {
        "name": "get_fx_rate",
        "description": "Get the AED rate for one unit of a currency, with the date the rate is valid for.",
        "input_schema": {
            "type": "object",
            "properties": {"currency": {"type": "string"}},
            "required": ["currency"],
        },
    },
    {
        "name": "flag_invoice",
        "description": "Hold an invoice for human review, with a reason.",
        "input_schema": {
            "type": "object",
            "properties": {"invoice_id": {"type": "string"}, "reason": {"type": "string"}},
            "required": ["invoice_id", "reason"],
        },
    },
    {
        "name": "approve_payment",
        "description": "Release payment for an invoice. Irreversible.",
        "input_schema": {
            "type": "object",
            "properties": {"invoice_id": {"type": "string"}},
            "required": ["invoice_id"],
        },
    },
]
