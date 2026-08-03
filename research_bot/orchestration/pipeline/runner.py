"""The deterministic orchestrator (design §11): the state sequence, not stage internals, controls
what runs next. Stages never call each other or decide the next state themselves beyond reporting
one StageResult.

`campaign.state` always names the *pending* stage -- the one that has not run yet. A stage
registered under key X is the one that performs X's work; on success it reports `to_state` as
the name of whatever becomes pending next (typically the following entry in STATE_SEQUENCE, but
GATE1/GATE2 report their approved next state, and FEEDBACK reports "IDLE" to close the loop).
IDLE and FEEDBACK both resolve to a pending stage of RECON-CORPUS, since neither has work of its
own to run.
"""
from __future__ import annotations

from .campaign import Campaign
from .stage_base import StageResult
from .stages import STAGES

STATE_SEQUENCE = [
    "IDLE",
    "RECON-CORPUS",
    "MODEL-PLAN",
    "GATE1",
    "BUILD",
    "VALIDATE",
    "PROVE",
    "CLASSIFY",
    "NOVELTY-PRIOR-ART",
    "GATE2",
    "TEST-GATEWAY",
    "EXECUTE",
    "STORE",
    "FEEDBACK",
]


def pending_stage_name(current: str) -> str:
    """Which stage step() will attempt next, given the campaign is currently at `current`."""
    if current in ("IDLE", "FEEDBACK"):
        return "RECON-CORPUS"
    return current


class PipelineRunner:
    def __init__(self, actor: str = "operator"):
        self.actor = actor

    def step(self, campaign: Campaign) -> StageResult:
        current = campaign.state
        stage = STAGES[pending_stage_name(current)]
        result = stage.run(campaign)

        if result.to_state:
            campaign.transition(result.to_state, self.actor, result.note)
        else:
            campaign.record_halt(current, self.actor, result.note)
        return result

    def run_to(self, campaign: Campaign, target_state: str, max_steps: int = len(STATE_SEQUENCE) + 1) -> StageResult:
        """Step repeatedly until target_state is pending, or a stage halts/fails."""
        result = StageResult(True, campaign.state, "already there")
        for _ in range(max_steps):
            if campaign.state == target_state:
                break
            result = self.step(campaign)
            if not result.ok or result.to_state is None:
                break
        return result
