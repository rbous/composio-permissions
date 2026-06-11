# Where Composio's Runtime Permissions Actually Live — and Where They Can't Reach

*An evidence-based teardown of Composio's tool-execution safety layer, June 2026.
Companion artifact: `composio_guardrails`, a policy layer for the one plane that ships
without one (see README).*

## Thesis

Composio's runtime permission enforcement ("Enhanced Control") is real and works — but it
exists in exactly one plane: **MCP tool-router endpoints with a human on the other end of
an elicitation channel**. The other consumption plane — **headless agents using the SDK**,
including the SDK's new programmatic tool-router sessions — has an officially designed
extension slot for policy (`before_execute`) but ships **no rules, no deny semantics, and
no approval machinery**. Composio's Enterprise marketing claims to cover this gap;
as of June 2026 those claims have no corresponding shipped, documented API. And Composio's
own May 2026 security incident — an attack that traveled *through* agentic tooling — was
remediated entirely at the credential layer, not the tool-execution layer this gap leaves
open.

This document maps the enforcement landscape with evidence, separates shipped from
marketed, and states precisely what is and is not missing.

## 1. The enforcement map

An agent can reach Composio's ~43k tools three ways. The safety switch differs per plane:

| Plane | How execution happens | Runtime gate today |
|---|---|---|
| **MCP, chat assistant** | Tool-router endpoint (`…/tool_router/trs_<id>/mcp`) | ✅ **Enhanced Control** — per-connected-account policy (`default` / `ask_always` / `allow_always` per tool, grouped Read/Write/Destructive) fires an approval popup over MCP elicitation: Allow once / Allow for session / Deny. Verified live. |
| **MCP, workbench** | Agent-written Python in a sandbox (`COMPOSIO_REMOTE_WORKBENCH`) | ✅ Static analysis of the agent's code produces a consent card ("The agent wants to run code that will: • Send Slack messages → Allow all / Deny"). Verified live (vendor demo). |
| **SDK, direct** | `composio.tools.execute(slug, …)` | ❌ **Nothing.** Executes immediately. The `before_execute` modifier slot exists, empty. |
| **SDK, tool-router session** | `ToolRouterSession` routing meta-tools incl. `COMPOSIO_MULTI_EXECUTE_TOOL` batches | ❌ **Nothing.** Same empty modifier slot — and no elicitation channel can exist here: there is no human endpoint to elicit to. |

Two structural observations fall out of this table:

1. **Enhanced Control is bound to the elicitation channel, not to execution.** Enforcement
   happens where a human can answer a popup. Where no human sits — every headless,
   scheduled, or pipeline-embedded agent — the permission system does not merely lack
   configuration; it has *no mechanism*.
2. **The permission configuration plane is not the execution plane.** Enhanced Control
   policy is stored via dashboard tRPC endpoints
   (`consumer.updateConnectedAccountPermissions` on `dashboard.composio.dev`,
   session-cookie auth) — separate from the backend execution API
   (`backend.composio.dev`, `x-api-key` auth). There is no public API to read or apply
   those permission policies from the SDK plane. A developer cannot even *reuse* the
   policy they configured on the dashboard to gate their own SDK calls.

## 2. Evidence

### 2.1 Enhanced Control is real (and an earlier counter-claim was wrong)

A prior investigation in this project concluded Enhanced Control failed to enforce on
meta-tool/bulk paths. **That conclusion was an artifact of testing against the generic
`connect.composio.dev/mcp` endpoint**, which carries no permission context. On provisioned
tool-router endpoints (`…/tool_router/trs_<id>/mcp`, as used in Composio's own NYC Tech
Week demo with paired `composio-default` / `composio-with-permissions` routers),
elicitation prompts fire as designed. We state this plainly because the rest of this
document's credibility depends on it: the MCP plane is **covered**, and we did not build
anything there.

The stored policy schema (captured live from the dashboard plane):

