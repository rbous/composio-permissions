from composio_guardrails.domain.engine import decide
from composio_guardrails.domain.models import (
    AccountRules,
    Action,
    Overrides,
    Policy,
    RiskTier,
    ToolkitRule,
)


def base_policy() -> Policy:
    return Policy(
        defaults={
            RiskTier.READ: Action.ALLOW,
            RiskTier.WRITE_REVERSIBLE: Action.ELICIT,
            RiskTier.EXTERNAL_COMMS: Action.ELICIT,
            RiskTier.DESTRUCTIVE: Action.ELICIT,
            RiskTier.FINANCIAL_PRIVILEGED: Action.ELICIT,
        },
        account_overrides={"work": {RiskTier.DESTRUCTIVE: Action.DENY}},
        tools={
            "GMAIL_DELETE_DRAFT": RiskTier.DESTRUCTIVE,
            "GITHUB_DELETE_A_REPOSITORY": RiskTier.DESTRUCTIVE,
            "STRIPE_LIST_CHARGES": RiskTier.READ,
            "GMAIL_FETCH_EMAILS": RiskTier.READ,
        },
        tool_toolkits={
            "GMAIL_DELETE_DRAFT": "gmail",
            "GITHUB_DELETE_A_REPOSITORY": "github",
            "STRIPE_LIST_CHARGES": "stripe",
            "GMAIL_FETCH_EMAILS": "gmail",
        },
    )


def test_no_overrides_behaves_as_before():
    decision = decide("GMAIL_DELETE_DRAFT", base_policy(), account_label="work")
    assert decision.action == Action.DENY
    assert "account override 'work'" in decision.reason


def test_tool_pin_beats_everything():
    overrides = Overrides(tools={"GMAIL_FETCH_EMAILS": Action.DENY})
    decision = decide("GMAIL_FETCH_EMAILS", base_policy(), overrides=overrides)
    assert decision.action == Action.DENY
    assert "per-tool pin" in decision.reason


def test_tool_pin_applies_to_unknown_tool():
    overrides = Overrides(tools={"NOT_IN_POLICY": Action.ALLOW})
    decision = decide("NOT_IN_POLICY", base_policy(), overrides=overrides)
    assert decision.action == Action.ALLOW


def test_unknown_tool_still_elicits_without_pin():
    decision = decide("NOT_IN_POLICY", base_policy(), overrides=Overrides())
    assert decision.action == Action.ELICIT


def test_account_toolkit_rule_beats_account_tier_rule():
    overrides = Overrides(
        accounts={
            "work": AccountRules(
                tiers={RiskTier.DESTRUCTIVE: Action.DENY},
                toolkits={
                    "github": ToolkitRule(tiers={RiskTier.DESTRUCTIVE: Action.ELICIT})
                },
            )
        }
    )
    github = decide(
        "GITHUB_DELETE_A_REPOSITORY", base_policy(), account_label="work", overrides=overrides
    )
    gmail = decide(
        "GMAIL_DELETE_DRAFT", base_policy(), account_label="work", overrides=overrides
    )
    assert github.action == Action.ELICIT
    assert "toolkit 'github'" in github.reason
    assert gmail.action == Action.DENY


def test_user_account_tier_beats_generated_account_override():
    overrides = Overrides(
        accounts={"work": AccountRules(tiers={RiskTier.DESTRUCTIVE: Action.ELICIT})}
    )
    decision = decide(
        "GMAIL_DELETE_DRAFT", base_policy(), account_label="work", overrides=overrides
    )
    assert decision.action == Action.ELICIT
    assert "user rule for account 'work'" in decision.reason


def test_toolkit_rule_default_applies_to_all_tiers():
    overrides = Overrides(toolkits={"stripe": ToolkitRule(default=Action.ELICIT)})
    decision = decide("STRIPE_LIST_CHARGES", base_policy(), overrides=overrides)
    assert decision.action == Action.ELICIT
    assert "toolkit 'stripe'" in decision.reason


def test_toolkit_tier_rule_beats_toolkit_default():
    overrides = Overrides(
        toolkits={
            "stripe": ToolkitRule(
                default=Action.ELICIT, tiers={RiskTier.READ: Action.ALLOW}
            )
        }
    )
    decision = decide("STRIPE_LIST_CHARGES", base_policy(), overrides=overrides)
    assert decision.action == Action.ALLOW


def test_overrides_parse_from_plain_yaml_shapes():
    overrides = Overrides.model_validate(
        {
            "accounts": {
                "work": {"toolkits": {"gmail": {"tiers": {"DESTRUCTIVE": "DENY"}}}}
            },
            "toolkits": {"stripe": {"default": "ELICIT"}},
            "tools": {"GMAIL_SEND_EMAIL": "DENY"},
        }
    )
    assert overrides.tools["GMAIL_SEND_EMAIL"] == Action.DENY
    assert (
        overrides.accounts["work"].toolkits["gmail"].tiers[RiskTier.DESTRUCTIVE]
        == Action.DENY
    )
