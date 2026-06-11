from composio_guardrails.domain.engine import decide
from composio_guardrails.domain.models import Action, Policy, RiskTier
from composio_guardrails.domain.policy_gen import DEFAULT_ACTIONS, WORK_OVERRIDES


def test_engine_elicits_unknown_tool():
    policy = Policy(defaults=DEFAULT_ACTIONS, account_overrides={}, tools={})

    decision = decide("GMAIL_UNKNOWN", policy)

    assert decision.action == Action.ELICIT
    assert decision.reason == "unknown tool GMAIL_UNKNOWN; eliciting by default"


def test_engine_applies_default_action():
    policy = Policy(
        defaults=DEFAULT_ACTIONS,
        account_overrides={"work": WORK_OVERRIDES},
        tools={"GMAIL_FETCH_EMAILS": RiskTier.READ},
    )

    decision = decide("GMAIL_FETCH_EMAILS", policy)

    assert decision.action == Action.ALLOW
    assert decision.reason == "GMAIL_FETCH_EMAILS is READ; default policy applied ALLOW"


def test_engine_applies_work_override():
    policy = Policy(
        defaults=DEFAULT_ACTIONS,
        account_overrides={"work": WORK_OVERRIDES},
        tools={"GMAIL_BATCH_DELETE_MESSAGES": RiskTier.DESTRUCTIVE},
    )

    decision = decide("GMAIL_BATCH_DELETE_MESSAGES", policy, account_label="work")

    assert decision.action == Action.DENY
    assert (
        decision.reason
        == "GMAIL_BATCH_DELETE_MESSAGES is DESTRUCTIVE; account override 'work' applied DENY"
    )
