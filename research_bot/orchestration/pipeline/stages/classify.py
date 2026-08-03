"""CLASSIFY: assign each lemma an evidence label (design §6.3) from its proof verdict + lab status.

Reads PROVE's verdicts.json and research_bot/gateway/lemma-lab-status.json (the structured form
of capability-mapping.md's table). No lemma gets past E2 here -- E3 needs an independent
cross-check (a second backend or reviewer), E4+ needs an actual lab run, neither of which this
stage performs.
"""
from __future__ import annotations

import json

from ..campaign import Campaign, REPO_ROOT
from ..stage_base import Stage, StageResult

LAB_STATUS_PATH = REPO_ROOT / "research_bot" / "gateway" / "lemma-lab-status.json"


def evidence_label(verified: bool, lab_status: str) -> tuple[str, str]:
    """Returns (evidence_label, result_label) per design §6.3's two vocabularies. PROVE hard-fails
    (never reaches CLASSIFY) on a timeout, so an unverified lemma seen here is always a genuine
    completed result, never `inconclusive` (design §13 reserves that label for timeouts)."""
    if not verified:
        return "E1", "no-violation-found-in-model"
    if lab_status == "formal-only":
        return "E2", "formal-candidate"
    if lab_status == "not-lab-observable":
        return "E2", "model-or-encoding-artifact"
    return "E2", "formal-candidate"  # formal-action-mapped, but no lab run performed by this stage


class ClassifyStage(Stage):
    name = "CLASSIFY"

    def run(self, campaign: Campaign) -> StageResult:
        verdicts_path = campaign.dir_for("PROVE") / "verdicts.json"
        if not verdicts_path.exists():
            return StageResult(False, None, "no proofs/verdicts.json -- run PROVE first")
        verdicts = json.loads(verdicts_path.read_text())
        lab_map = json.loads(LAB_STATUS_PATH.read_text())["lemmas"]

        classified = []
        for lemma in verdicts["lemmas"]:
            mapping = lab_map.get(lemma["lemma"])
            lab_status = mapping["lab_status"] if mapping else None
            label, result = evidence_label(lemma["verified"], lab_status)
            classified.append({
                "lemma": lemma["lemma"],
                "verified": lemma["verified"],
                "lab_status": lab_status,
                "harness_ready": mapping["harness_ready"] if mapping else None,
                "evidence_label": label,
                "result_label": result,
            })

        campaign.write_json(self.name, "classification.json", {"lemmas": classified})
        return StageResult(True, "NOVELTY-PRIOR-ART", f"classified {len(classified)} lemma(s)")
