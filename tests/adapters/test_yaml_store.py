from composio_guardrails.adapters.yaml_store import YamlPolicyStore
from composio_guardrails.domain.models import Action, Policy, RiskTier


def test_yaml_policy_store_round_trips_policy(tmp_path):
    policy = Policy(
        defaults={
            RiskTier.READ: Action.ALLOW,
            RiskTier.WRITE_REVERSIBLE: Action.ELICIT,
            RiskTier.EXTERNAL_COMMS: Action.ELICIT,
            RiskTier.DESTRUCTIVE: Action.ELICIT,
            RiskTier.FINANCIAL_PRIVILEGED: Action.ELICIT,
        },
        account_overrides={"work": {RiskTier.DESTRUCTIVE: Action.DENY}},
        tools={"GMAIL_FETCH_EMAILS": RiskTier.READ},
    )
    path = tmp_path / "policy.yaml"

    store = YamlPolicyStore()
    store.save(policy, path)
    loaded = store.load(path)

    assert loaded == policy
