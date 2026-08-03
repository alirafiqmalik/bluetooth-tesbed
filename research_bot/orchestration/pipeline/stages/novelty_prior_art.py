"""NOVELTY/PRIOR-ART: keyword-overlap check between this campaign's lemmas and the corpus snapshot.

A cheap heuristic (Jaccard overlap between lemma-name tokens and each corpus record's
root_cause_class/minimal_trace/security_properties text), not an NLP claim of novelty. Per
design §7, this only selects candidate fixtures for a human to actually judge -- it must never
by itself assert "this is novel" or force a hypothesis to match a known attack.
"""
from __future__ import annotations

import json
import re

from ..campaign import Campaign, REPO_ROOT
from ..stage_base import Stage, StageResult

CORPUS_DIR = REPO_ROOT / "research_bot" / "corpus"
OVERLAP_THRESHOLD = 0.15


def tokenize(text: str) -> set[str]:
    return {t for t in re.split(r"[^a-zA-Z]+", text.lower()) if len(t) > 2}


def overlap_score(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


class NoveltyPriorArtStage(Stage):
    name = "NOVELTY-PRIOR-ART"

    def run(self, campaign: Campaign) -> StageResult:
        snapshot_path = campaign.dir_for("RECON-CORPUS") / "snapshot.json"
        verdicts_path = campaign.dir_for("PROVE") / "verdicts.json"
        if not snapshot_path.exists() or not verdicts_path.exists():
            return StageResult(False, None, "missing corpus-snapshot/snapshot.json or proofs/verdicts.json")

        lemma_tokens = set()
        for lemma in json.loads(verdicts_path.read_text())["lemmas"]:
            lemma_tokens |= tokenize(lemma["lemma"].replace("_", " "))

        matches = []
        for ref in json.loads(snapshot_path.read_text())["corpus_refs"]:
            record = json.loads((CORPUS_DIR / f"{ref['attack_id']}.json").read_text())
            corpus_text = " ".join([
                record.get("root_cause_class", ""),
                str(record.get("minimal_trace", "")),
                " ".join(record.get("security_properties", [])),
            ])
            score = overlap_score(lemma_tokens, tokenize(corpus_text))
            matches.append({
                "attack_id": ref["attack_id"],
                "overlap_score": round(score, 3),
                "candidate_prior_art": score >= OVERLAP_THRESHOLD,
            })

        campaign.write_json(self.name, "novelty.json", {"matches": matches, "threshold": OVERLAP_THRESHOLD})
        n_candidates = sum(1 for m in matches if m["candidate_prior_art"])
        note = f"{n_candidates}/{len(matches)} corpus record(s) flagged for human prior-art review"
        return StageResult(True, "GATE2", note)
