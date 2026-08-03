"""The contract every pipeline stage implements (research_bot/orchestration/state-machine-v1.md)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .campaign import Campaign


@dataclass
class StageResult:
    ok: bool
    to_state: Optional[str]  # None means "halted here" -- a gate not yet approved, or a hard failure
    note: str
    data: dict = field(default_factory=dict)


class Stage:
    name: str = ""

    def run(self, campaign: Campaign) -> StageResult:
        raise NotImplementedError
