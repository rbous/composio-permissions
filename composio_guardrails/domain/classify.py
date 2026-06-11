from __future__ import annotations

from dataclasses import dataclass

from .models import Classification, RiskTier, Tool
from .ports import Adjudicator
from .signals import HintSignal, ScopeSignal, VerbSignal


@dataclass(frozen=True)
class FiredSignal:
    name: str
    tier: RiskTier
    confidence: float


class CompositeClassifier:
    # ADR-0004: low-confidence signals are recorded as evidence but may not
    # decide the tier on their own (over-triggering mitigation).
    MIN_DECISIVE_CONFIDENCE = 0.5

    def __init__(
        self, signals: list[object] | None = None, adjudicator: Adjudicator | None = None
    ) -> None:
        self.signals = signals or [VerbSignal(), ScopeSignal(), HintSignal()]
        self.adjudicator = adjudicator

    def classify(self, tool: Tool) -> Classification:
        rule_result, decisive = self._classify_rules(tool)
        if self.adjudicator is None or not self._should_adjudicate_decisive(decisive):
            return rule_result
        try:
            adjudication = self.adjudicator.adjudicate(tool, rule_result)
        except Exception:
            return rule_result
        if adjudication is None:
            return rule_result
        return Classification(
            tool_slug=rule_result.tool_slug,
            tier=adjudication.tier,
            confidence=adjudication.confidence,
            signals_used=[*rule_result.signals_used, "LLMAdjudicator"],
            rationale=(
                f"{rule_result.rationale} LLM adjudicated: {adjudication.rationale}"
            ),
            mislabel_flag=rule_result.mislabel_flag,
            toolkit=rule_result.toolkit,
        )

    def needs_adjudication(self, tool: Tool) -> bool:
        _, decisive = self._classify_rules(tool)
        return self._should_adjudicate_decisive(decisive)

    def _classify_rules(self, tool: Tool) -> tuple[Classification, list[FiredSignal]]:
        fired: list[FiredSignal] = []
        for signal in self.signals:
            result = signal.evaluate(tool)
            if result is not None:
                tier, confidence = result
                fired.append(FiredSignal(signal.NAME, tier, confidence))

        decisive = [
            item for item in fired if item.confidence >= self.MIN_DECISIVE_CONFIDENCE
        ]
        if not decisive:
            # Fail-safe (ADR-0004): with no decisive evidence, assume side
            # effects so the policy elicits rather than silently allowing.
            weak = ", ".join(f"{item.name}({item.confidence:.2f})" for item in fired)
            return Classification(
                tool_slug=tool.slug,
                tier=RiskTier.WRITE_REVERSIBLE,
                confidence=0.2,
                signals_used=[item.name for item in fired],
                rationale=(
                    "No decisive signal"
                    + (f" (weak: {weak})" if fired else "")
                    + "; assumed WRITE_REVERSIBLE (fail-safe)."
                ),
                mislabel_flag=False,
                toolkit=tool.toolkit,
            ), decisive

        winner = max(decisive, key=lambda item: _severity(item.tier))
        mislabel_flag = any(
            item.name == "HintSignal" and item.tier == RiskTier.READ for item in fired
        ) and any(_severity(item.tier) >= _severity(RiskTier.WRITE_REVERSIBLE) for item in fired)
        signal_bits = [
            f"{item.name}={item.tier.value}({item.confidence:.2f})" for item in fired
        ]
        return Classification(
            tool_slug=tool.slug,
            tier=winner.tier,
            confidence=winner.confidence,
            signals_used=[item.name for item in fired],
            rationale=(
                f"Severity-max selected {winner.tier.value} from "
                + ", ".join(signal_bits)
                + "."
            ),
            mislabel_flag=mislabel_flag,
            toolkit=tool.toolkit,
        ), decisive

    def _should_adjudicate_decisive(self, decisive: list[FiredSignal]) -> bool:
        if not decisive:
            return True
        return len({item.tier for item in decisive}) >= 2


def _severity(tier: RiskTier) -> int:
    return list(RiskTier).index(tier)
