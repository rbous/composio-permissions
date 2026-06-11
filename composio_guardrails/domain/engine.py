from __future__ import annotations

from .models import Action, Decision, Overrides, Policy

# Resolution precedence (first match wins):
#   1. user per-tool pin
#   2. user account+toolkit rule
#   3. user account+tier rule
#   4. user toolkit rule
#   5. generated account override (policy.account_overrides)
#   6. generated tier default (policy.defaults)
# Unknown tools elicit unless a per-tool pin says otherwise (fail-safe).


def decide(
    tool_slug: str,
    policy: Policy,
    account_label: str | None = None,
    overrides: Overrides | None = None,
) -> Decision:
    overrides = overrides or Overrides()

    pinned = overrides.tools.get(tool_slug)
    if pinned is not None:
        return Decision(
            action=pinned,
            reason=f"{tool_slug}: user per-tool pin applied {pinned.value}",
        )

    tier = policy.tools.get(tool_slug)
    if tier is None:
        return Decision(action=Action.ELICIT, reason=f"unknown tool {tool_slug}; eliciting by default")

    toolkit = policy.tool_toolkits.get(tool_slug, "")
    account_rules = overrides.accounts.get(account_label) if account_label else None

    if account_rules is not None and toolkit and toolkit in account_rules.toolkits:
        action = account_rules.toolkits[toolkit].action_for(tier)
        if action is not None:
            return Decision(
                action=action,
                reason=(
                    f"{tool_slug} is {tier.value}; user rule for account "
                    f"'{account_label}' + toolkit '{toolkit}' applied {action.value}"
                ),
            )

    if account_rules is not None and tier in account_rules.tiers:
        action = account_rules.tiers[tier]
        return Decision(
            action=action,
            reason=(
                f"{tool_slug} is {tier.value}; user rule for account "
                f"'{account_label}' applied {action.value}"
            ),
        )

    if toolkit and toolkit in overrides.toolkits:
        action = overrides.toolkits[toolkit].action_for(tier)
        if action is not None:
            return Decision(
                action=action,
                reason=(
                    f"{tool_slug} is {tier.value}; user rule for toolkit "
                    f"'{toolkit}' applied {action.value}"
                ),
            )

    if account_label and account_label in policy.account_overrides:
        generated = policy.account_overrides[account_label]
        if tier in generated:
            action = generated[tier]
            return Decision(
                action=action,
                reason=(
                    f"{tool_slug} is {tier.value}; account override '{account_label}' "
                    f"applied {action.value}"
                ),
            )

    action = policy.defaults[tier]
    return Decision(
        action=action,
        reason=f"{tool_slug} is {tier.value}; default policy applied {action.value}",
    )
