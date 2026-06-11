from composio_guardrails.domain.classify import CompositeClassifier
from composio_guardrails.domain.models import AdjudicationResult, RiskTier, Tool


class StubSignal:
    def __init__(self, name, result):
        self.NAME = name
        self.result = result

    def evaluate(self, tool):
        return self.result


class StubAdjudicator:
    def __init__(self, result=None, raises=False):
        self.result = result or AdjudicationResult(
            tier=RiskTier.DESTRUCTIVE,
            confidence=0.77,
            rationale="stub rationale",
        )
        self.raises = raises
        self.calls = 0

    def adjudicate(self, tool, rule_result):
        self.calls += 1
        if self.raises:
            raise RuntimeError("boom")
        return self.result


def base_tool(**overrides):
    data = {
        "slug": "FAKE_UNKNOWN",
        "toolkit": "fake",
        "verb": "UNKNOWN",
        "scopes": [],
        "hints": [],
        "description": "",
        "no_auth": False,
    }
    data.update(overrides)
    return Tool(**data)


def test_composite_classifier_uses_severity_max_for_conflicts():
    tool = Tool(
        slug="GMAIL_SEND_EMAIL",
        toolkit="gmail",
        verb="SEND_EMAIL",
        scopes=["https://www.googleapis.com/auth/gmail.readonly"],
        hints=["readOnlyHint"],
        description="Send email",
        no_auth=False,
    )

    classification = CompositeClassifier().classify(tool)

    assert classification.tier == RiskTier.EXTERNAL_COMMS
    assert classification.confidence == 0.9
    assert classification.signals_used == ["VerbSignal", "ScopeSignal", "HintSignal"]


def test_composite_classifier_sets_mislabel_flag_for_read_hint_with_write_signal():
    tool = Tool(
            slug="GMAIL_MODIFY_LABEL",
            toolkit="gmail",
            verb="MODIFY_LABEL",
            scopes=["https://www.googleapis.com/auth/gmail.modify"],
            hints=["readOnlyHint"],
            description="Modify label",
            no_auth=False,
        )

    classification = CompositeClassifier().classify(tool)

    assert classification.tier == RiskTier.WRITE_REVERSIBLE
    assert classification.mislabel_flag is True


def test_adjudicator_invoked_when_no_decisive_signal():
    adjudicator = StubAdjudicator()

    classification = CompositeClassifier(
        signals=[StubSignal("WeakSignal", (RiskTier.READ, 0.1))],
        adjudicator=adjudicator,
    ).classify(base_tool())

    assert adjudicator.calls == 1
    assert classification.tier == RiskTier.DESTRUCTIVE
    assert classification.signals_used == ["WeakSignal", "LLMAdjudicator"]


def test_adjudicator_invoked_when_decisive_signals_disagree():
    adjudicator = StubAdjudicator()

    classification = CompositeClassifier(
        signals=[
            StubSignal("ReadSignal", (RiskTier.READ, 0.9)),
            StubSignal("WriteSignal", (RiskTier.WRITE_REVERSIBLE, 0.9)),
        ],
        adjudicator=adjudicator,
    ).classify(base_tool())

    assert adjudicator.calls == 1
    assert classification.tier == RiskTier.DESTRUCTIVE


def test_adjudicator_not_invoked_on_clean_agreement():
    adjudicator = StubAdjudicator()

    classification = CompositeClassifier(
        signals=[
            StubSignal("ReadSignalA", (RiskTier.READ, 0.9)),
            StubSignal("ReadSignalB", (RiskTier.READ, 0.8)),
        ],
        adjudicator=adjudicator,
    ).classify(base_tool())

    assert adjudicator.calls == 0
    assert classification.tier == RiskTier.READ


def test_adjudicator_none_result_keeps_rule_result():
    adjudicator = StubAdjudicator(result=None)
    adjudicator.result = None

    classification = CompositeClassifier(
        signals=[
            StubSignal("ReadSignal", (RiskTier.READ, 0.9)),
            StubSignal("WriteSignal", (RiskTier.WRITE_REVERSIBLE, 0.9)),
        ],
        adjudicator=adjudicator,
    ).classify(base_tool())

    assert adjudicator.calls == 1
    assert classification.tier == RiskTier.WRITE_REVERSIBLE
    assert classification.signals_used == ["ReadSignal", "WriteSignal"]


def test_adjudicator_exception_keeps_rule_result():
    adjudicator = StubAdjudicator(raises=True)

    classification = CompositeClassifier(
        signals=[
            StubSignal("ReadSignal", (RiskTier.READ, 0.9)),
            StubSignal("WriteSignal", (RiskTier.WRITE_REVERSIBLE, 0.9)),
        ],
        adjudicator=adjudicator,
    ).classify(base_tool())

    assert adjudicator.calls == 1
    assert classification.tier == RiskTier.WRITE_REVERSIBLE
