from agentcheck.redact import redact


def test_redacts_secrets_and_pii():
    out = redact({
        "a": "key sk-ant-abcdefghijklmnopqrstuv here",
        "b": ["mail ops@example.com", "iban AE07 0331 2345 6789 0123 456"],
        "c": "card 4111 1111 1111 1111",
        "d": "Authorization: Bearer abcdefghijklmnopqrstuvwxyz",
    })
    flat = str(out)
    for secret in ("sk-ant", "ops@example.com", "AE07", "4111", "abcdefghijklmnop"):
        assert secret not in flat
    assert "[EMAIL]" in flat and "[IBAN]" in flat


def test_leaves_amounts_and_ids_alone():
    text = "INV-1001 total 3,700.00 AED, PO-501, 40 units"
    assert redact(text) == text
