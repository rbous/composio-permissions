import os
from pathlib import Path

from composio import Composio

from composio_guardrails import CLIApprover, PolicyDeniedError, guard, load_default_policy


env_path = Path(__file__).with_name(".env")
if env_path.exists():
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


policy, overrides = load_default_policy()
modifiers = [guard(policy, overrides=overrides, approver=CLIApprover(), account_label="personal")]
client = Composio(api_key=os.environ["COMPOSIO_API_KEY"])

common = {
    "user_id": "default",
    "connected_account_id": "ca_JlGFF6-xQo6Q",
    "modifiers": modifiers,
    "dangerously_skip_version_check": True,
}

client.tools.execute("GMAIL_FETCH_EMAILS", {"max_results": 5}, **common)
print("READ:  GMAIL_FETCH_EMAILS executed silently (policy: ALLOW)")

try:
    client.tools.execute(
        "GMAIL_SEND_EMAIL",
        {"recipient_email": "rboussanni@yahoo.fr", "subject": "Guardrails demo", "body": "Hello"},
        **common,
    )
    print("SEND:  GMAIL_SEND_EMAIL executed after approval (policy: ELICIT)")
except PolicyDeniedError as exc:
    print(f"SEND:  blocked — {exc}")

try:
    client.tools.execute("GMAIL_MOVE_TO_TRASH", {"message_id": "demo-message-id"}, **common)
    print("TRASH: executed (unexpected — policy should DENY)")
except PolicyDeniedError as exc:
    print(f"TRASH: blocked without prompting — {exc} (policy: DENY)")
