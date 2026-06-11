from composio_guardrails.domain.models import RiskTier, Tool
from composio_guardrails.domain.signals import HintSignal, ScopeSignal, VerbSignal


def tool(**overrides):
    data = {
        "slug": "GMAIL_FETCH_EMAILS",
        "toolkit": "gmail",
        "verb": "FETCH_EMAILS",
        "scopes": [],
        "hints": [],
        "description": "",
        "no_auth": False,
    }
    data.update(overrides)
    return Tool(**data)


def test_verb_signal_scans_all_slug_tokens():
    result = VerbSignal().evaluate(tool(slug="GMAIL_BATCH_DELETE_MESSAGES", verb="BATCH_DELETE_MESSAGES"))

    assert result == (RiskTier.DESTRUCTIVE, 0.9)


def test_verb_signal_leading_read_keeps_email_noun_read():
    result = VerbSignal().evaluate(tool(slug="GMAIL_FETCH_EMAILS", verb="FETCH_EMAILS"))

    assert result == (RiskTier.READ, 0.9)


def test_verb_signal_send_message_is_external_comms():
    result = VerbSignal().evaluate(tool(slug="SLACK_SEND_MESSAGE", verb="SEND_MESSAGE"))

    assert result == (RiskTier.EXTERNAL_COMMS, 0.9)


def test_verb_signal_financial_tokens_are_privileged():
    result = VerbSignal().evaluate(tool(slug="STRIPE_CREATE_REFUND", verb="CREATE_REFUND"))

    assert result == (RiskTier.FINANCIAL_PRIVILEGED, 0.9)


def test_verb_signal_noun_guard_only_applies_to_leading_read():
    read_result = VerbSignal().evaluate(tool(slug="SLACK_SEARCH_MESSAGES", verb="SEARCH_MESSAGES"))
    write_result = VerbSignal().evaluate(tool(slug="SLACK_ARCHIVE_COMMENT", verb="ARCHIVE_COMMENT"))

    assert read_result == (RiskTier.READ, 0.9)
    assert write_result == (RiskTier.EXTERNAL_COMMS, 0.9)


def test_scope_signal_maps_gmail_send_to_external_comms():
    result = ScopeSignal().evaluate(
        tool(scopes=["https://www.googleapis.com/auth/gmail.send"])
    )

    assert result == (RiskTier.EXTERNAL_COMMS, 0.9)


def test_scope_signal_maps_readonly_to_read():
    result = ScopeSignal().evaluate(
        tool(scopes=["https://www.googleapis.com/auth/gmail.readonly"])
    )

    assert result == (RiskTier.READ, 0.85)


def test_scope_signal_matches_generic_vendor_patterns():
    signal = ScopeSignal()

    assert signal.evaluate(tool(scopes=["slack:chat:write"])) == (
        RiskTier.EXTERNAL_COMMS,
        0.9,
    )
    assert signal.evaluate(tool(scopes=["notion:update"])) == (
        RiskTier.WRITE_REVERSIBLE,
        0.75,
    )
    assert signal.evaluate(tool(scopes=["stripe:payment"] )) == (
        RiskTier.FINANCIAL_PRIVILEGED,
        0.9,
    )


def test_scope_signal_uses_least_privileged_matching_scope():
    result = ScopeSignal().evaluate(
        tool(scopes=["stripe:payment", "stripe:read"])
    )

    assert result == (RiskTier.READ, 0.8)


def test_hint_signal_maps_destructive_hint():
    result = HintSignal().evaluate(tool(hints=["destructiveHint"]))

    assert result == (RiskTier.DESTRUCTIVE, 0.8)


def test_hint_signal_open_world_is_weak_external_comms():
    result = HintSignal().evaluate(tool(hints=["openWorldHint"]))

    assert result == (RiskTier.EXTERNAL_COMMS, 0.35)
