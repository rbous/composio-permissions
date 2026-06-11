from composio_guardrails.domain.models import Action, Classification, RiskTier
from composio_guardrails.domain.policy_gen import generate_policy


def test_generate_policy_includes_defaults_work_override_and_tool_tiers():
    policy = generate_policy(
        [
            Classification(
                tool_slug="GMAIL_FETCH_EMAILS",
                tier=RiskTier.READ,
                confidence=0.9,
                signals_used=["VerbSignal"],
                rationale="test",
            ),
            Classification(
                tool_slug="GMAIL_BATCH_DELETE_MESSAGES",
                tier=RiskTier.DESTRUCTIVE,
                confidence=0.9,
                signals_used=["VerbSignal"],
                rationale="test",
            ),
        ]
    )

    assert policy.defaults[RiskTier.READ] == Action.ALLOW
    assert policy.defaults[RiskTier.DESTRUCTIVE] == Action.ELICIT
    assert policy.account_overrides["work"][RiskTier.DESTRUCTIVE] == Action.DENY
    assert policy.tools["GMAIL_FETCH_EMAILS"] == RiskTier.READ
