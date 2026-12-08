from backend.core.logging import REDACTED, redact_secrets


def test_top_level_and_nested_secrets_redacted():
    event = {
        "event": "graph_call",
        "access_token": "EAAB...",
        "headers": {"Authorization": "Bearer x", "x-api-key": "k", "accept": "json"},
        "items": [{"client_secret": "s", "id": 1}],
        "user": "owner",
    }
    out = redact_secrets(None, "info", dict(event))
    assert out["access_token"] == REDACTED
    assert out["headers"] == {"Authorization": REDACTED, "x-api-key": REDACTED, "accept": "json"}
    assert out["items"] == [{"client_secret": REDACTED, "id": 1}]
    assert out["user"] == "owner" and out["event"] == "graph_call"
