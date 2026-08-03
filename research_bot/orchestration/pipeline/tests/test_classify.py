"""Uses a synthetic proofs/verdicts.json (no tamarin-prover run needed) against the real,
checked-in research_bot/gateway/lemma-lab-status.json.
"""
import unittest

from ..stages.classify import ClassifyStage, evidence_label
from .testutil import TempCampaignMixin, make_campaign


class EvidenceLabelTest(unittest.TestCase):
    def test_unverified_lemma_is_e1(self):
        self.assertEqual(evidence_label(False, "formal-action-mapped"), ("E1", "no-violation-found-in-model"))

    def test_verified_not_lab_observable_is_model_artifact(self):
        label, result = evidence_label(True, "not-lab-observable")
        self.assertEqual((label, result), ("E2", "model-or-encoding-artifact"))

    def test_verified_formal_only_is_formal_candidate(self):
        label, result = evidence_label(True, "formal-only")
        self.assertEqual((label, result), ("E2", "formal-candidate"))


class ClassifyStageTest(TempCampaignMixin, unittest.TestCase):
    def test_classifies_real_lemma_lab_status_entries(self):
        campaign = make_campaign(self.tmp_path)
        campaign.write_json("PROVE", "verdicts.json", {
            "model_file": "model/classic-audio-multipoint.lemmas.spthy",
            "warnings": [],
            "lemmas": [
                {"lemma": "symptom_acl_teardown_without_avdtp_close", "kind": "exists-trace",
                 "verdict": "verified", "verified": True, "steps": 7},
                {"lemma": "consistency_session_mixup_no_legitimate_session", "kind": "exists-trace",
                 "verdict": "verified", "verified": True, "steps": 8},
            ],
        })

        result = ClassifyStage().run(campaign)

        self.assertTrue(result.ok)
        self.assertEqual(result.to_state, "NOVELTY-PRIOR-ART")
        classification = campaign.dir_for("CLASSIFY") / "classification.json"
        import json
        data = json.loads(classification.read_text())
        by_lemma = {l["lemma"]: l for l in data["lemmas"]}
        self.assertEqual(by_lemma["symptom_acl_teardown_without_avdtp_close"]["evidence_label"], "E2")
        self.assertFalse(by_lemma["symptom_acl_teardown_without_avdtp_close"]["harness_ready"])
        self.assertEqual(
            by_lemma["consistency_session_mixup_no_legitimate_session"]["result_label"],
            "formal-candidate",
        )

    def test_missing_prove_output_fails(self):
        campaign = make_campaign(self.tmp_path)
        result = ClassifyStage().run(campaign)
        self.assertFalse(result.ok)


if __name__ == "__main__":
    unittest.main()
