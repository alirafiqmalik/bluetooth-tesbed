"""PROVE: run tamarin-prover --quiet --prove on the lemmas file and parse its verdict summary.

`--quiet` is required -- without it tamarin-prover dumps the full proof-search derivation to
stdout (megabytes of internal state text per lemma) instead of just the final
"summary of summaries" block this stage parses. A timeout is `inconclusive`, never treated as
`no-violation-found` (design §6.2's own rule): this stage hard-fails rather than guessing.
"""
from __future__ import annotations

import re
import subprocess

from ..campaign import Campaign, REPO_ROOT
from ..stage_base import Stage, StageResult

TAMARIN_TIMEOUT_S = 1800
VERDICT_RE = re.compile(r"^\s*(\S+) \((exists-trace|all-traces)\): (.+?)\s*(?:\((\d+) steps\))?\s*$")


def parse_summary(stdout: str) -> tuple[list[dict], list[str]]:
    lemmas = []
    for line in stdout.splitlines():
        m = VERDICT_RE.match(line)
        if m:
            name, kind, verdict, steps = m.groups()
            lemmas.append({
                "lemma": name,
                "kind": kind,
                "verdict": verdict.strip(),
                "verified": verdict.strip() == "verified",
                "steps": int(steps) if steps else None,
            })
    warnings = [line.strip() for line in stdout.splitlines() if "WARNING" in line]
    return lemmas, warnings


class ProveStage(Stage):
    name = "PROVE"

    def run(self, campaign: Campaign) -> StageResult:
        lemmas_entry = next(
            (e for e in campaign.manifest.get("model_files", []) if e.get("role") == "lemmas"), None,
        )
        if lemmas_entry is None:
            return StageResult(False, None, "manifest has no model_files entry with role=lemmas")

        path = REPO_ROOT / lemmas_entry["path"]
        try:
            proc = subprocess.run(
                ["tamarin-prover", "--quiet", "--prove", str(path)],
                capture_output=True, text=True, timeout=TAMARIN_TIMEOUT_S, cwd=REPO_ROOT,
            )
        except subprocess.TimeoutExpired:
            return StageResult(False, None, f"tamarin-prover timed out after {TAMARIN_TIMEOUT_S}s -- inconclusive, not a verdict")

        if "summary of summaries" not in proc.stdout:
            return StageResult(False, None, f"tamarin-prover produced no summary (returncode {proc.returncode})")

        lemmas, warnings = parse_summary(proc.stdout)
        if not lemmas:
            return StageResult(False, None, "summary block present but no lemma verdicts parsed")

        campaign.write_json(self.name, "verdicts.json", {
            "model_file": lemmas_entry["path"],
            "lemmas": lemmas,
            "warnings": warnings,
        })
        n_verified = sum(1 for l in lemmas if l["verified"])
        note = f"{n_verified}/{len(lemmas)} lemma(s) verified"
        if warnings:
            note += f" ({len(warnings)} wellformedness warning(s) -- see proofs/verdicts.json)"
        return StageResult(True, "CLASSIFY", note)
