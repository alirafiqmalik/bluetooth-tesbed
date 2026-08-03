"""FEEDBACK: close the loop -- return the campaign to IDLE, ready for its next cycle."""
from __future__ import annotations

from ..campaign import Campaign
from ..stage_base import Stage, StageResult


class FeedbackStage(Stage):
    name = "FEEDBACK"

    def run(self, campaign: Campaign) -> StageResult:
        return StageResult(True, "IDLE", "campaign cycle complete, returned to IDLE")
