from __future__ import annotations

from typing import Optional

from ..models import RiskTier, Tool

SignalResult = Optional[tuple[RiskTier, float]]


class HintSignal:
    NAME = "HintSignal"

    HINT_RULES = {
        "readonlyhint": (RiskTier.READ, 0.7),
        "updatehint": (RiskTier.WRITE_REVERSIBLE, 0.7),
        "destructivehint": (RiskTier.DESTRUCTIVE, 0.8),
        "openworldhint": (RiskTier.EXTERNAL_COMMS, 0.35),
    }

    def evaluate(self, tool: Tool) -> SignalResult:
        # Prefer the most confident hint, not the most severe: explicit
        # declarations (readOnlyHint, destructiveHint) must not be masked by
        # the near-universal openWorldHint, or mislabel detection breaks.
        best: tuple[RiskTier, float] | None = None
        for hint in tool.hints:
            match = self.HINT_RULES.get(hint.lower())
            if match and (
                best is None
                or match[1] > best[1]
                or (match[1] == best[1] and _severity(match[0]) > _severity(best[0]))
            ):
                best = match
        return best


def _severity(tier: RiskTier) -> int:
    return list(RiskTier).index(tier)
