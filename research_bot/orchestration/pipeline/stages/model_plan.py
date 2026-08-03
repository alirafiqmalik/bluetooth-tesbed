"""MODEL-PLAN: confirm the ModelPlan record (§5.2) this campaign builds against exists and hash it.

Does not attempt to parse the ModelPlan's prose -- that's a human-reviewed document, not a
schema this code should reinterpret. This stage's job is just to make the pointer concrete and
tamper-evident (a hash), ready for Gate 1 review.
"""
from __future__ import annotations

from ..campaign import Campaign, REPO_ROOT, sha256_file
from ..stage_base import Stage, StageResult

MODEL_PLANS_DIR = REPO_ROOT / "research_bot" / "model_plans"


class ModelPlanStage(Stage):
    name = "MODEL-PLAN"

    def run(self, campaign: Campaign) -> StageResult:
        ref = campaign.manifest.get("model_ref")
        if not ref:
            return StageResult(False, None, "manifest has no model_ref")
        path = MODEL_PLANS_DIR / f"{ref}.md"
        if not path.exists():
            return StageResult(False, None, f"model_ref {ref!r} has no file at {path}")

        campaign.write_json(self.name, "snapshot.json", {
            "model_ref": ref,
            "sha256": sha256_file(path),
        })
        return StageResult(True, "GATE1", f"model plan {ref!r} present, ready for Gate 1 review")
