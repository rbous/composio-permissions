from composio_guardrails.domain.models import RawTool
from composio_guardrails.domain.normalize import normalize


def test_normalize_extracts_tool_contract_fields():
    raw = RawTool(
        data={
            "slug": "GMAIL_FETCH_EMAILS",
            "description": "Fetch email",
            "human_description": "Fetch Gmail email",
            "toolkit": {"slug": "gmail"},
            "scopes": ["https://www.googleapis.com/auth/gmail.readonly"],
            "tags": ["readOnlyHint"],
            "no_auth": False,
        }
    )

    tool = normalize(raw)

    assert tool.slug == "GMAIL_FETCH_EMAILS"
    assert tool.toolkit == "gmail"
    assert tool.verb == "FETCH_EMAILS"
    assert tool.scopes == ["https://www.googleapis.com/auth/gmail.readonly"]
    assert tool.hints == ["readOnlyHint"]
    assert "Fetch email" in tool.description
    assert tool.no_auth is False


def test_normalize_defaults_vendor_optionals():
    tool = normalize(RawTool(data={"slug": "GMAIL_LIST_LABELS"}))

    assert tool.toolkit == "gmail"
    assert tool.verb == "LIST_LABELS"
    assert tool.scopes == []
    assert tool.hints == []
