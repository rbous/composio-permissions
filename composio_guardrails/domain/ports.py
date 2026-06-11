from __future__ import annotations

from pathlib import Path
from typing import Iterable, Optional, Protocol

from .models import (
    AdjudicationResult,
    Classification,
    ExecutionResult,
    Policy,
    RawTool,
    Tool,
)


class CatalogSource(Protocol):
    def fetch(self) -> Iterable[RawTool]:
        ...


class Classifier(Protocol):
    def classify(self, tool: Tool) -> Classification:
        ...


class Adjudicator(Protocol):
    def adjudicate(
        self, tool: Tool, rule_result: Classification
    ) -> Optional[AdjudicationResult]:
        ...


class ToolExecutor(Protocol):
    def execute(self, slug: str, arguments: dict) -> ExecutionResult:
        ...


class PolicyStore(Protocol):
    def save(self, policy: Policy, path: str | Path) -> None:
        ...

    def load(self, path: str | Path) -> Policy:
        ...