```json
{ "connectedAccountId": "ca_…",
  "enhancedControlPermissions": {
    "toolkitSlug": "gmail",
    "permissionConfigVersion": "consumer-enhanced-control-2026-04-25",
    "groups": { "read": "ask_always", "write": "ask_always", "destructive": "ask_always" },
    "tools": [ { "toolSlug": "GMAIL_SEND_EMAIL", "riskGroup": "write", "state": "ask_always" } ] } }
```

The Read/Write/Destructive groups are auto-derived from the MCP behavior hints
(`readOnlyHint` / `updateHint` / `destructiveHint` …) that the catalog API
(`GET backend.composio.dev/api/v3.1/tools`) exposes per tool. There is no explicit risk
field beyond these hints.

### 2.2 The SDK plane has a slot but no gate (verified in SDK source, `composio` 0.13.1)

From `composio/core/models/_modifiers.py`:

- The `before_execute` hook signature is
  `(tool: str, toolkit: str, params: ToolExecuteParams) -> ToolExecuteParams`. It can
  **only rewrite parameters**. There is no abort sentinel and no documented deny path.
- The contrast is instructive: the *file-upload* hook (`before_file_upload`) **does** have
  an abort contract — `return False` raises `FileUploadAbortedError`. The general
  execution hook was not given the same affordance.
- The modifier chain (`apply_modifier_by_type`, called from `tools.py`) runs with no
  `try/except`, so an exception raised inside a hook *does* abort execution — as an
  undesigned escape hatch, not a structured denial.
- A full-text scan of the SDK finds **zero** approval, elicitation, suspend/resume, or
  permission machinery. Enhanced Control does not exist in the SDK at any layer.

The newer tool-router session model (`core/models/tool_router_session.py`) makes the gap
sharper. `_create_routing_execute_fn` applies `before_execute` modifiers to
`COMPOSIO_MULTI_EXECUTE_TOOL` calls with the **entire batch** visible to the hook
(`params["arguments"]["tools"]` = list of `{tool_slug, arguments}` items). The SDK thus
hands a policy hook exactly the visibility needed for itemized batch gating — approve the
read, strip the delete — and then ships nothing that uses it.

Composio's own docs are candid here: for direct execution you should "implement your own
logic around the SDK calls." The slot is the product; the rules are your problem — across
a 43,000-tool catalog.

### 2.3 Enterprise governance: marketed, not shipped

The [enterprise page](https://composio.dev/enterprise) advertises "human-in-the-loop
review policies," "configurable permission boundaries across your organization," and
"complete audit trails for every tool call." As of June 2026:

- None of these link to documentation or an API reference; all CTAs route to "Book a
  Demo."
- The public docs contain no suspend/resume or approval-workflow API.
- The SDK (per §2.2) contains no client-side counterpart.

A governance marketing piece on their site goes as far as mocking "build it with
webhooks" as a vendor red flag — while the only self-service path Composio actually
ships for headless governance is "implement your own logic." We don't conclude the
Enterprise features don't exist in any form (they may exist as managed/bespoke
deployments); we conclude they are **not a shipped, self-service capability**, which is
the standard that matters when assessing whether the SDK-plane gap is real.

### 2.4 The May 2026 incident, read through this lens

Composio's [postmortem](https://composio.dev/blog/composio-may-2026-security-incident) of
its May 2026 breach describes an attacker who "probed our systems extensively …
until they gained a foothold in an internal agentic tool," then escalated "through
automated remediation systems and registered malicious tool definitions to achieve
arbitrary code execution." Impact included ~5,000 GitHub tokens and 5,241 cached API keys.

Every announced remediation is credential-plane: mandatory key rotation, IP allowlisting,
scoped API keys, token redaction, self-custodied KMS. These are good and necessary. But
the attack path itself — *agentic tools executing actions no policy evaluated* — is the
execution-plane gap this document describes, and it is the layer the remediations do not
touch. An internal agent with a `before_execute` policy gate evaluating risk tiers is
precisely the control that constrains "automated remediation systems" from being an
escalation chain. The incident doesn't prove our artifact would have stopped it; it proves
the threat model is not hypothetical, including inside Composio itself.

## 3. The gap, precisely stated

