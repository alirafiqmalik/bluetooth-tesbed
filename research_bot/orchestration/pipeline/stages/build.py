"""BUILD: resolve and hash the SAPIC+ model files this campaign proves against.

`manifest["model_files"]` is a list of `{"path": <repo-relative>, "role": "protocol"|"lemmas"}`.
This stage's only job is existence + hashing -- generating new model source is a human/reviewer
task (design §5.3's constrained construction path), not something this pipeline does.
"""
from __future__ import annotations

from ..campaign import Campaign, REPO_ROOT, sha256_file
from ..stage_base import Stage, StageResult


class BuildStage(Stage):
    name = "BUILD"

    def run(self, campaign: Campaign) -> StageResult:
        model_files = campaign.manifest.get("model_files", [])
        if not model_files:
            return StageResult(False, None, "manifest has no model_files")

        hashes = []
        for entry in model_files:
            path = REPO_ROOT / entry["path"]
            if not path.exists():
                return StageResult(False, None, f"model file missing: {entry['path']}")
            hashes.append({**entry, "sha256": sha256_file(path)})

        campaign.write_json(self.name, "hashes.json", {"model_files": hashes})
        return StageResult(True, "VALIDATE", f"resolved and hashed {len(hashes)} model file(s)")
