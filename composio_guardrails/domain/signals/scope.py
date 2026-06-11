from __future__ import annotations

from typing import Optional

from ..models import RiskTier, Tool

SignalResult = Optional[tuple[RiskTier, float]]


class ScopeSignal:
    NAME = "ScopeSignal"

    SCOPE_RULES: tuple[tuple[str, RiskTier, float], ...] = (
        ("gmail.readonly", RiskTier.READ, 0.85),
        ("readonly", RiskTier.READ, 0.8),
        ("read-only", RiskTier.READ, 0.8),
        ("read_only", RiskTier.READ, 0.8),
        (".read", RiskTier.READ, 0.8),
        (":read", RiskTier.READ, 0.8),
        ("read:", RiskTier.READ, 0.8),
        ("write", RiskTier.WRITE_REVERSIBLE, 0.8),
        (".modify", RiskTier.WRITE_REVERSIBLE, 0.8),
        ("compose", RiskTier.WRITE_REVERSIBLE, 0.75),
        ("insert", RiskTier.WRITE_REVERSIBLE, 0.75),
        ("update", RiskTier.WRITE_REVERSIBLE, 0.75),
        (".send", RiskTier.EXTERNAL_COMMS, 0.9),
        ("send:", RiskTier.EXTERNAL_COMMS, 0.9),
        ("chat:write", RiskTier.EXTERNAL_COMMS, 0.9),
        ("publish", RiskTier.EXTERNAL_COMMS, 0.85),
        ("delete", RiskTier.DESTRUCTIVE, 0.85),
        ("remove", RiskTier.DESTRUCTIVE, 0.85),
        ("purge", RiskTier.DESTRUCTIVE, 0.85),
        ("payment", RiskTier.FINANCIAL_PRIVILEGED, 0.9),
        ("billing", RiskTier.FINANCIAL_PRIVILEGED, 0.9),
        ("charge", RiskTier.FINANCIAL_PRIVILEGED, 0.9),
        ("admin", RiskTier.FINANCIAL_PRIVILEGED, 0.9),
        ("owner", RiskTier.FINANCIAL_PRIVILEGED, 0.9),
        ("manage_billing", RiskTier.FINANCIAL_PRIVILEGED, 0.9),
    )

    def evaluate(self, tool: Tool) -> SignalResult:
        # The catalog lists acceptable scopes as alternatives (any_of), so the
        # least-privileged scope that can run the tool is its risk floor —
        # a read-only alternative means the tool itself only needs to read.
        best: tuple[RiskTier, float] | None = None
        for scope in tool.scopes:
            lowered = scope.lower()
            scope_best: tuple[RiskTier, float] | None = None
            for needle, tier, confidence in self.SCOPE_RULES:
                if needle in lowered:
                    if scope_best is None or _severity(tier) > _severity(scope_best[0]):
                        scope_best = (tier, confidence)
            if scope_best is not None and (
                best is None or _severity(scope_best[0]) < _severity(best[0])
            ):
                best = scope_best
        return best


def _severity(tier: RiskTier) -> int:
    return list(RiskTier).index(tier)
