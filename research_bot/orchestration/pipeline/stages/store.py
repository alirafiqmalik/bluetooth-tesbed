"""STORE: file this campaign's results as an evidence record (design §12).

Corrections are new records, never edits -- each run writes a new timestamped file rather than
overwriting the previous one.
"""
from __future__ import annotations

import json
import time

from ..campaign import Campaign
from ..stage_base import Stage, StageResult


class StoreStage(Stage):
    name = "STORE"

    def run(self, campaign: Campaign) -> StageResult:
        classification_path = campaign.dir_for("CLASSIFY") / "classification.json"
        if not classification_path.exists():
            return StageResult(False, None, "no proofs/classification.json -- run CLASSIFY first")

        execution_path = campaign.dir_for("EXECUTE") / "execution-record.json"
        record = {
            "campaign_id": campaign.campaign_id,
            "stored_at": time.time(),
            "classification": json.loads(classification_path.read_text()),
            "execution": json.loads(execution_path.read_text()) if execution_path.exists() else None,
        }
        filename = f"result-{int(record['stored_at'])}.json"
        campaign.write_json(self.name, filename, record)
        return StageResult(True, "FEEDBACK", f"stored {filename}")
