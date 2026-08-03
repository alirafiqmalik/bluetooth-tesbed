"""RECON-CORPUS: snapshot the corpus records this campaign is evaluated against.

Loads each `corpus_refs` entry from research_bot/corpus/, checks the required §4.3 fields are
present, and hashes the source file. The hash is what lets a later campaign detect "the corpus
entry changed since this campaign ran" (per campaigns/campaign-000-baseline's own POINTER.md
rationale) without duplicating the record's content into the snapshot.
"""
from __future__ import annotations

import json

from ..campaign import Campaign, REPO_ROOT, sha256_file
from ..stage_base import Stage, StageResult

REQUIRED_FIELDS = (
    "attack_id",
    "protocol_area",
    "root_cause_class",
    "formalizability",
    "security_properties",
    "validation_status",
)
CORPUS_DIR = REPO_ROOT / "research_bot" / "corpus"


class ReconCorpusStage(Stage):
    name = "RECON-CORPUS"

    def run(self, campaign: Campaign) -> StageResult:
        refs = campaign.manifest.get("corpus_refs", [])
        snapshot = []
        missing_fields = {}
        for ref in refs:
            path = CORPUS_DIR / f"{ref}.json"
            if not path.exists():
                return StageResult(False, None, f"corpus ref {ref!r} has no file at {path}")
            record = json.loads(path.read_text())
            absent = [f for f in REQUIRED_FIELDS if f not in record]
            if absent:
                missing_fields[ref] = absent
            snapshot.append({"attack_id": ref, "sha256": sha256_file(path)})

        if missing_fields:
            return StageResult(
                False, None,
                f"corpus records missing required §4.3 fields: {missing_fields}",
            )

        campaign.write_json(self.name, "snapshot.json", {"corpus_refs": snapshot})
        return StageResult(True, "MODEL-PLAN", f"snapshotted {len(snapshot)} corpus record(s)")
