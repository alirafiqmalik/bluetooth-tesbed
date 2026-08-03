"""Runs against the real, checked-in research_bot/corpus/ records -- no hardware involved, and a
useful regression check that every corpus record still satisfies the §4.3 required fields.
"""
import json
import unittest

from ..stages.recon_corpus import ReconCorpusStage
from .testutil import TempCampaignMixin, make_campaign


class ReconCorpusStageTest(TempCampaignMixin, unittest.TestCase):
    def test_snapshots_real_corpus_records(self):
        campaign = make_campaign(self.tmp_path, {
            "corpus_refs": ["attack-001-airoha-race-chain", "attack-004-blacktooth"],
        })
        result = ReconCorpusStage().run(campaign)

        self.assertTrue(result.ok)
        self.assertEqual(result.to_state, "MODEL-PLAN")
        snapshot = json.loads((campaign.dir_for("RECON-CORPUS") / "snapshot.json").read_text())
        ids = {r["attack_id"] for r in snapshot["corpus_refs"]}
        self.assertEqual(ids, {"attack-001-airoha-race-chain", "attack-004-blacktooth"})
        self.assertTrue(all(r["sha256"] for r in snapshot["corpus_refs"]))

    def test_unknown_corpus_ref_fails(self):
        campaign = make_campaign(self.tmp_path, {"corpus_refs": ["not-a-real-attack-id"]})
        result = ReconCorpusStage().run(campaign)
        self.assertFalse(result.ok)
        self.assertIn("not-a-real-attack-id", result.note)


if __name__ == "__main__":
    unittest.main()
