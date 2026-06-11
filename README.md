# composio-guardrails

`composio-guardrails` is a runtime permission policy layer for the official
Composio Python SDK. It plugs into the SDK's `before_execute` modifier slot and
turns a generated tool-risk policy into `ALLOW`, `ELICIT`, or `DENY` decisions.

The Composio hook can rewrite params but does not expose an abort sentinel, so
`DENY` is exception-based: blocked calls raise `PolicyDeniedError`.

## Install

```bash
pip install composio-guardrails
```

## Usage

```python
from composio import Composio
from composio_guardrails import CLIApprover, guard, load_default_policy

policy, overrides = load_default_policy()
modifier = guard(policy, overrides=overrides, approver=CLIApprover(), account_label="personal")

composio = Composio(api_key="...")
result = composio.tools.execute(
    "GMAIL_SEND_EMAIL",
    {"recipient_email": "person@example.com", "body": "hello"},
    user_id="default",
    connected_account_id="ca_...",
    modifiers=[modifier],
)
```

Use `guard_batch(...)` for `COMPOSIO_MULTI_EXECUTE_TOOL`; it filters denied or
refused items out of the batch and records them on `modifier.stripped_items`.
