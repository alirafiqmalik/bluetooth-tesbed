"""Gate 1 and Gate 2 (design §10): human checkpoints, not automatable stages.

Single-operator mode (research_bot/docs/CONTEXT.md) means the same person approves both gates --
the two-gate *structure* still forces a deliberate pause point before model construction and
before any live device interaction. A gate stage never advances the state machine on its own;
it only checks a manifest flag an operator sets by hand (see cli.py's `gate` subcommand).
"""
from __future__ import annotations

from ..campaign import Campaign
from ..stage_base import Stage, StageResult


class GateStage(Stage):
    def __init__(self, gate_key: str, name: str, next_state: str):
        self.gate_key = gate_key
        self.name = name
        self.next_state = next_state

    def run(self, campaign: Campaign) -> StageResult:
        if not campaign.gate_approved(self.gate_key):
            return StageResult(
                True, None,
                f"blocked: {self.gate_key} not approved -- run "
                f"`pipeline.cli gate {campaign.campaign_id} {self.gate_key} approve` first",
            )
        approver = campaign.manifest["gates"][self.gate_key].get("approver", "unknown")
        return StageResult(True, self.next_state, f"{self.gate_key} approved by {approver}")
