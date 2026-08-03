"""VALIDATE: parse/type-check every model file with tamarin-prover --parse-only.

Step 1-2 of the mandatory validation sequence (design §6.2). A parse failure is a real defect
in the model source, not a gate to wait on -- this stage hard-fails (ok=False) rather than
blocking for approval, since there is nothing for a human gate to approve until the source
parses cleanly.
"""
from __future__ import annotations

import subprocess

from ..campaign import Campaign, REPO_ROOT
from ..stage_base import Stage, StageResult

TAMARIN_TIMEOUT_S = 120


class ValidateStage(Stage):
    name = "VALIDATE"

    def run(self, campaign: Campaign) -> StageResult:
        model_files = campaign.manifest.get("model_files", [])
        if not model_files:
            return StageResult(False, None, "manifest has no model_files")

        results = []
        for entry in model_files:
            path = REPO_ROOT / entry["path"]
            try:
                proc = subprocess.run(
                    ["tamarin-prover", "--parse-only", str(path)],
                    capture_output=True, text=True, timeout=TAMARIN_TIMEOUT_S, cwd=REPO_ROOT,
                )
            except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
                return StageResult(False, None, f"tamarin-prover --parse-only failed on {entry['path']}: {exc}")

            ok = proc.returncode == 0
            results.append({
                "path": entry["path"], "ok": ok, "returncode": proc.returncode,
                "stderr_tail": proc.stderr[-2000:],
            })
            if not ok:
                campaign.write_json(self.name, "parse-results.json", {"results": results})
                return StageResult(False, None, f"parse failed: {entry['path']} (see models/parse-results.json)")

        campaign.write_json(self.name, "parse-results.json", {"results": results})
        return StageResult(True, "PROVE", f"parsed {len(results)} model file(s) cleanly")