> **Headless agents executing through the Composio SDK — directly or via tool-router
> sessions — have no runtime permission enforcement, no way to reuse dashboard-configured
> Enhanced Control policy, and no structured deny semantics. The official extension point
> (`before_execute`) provides the mechanism but no policy: which of 43,000 tools are
> dangerous is left as an exercise for every customer independently.**

What this is *not*: it is not "Composio has no permissions" (false — the MCP plane is
covered), not "bulk execution is ungated" (false — workbench code is statically analyzed
and Enhanced Control fires on tool-router MCC paths), and not "their risk grouping is
bad" (their hint-derived 3-group model is reasonable).

## 4. What we built — and why it's not redundant

`composio_guardrails` (this repo) fills the slot Composio designed:

- A **risk classifier** over the full catalog (5 tiers: READ / WRITE_REVERSIBLE /
  EXTERNAL_COMMS / DESTRUCTIVE / FINANCIAL_PRIVILEGED) built from verb, scope, and
  MCP-hint signals, with a generated policy for the whole catalog and layered overrides
  (per-tool pin > account+toolkit > account+tier > toolkit > generated).
- A **pure decision engine**: `decide(tool_slug, …) → ALLOW | ELICIT | DENY`.
- **`guard()`** — a `before_execute` modifier giving the SDK the deny semantics it lacks:
  ALLOW passes through, DENY raises a structured `PolicyDeniedError`, ELICIT consults a
  pluggable approver (interactive CLI, callback, or auto-deny when headless — making the
  no-human case an explicit policy outcome instead of an impossibility).
- **`guard_batch()`** — itemized partial approval for `COMPOSIO_MULTI_EXECUTE_TOOL`
  batches in SDK tool-router sessions: approve the read, strip the send, report what was
  blocked. This is capability that does not exist anywhere in the headless plane, and on
  the MCP plane batch approval has only been observed as coarse ("Allow all / Deny").

Integration is ~10 lines (see README). Everything rides Composio's official extension
point; nothing patches, proxies, or forks their stack.

## 5. What we deliberately did not build

Intellectual honesty section. Earlier iterations of this project built things that
Composio's shipped product made redundant, and we discarded them:

- **An MCP proxy decomposing `MULTI_EXECUTE` batches** — working (it gated a real email
  send), but Enhanced Control on tool-router endpoints already covers the MCP plane.
  Discarded.
- **Workbench code gating** — Composio already AST-analyzes workbench Python and shows a
  consent card. Not built.
- **"Better risk grouping" as a product** — their hint-derived groups are adequate; a
  5-tier classifier alone is an increment, not a gap. It survives here only as the engine
  *inside* the SDK-plane gate, where no grouping of any kind ships.

## 6. Open questions we'd verify next

1. Whether MCP-plane batch approval is itemized or coarse on current tool routers (needs a
   provisioned `trs_…` endpoint and a mixed read/send/delete batch; only observed coarse
   "Allow all / Deny" so far).
2. Whether Enterprise HITL exists as a private API that could subsume this layer — the
   public surface says no, but "book a demo" hides information by design.
3. Whether the dashboard permission plane (`consumer.*PermissionsConfig` tRPC) will be
   exposed publicly; if it ever is, `guard()` should *consume* that policy rather than
   carry its own, and this library becomes a thin adapter — which would be a good outcome.

## Sources

- Executing Tools (no built-in SDK gate): https://docs.composio.dev/docs/tools-direct/executing-tools
- Before Execution Modifiers: https://docs.composio.dev/docs/tools/modify/modifying-tool-inputs
- `composio` 0.13.1 source: `core/models/_modifiers.py`, `core/models/tools.py`, `core/models/tool_router_session.py`
- Enterprise page (governance claims): https://composio.dev/enterprise
- AI Agent Governance Guide: https://composio.dev/content/ai-agent-management-governance-guide
- May 2026 incident postmortem: https://composio.dev/blog/composio-may-2026-security-incident
- Tool Router docs: https://docs.composio.dev/docs/tool-router/quick-start
- "#NYTechWeek | Agents & APIs Demo Night" (Composio) — Enhanced Control demo
