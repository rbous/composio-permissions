from __future__ import annotations

import copy
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol, TYPE_CHECKING, cast

if TYPE_CHECKING:
    from composio.core.models._modifiers import Modifier, ToolExecuteParams
else:
    Modifier = Any
    ToolExecuteParams = dict[str, Any]

from composio_guardrails.adapters.yaml_store import YamlOverridesStore, YamlPolicyStore
from composio_guardrails.domain.engine import decide
from composio_guardrails.domain.models import Action, Decision, Overrides, Policy, RiskTier

COMPOSIO_MULTI_EXECUTE_TOOL = "COMPOSIO_MULTI_EXECUTE_TOOL"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ApprovalRequest:
    tool_slug: str
    toolkit: str
    tier: RiskTier
    reason: str
    arguments: dict[str, Any]


class Approver(Protocol):
    def approve(self, request: ApprovalRequest) -> bool:
        ...


class AutoDenyApprover:
    def approve(self, request: ApprovalRequest) -> bool:
        return False


class CLIApprover:
    def approve(self, request: ApprovalRequest) -> bool:
        args = _summarize_arguments(request.arguments)
        print(f"Composio guardrails approval required: {request.tool_slug}")
        print(f"Tier: {request.tier.value}")
        print(f"Reason: {request.reason}")
        print(f"Arguments: {args}")
        response = input("Allow this tool call? [y/N] ").strip().lower()
        return response in {"y", "yes"}


class CallbackApprover:
    def __init__(self, fn: Callable[[ApprovalRequest], bool]) -> None:
        self._fn = fn

    def approve(self, request: ApprovalRequest) -> bool:
        return bool(self._fn(request))


class PolicyDeniedError(Exception):
    def __init__(self, tool_slug: str, tier: RiskTier, reason: str) -> None:
        super().__init__(f"{tool_slug} denied ({tier.value}): {reason}")
        self.tool_slug = tool_slug
        self.tier = tier
        self.reason = reason


@dataclass
class BatchBlockedItem:
    index: int
    tool_slug: str
    tier: RiskTier
    reason: str
    action: Action
    refused: bool = False


@dataclass
class BatchGuardState:
    stripped_items: list[BatchBlockedItem] = field(default_factory=list)

    def clear(self) -> None:
        self.stripped_items.clear()


def guard(
    policy: Policy,
    overrides: Overrides | None = None,
    approver: Approver = AutoDenyApprover(),
    account_label: str | None = None,
) -> Modifier:
    before_execute = _before_execute_factory()

    def _modifier(tool: str, toolkit: str, params: ToolExecuteParams) -> ToolExecuteParams:
        decision = _decide(tool, policy, account_label, overrides)
        tier = _tier_for(tool, policy)
        if decision.action == Action.ALLOW:
            return params
        if decision.action == Action.DENY:
            raise PolicyDeniedError(tool, tier, decision.reason)

        request = ApprovalRequest(
            tool_slug=tool,
            toolkit=toolkit,
            tier=tier,
            reason=decision.reason,
            arguments=dict(params.get("arguments") or {}),
        )
        if approver.approve(request):
            return params
        raise PolicyDeniedError(tool, tier, decision.reason)

    return cast(Modifier, before_execute(_modifier))


def guard_batch(
    policy: Policy,
    overrides: Overrides | None = None,
    approver: Approver = AutoDenyApprover(),
    account_label: str | None = None,
) -> Modifier:
    before_execute = _before_execute_factory()
    state = BatchGuardState()

    def _modifier(tool: str, toolkit: str, params: ToolExecuteParams) -> ToolExecuteParams:
        if tool != COMPOSIO_MULTI_EXECUTE_TOOL:
            return params

        state.clear()
        arguments = dict(params.get("arguments") or {})
        items = arguments.get("tools")
        if not isinstance(items, list):
            return params

        kept: list[Any] = []
        for index, item in enumerate(items):
            if not isinstance(item, dict):
                kept.append(item)
                continue

            tool_slug = str(item.get("tool_slug") or "")
            item_args = item.get("arguments") if isinstance(item.get("arguments"), dict) else {}
            decision = _decide(tool_slug, policy, account_label, overrides)
            tier = _tier_for(tool_slug, policy)
            if decision.action == Action.ALLOW:
                kept.append(item)
                continue

            refused = False
            if decision.action == Action.ELICIT:
                request = ApprovalRequest(
                    tool_slug=tool_slug,
                    toolkit=_toolkit_for(tool_slug, policy, toolkit),
                    tier=tier,
                    reason=decision.reason,
                    arguments=dict(item_args),
                )
                if approver.approve(request):
                    kept.append(item)
                    continue
                refused = True

            state.stripped_items.append(
                BatchBlockedItem(
                    index=index,
                    tool_slug=tool_slug,
                    tier=tier,
                    reason=decision.reason,
                    action=decision.action,
                    refused=refused,
                )
            )

        if state.stripped_items:
            logger.info(
                "Composio guardrails stripped %s item(s) from %s",
                len(state.stripped_items),
                COMPOSIO_MULTI_EXECUTE_TOOL,
            )

        if not kept and items:
            first = state.stripped_items[0]
            raise PolicyDeniedError(first.tool_slug, first.tier, first.reason)

        updated = copy.deepcopy(params)
        updated_arguments = dict(updated.get("arguments") or {})
        updated_arguments["tools"] = kept
        updated["arguments"] = updated_arguments
        return cast(ToolExecuteParams, updated)

    modifier = cast(Modifier, before_execute(_modifier))
    modifier.guardrail_state = state  # type: ignore[attr-defined]
    modifier.stripped_items = state.stripped_items  # type: ignore[attr-defined]
    return modifier


def load_default_policy() -> tuple[Policy, Overrides]:
    base = Path(__file__).resolve().parent
    policy_path = _first_existing(base / "data" / "policy-catalog.yaml", base.parent / "data" / "policy-catalog.yaml")
    overrides_path = _first_existing(base / "data" / "overrides.yaml", base.parent / "data" / "overrides.yaml")
    return YamlPolicyStore().load(policy_path), YamlOverridesStore().load(overrides_path)


def _decide(
    tool_slug: str,
    policy: Policy,
    account_label: str | None,
    overrides: Overrides | None,
) -> Decision:
    return decide(tool_slug, policy, account_label=account_label, overrides=overrides)


def _tier_for(tool_slug: str, policy: Policy) -> RiskTier:
    return policy.tools.get(tool_slug, RiskTier.WRITE_REVERSIBLE)


def _toolkit_for(tool_slug: str, policy: Policy, fallback: str) -> str:
    return policy.tool_toolkits.get(tool_slug) or fallback


def _first_existing(*paths: Path) -> Path:
    for path in paths:
        if path.exists():
            return path
    return paths[0]


def _summarize_arguments(arguments: dict[str, Any]) -> str:
    try:
        text = json.dumps(arguments, sort_keys=True, default=str)
    except TypeError:
        text = repr(arguments)
    return text if len(text) <= 500 else text[:497] + "..."


def _before_execute_factory() -> Callable[[Callable[[str, str, ToolExecuteParams], ToolExecuteParams]], Modifier]:
    from composio import before_execute

    return cast(Callable[[Callable[[str, str, ToolExecuteParams], ToolExecuteParams]], Modifier], before_execute)
