"""STORE: file this campaign's results as an evidence record (design §12).

Corrections are new records, never edits -- each run writes a new timestamped file rather than
overwriting the previous one.
"""
from __future__ import annotations

import time

from ..campaign import Campaign
from ..stage_base import Stage, StageResult


class StoreStage(Stage):
    name = "STORE"

    def run(self, campaign: Campaign) -> StageResult:
        if not (campaign.dir_for("CLASSIFY") / "classification.json").exists():
            return StageResult(False, None, "no proofs/classification.json -- run CLASSIFY first")

        execution_exists = (campaign.dir_for("EXECUTE") / "execution-record.json").exists()
        record = {
            "campaign_id": campaign.campaign_id,
            "stored_at": time.time(),
            "classification": campaign.read_json("CLASSIFY", "classification.json"),
            "execution": campaign.read_json("EXECUTE", "execution-record.json") if execution_exists else None,
        }
        filename = f"result-{int(record['stored_at'])}.json"
        campaign.write_json(self.name, filename, record)
        return StageResult(True, "FEEDBACK", f"stored {filename}")
