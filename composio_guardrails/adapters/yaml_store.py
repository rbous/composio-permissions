from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from composio_guardrails.domain.models import Action, Overrides, Policy, RiskTier


class YamlPolicyStore:
    def save(self, policy: Policy, path: str | Path) -> None:
        Path(path).write_text(yaml.safe_dump(_policy_to_data(policy), sort_keys=True))

    def load(self, path: str | Path) -> Policy:
        data = yaml.safe_load(Path(path).read_text())
        return Policy.model_validate(_data_to_policy(data))


class YamlOverridesStore:
    def load(self, path: str | Path) -> Overrides:
        data = yaml.safe_load(Path(path).read_text()) or {}
        return Overrides.model_validate(data)


def _policy_to_data(policy: Policy) -> dict[str, Any]:
    return {
        "defaults": {tier.value: action.value for tier, action in policy.defaults.items()},
        "account_overrides": {
            label: {tier.value: action.value for tier, action in overrides.items()}
            for label, overrides in policy.account_overrides.items()
        },
        "tools": {slug: tier.value for slug, tier in policy.tools.items()},
        "tool_toolkits": dict(policy.tool_toolkits),
    }


def _data_to_policy(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "defaults": {
            RiskTier[tier]: Action[action] for tier, action in (data.get("defaults") or {}).items()
        },
        "account_overrides": {
            label: {RiskTier[tier]: Action[action] for tier, action in overrides.items()}
            for label, overrides in (data.get("account_overrides") or {}).items()
        },
        "tools": {slug: RiskTier[tier] for slug, tier in (data.get("tools") or {}).items()},
        "tool_toolkits": dict(data.get("tool_toolkits") or {}),
    }
