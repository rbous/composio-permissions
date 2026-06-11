from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class RawTool(BaseModel):
    data: dict


class Tool(BaseModel):
    slug: str
    toolkit: str
    verb: str
    scopes: list[str] = Field(default_factory=list)
    hints: list[str] = Field(default_factory=list)
    description: str = ""
    no_auth: bool = False


class RiskTier(str, Enum):
    READ = "READ"
    WRITE_REVERSIBLE = "WRITE_REVERSIBLE"
    EXTERNAL_COMMS = "EXTERNAL_COMMS"
    DESTRUCTIVE = "DESTRUCTIVE"
    FINANCIAL_PRIVILEGED = "FINANCIAL_PRIVILEGED"


class Action(str, Enum):
    ALLOW = "ALLOW"
    ELICIT = "ELICIT"
    DENY = "DENY"


class Classification(BaseModel):
    tool_slug: str
    tier: RiskTier
    confidence: float
    signals_used: list[str]
    rationale: str
    mislabel_flag: bool = False
    toolkit: str = ""


class AdjudicationResult(BaseModel):
    tier: RiskTier
    confidence: float
    rationale: str


class Policy(BaseModel):
    model_config = ConfigDict(use_enum_values=False)

    defaults: dict[RiskTier, Action]
    account_overrides: dict[str, dict[RiskTier, Action]] = Field(default_factory=dict)
    tools: dict[str, RiskTier] = Field(default_factory=dict)
    tool_toolkits: dict[str, str] = Field(default_factory=dict)


class ToolkitRule(BaseModel):
    """User rule for one toolkit: per-tier actions, or `default` for all tiers."""

    default: Action | None = None
    tiers: dict[RiskTier, Action] = Field(default_factory=dict)

    def action_for(self, tier: RiskTier) -> Action | None:
        return self.tiers.get(tier, self.default)


class AccountRules(BaseModel):
    tiers: dict[RiskTier, Action] = Field(default_factory=dict)
    toolkits: dict[str, ToolkitRule] = Field(default_factory=dict)


class Overrides(BaseModel):
    """User-owned policy layer, merged over the generated policy at decision
    time. Survives policy regeneration because it lives in its own file."""

    accounts: dict[str, AccountRules] = Field(default_factory=dict)
    toolkits: dict[str, ToolkitRule] = Field(default_factory=dict)
    tools: dict[str, Action] = Field(default_factory=dict)


class Decision(BaseModel):
    action: Action
    reason: str


class ExecutionResult(BaseModel):
    successful: bool
    summary: str
