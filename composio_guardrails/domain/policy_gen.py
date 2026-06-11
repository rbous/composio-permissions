from __future__ import annotations

from .models import Action, Classification, Policy, RiskTier


DEFAULT_ACTIONS = {
    RiskTier.READ: Action.ALLOW,
    RiskTier.WRITE_REVERSIBLE: Action.ELICIT,
    RiskTier.EXTERNAL_COMMS: Action.ELICIT,
    RiskTier.DESTRUCTIVE: Action.ELICIT,
    RiskTier.FINANCIAL_PRIVILEGED: Action.ELICIT,
}

WORK_OVERRIDES = {
    RiskTier.DESTRUCTIVE: Action.DENY,
}


def generate_policy(classifications: list[Classification]) -> Policy:
    return Policy(
        defaults=dict(DEFAULT_ACTIONS),
        account_overrides={"work": dict(WORK_OVERRIDES)},
        tools={classification.tool_slug: classification.tier for classification in classifications},
        tool_toolkits={
            classification.tool_slug: classification.toolkit
            for classification in classifications
            if classification.toolkit
        },
    )
