from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

import pytest

from composio_guardrails.domain.models import Action, Overrides, Policy, RiskTier


def _load_real_modifiers():
    path = Path("/tmp/composio_sdk/src/composio/core/models/_modifiers.py")
    spec = importlib.util.spec_from_file_location("_composio_real_modifiers", path)
    if spec is None or spec.loader is None:
        pytest.skip("local Composio SDK source is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def real_modifier_api(monkeypatch):
    modifiers = _load_real_modifiers()
    composio_module = types.ModuleType("composio")
    composio_module.before_execute = modifiers.before_execute
    monkeypatch.setitem(sys.modules, "composio", composio_module)
    return modifiers


class RecordingApprover:
    def __init__(self, answer: bool) -> None:
        self.answer = answer
        self.requests = []

    def approve(self, request):
        self.requests.append(request)
        return self.answer


def policy() -> Policy:
    return Policy(
        defaults={
            RiskTier.READ: Action.ALLOW,
            RiskTier.WRITE_REVERSIBLE: Action.ELICIT,
            RiskTier.EXTERNAL_COMMS: Action.ELICIT,
            RiskTier.DESTRUCTIVE: Action.DENY,
            RiskTier.FINANCIAL_PRIVILEGED: Action.ELICIT,
        },
        tools={
            "READ_TOOL": RiskTier.READ,
            "SEND_TOOL": RiskTier.EXTERNAL_COMMS,
            "DELETE_TOOL": RiskTier.DESTRUCTIVE,
            "WRITE_TOOL": RiskTier.WRITE_REVERSIBLE,
        },
        tool_toolkits={
            "READ_TOOL": "gmail",
            "SEND_TOOL": "gmail",
            "DELETE_TOOL": "gmail",
            "WRITE_TOOL": "gmail",
        },
    )


def apply(modifiers, modifier, tool, args):
    return modifiers.apply_modifier_by_type(
        modifiers=[modifier],
        toolkit="gmail",
        tool=tool,
        type="before_execute",
        request={"arguments": args},
    )


def test_guard_allows_pass_through(real_modifier_api):
    from composio_guardrails import guard

    params = {"x": 1}
    assert apply(real_modifier_api, guard(policy()), "READ_TOOL", params)["arguments"] == params


def test_guard_denies_with_error(real_modifier_api):
    from composio_guardrails import PolicyDeniedError, guard

    with pytest.raises(PolicyDeniedError) as exc:
        apply(real_modifier_api, guard(policy()), "DELETE_TOOL", {})
    assert exc.value.tool_slug == "DELETE_TOOL"
    assert exc.value.tier == RiskTier.DESTRUCTIVE


def test_guard_elicit_approver_accepts(real_modifier_api):
    from composio_guardrails import guard

    approver = RecordingApprover(True)
    params = {"to": "a@example.com"}
    result = apply(real_modifier_api, guard(policy(), approver=approver), "SEND_TOOL", params)
    assert result["arguments"] == params
    assert [request.tool_slug for request in approver.requests] == ["SEND_TOOL"]


def test_guard_elicit_approver_refuses(real_modifier_api):
    from composio_guardrails import PolicyDeniedError, guard

    approver = RecordingApprover(False)
    with pytest.raises(PolicyDeniedError):
        apply(real_modifier_api, guard(policy(), approver=approver), "SEND_TOOL", {})


def test_batch_filters_denied_and_preserves_order(real_modifier_api):
    from composio_guardrails import guard_batch

    modifier = guard_batch(policy(), approver=RecordingApprover(False))
    params = {
        "arguments": {
            "tools": [
                {"tool_slug": "READ_TOOL", "arguments": {"n": 1}},
                {"tool_slug": "DELETE_TOOL", "arguments": {"n": 2}},
                {"tool_slug": "WRITE_TOOL", "arguments": {"n": 3}},
                {"tool_slug": "READ_TOOL", "arguments": {"n": 4}},
            ]
        }
    }

    result = real_modifier_api.apply_modifier_by_type(
        modifiers=[modifier],
        toolkit="composio",
        tool="COMPOSIO_MULTI_EXECUTE_TOOL",
        type="before_execute",
        request=params,
    )

    assert [item["arguments"]["n"] for item in result["arguments"]["tools"]] == [1, 4]
    assert [item.tool_slug for item in modifier.stripped_items] == ["DELETE_TOOL", "WRITE_TOOL"]


def test_batch_elicit_accept_keeps_item(real_modifier_api):
    from composio_guardrails import guard_batch

    modifier = guard_batch(policy(), approver=RecordingApprover(True))
    params = {"arguments": {"tools": [{"tool_slug": "WRITE_TOOL", "arguments": {"n": 1}}]}}

    result = real_modifier_api.apply_modifier_by_type(
        modifiers=[modifier],
        toolkit="composio",
        tool="COMPOSIO_MULTI_EXECUTE_TOOL",
        type="before_execute",
        request=params,
    )

    assert result["arguments"]["tools"] == params["arguments"]["tools"]
    assert modifier.stripped_items == []


def test_batch_all_denied_raises(real_modifier_api):
    from composio_guardrails import PolicyDeniedError, guard_batch

    modifier = guard_batch(policy())
    params = {"arguments": {"tools": [{"tool_slug": "DELETE_TOOL", "arguments": {}}]}}

    with pytest.raises(PolicyDeniedError):
        real_modifier_api.apply_modifier_by_type(
            modifiers=[modifier],
            toolkit="composio",
            tool="COMPOSIO_MULTI_EXECUTE_TOOL",
            type="before_execute",
            request=params,
        )


def test_batch_non_batch_slug_untouched(real_modifier_api):
    from composio_guardrails import guard_batch

    params = {"arguments": {"tools": [{"tool_slug": "DELETE_TOOL", "arguments": {}}]}}
    result = real_modifier_api.apply_modifier_by_type(
        modifiers=[guard_batch(policy())],
        toolkit="gmail",
        tool="READ_TOOL",
        type="before_execute",
        request=params,
    )
    assert result is params


def test_real_sdk_compatibility_when_dependencies_available():
    try:
        from composio import before_execute
        from composio.core.models._modifiers import apply_modifier_by_type
    except ModuleNotFoundError as exc:
        pytest.skip(f"Composio SDK dependency unavailable offline: {exc.name}")

    modifier = before_execute(lambda tool, toolkit, params: params)
    params = {"arguments": {"x": 1}}
    assert apply_modifier_by_type(
        modifiers=[modifier],
        toolkit="gmail",
        tool="READ_TOOL",
        type="before_execute",
        request=params,
    ) is params


def test_load_default_policy_loads_bundled_files():
    from composio_guardrails import load_default_policy

    loaded_policy, loaded_overrides = load_default_policy()
    assert loaded_policy.tools
    assert isinstance(loaded_overrides, Overrides)
