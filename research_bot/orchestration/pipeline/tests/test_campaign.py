import json
import unittest

from .testutil import TempCampaignMixin, make_campaign


class CampaignTransitionTest(TempCampaignMixin, unittest.TestCase):
    def test_transition_updates_state_and_appends_audit(self):
        campaign = make_campaign(self.tmp_path)
        campaign.transition("RECON-CORPUS", "tester", "started")

        self.assertEqual(campaign.state, "RECON-CORPUS")
        reloaded = json.loads(campaign.manifest_path.read_text())
        self.assertEqual(reloaded["state"], "RECON-CORPUS")

        lines = campaign.audit_path.read_text().splitlines()
        self.assertEqual(len(lines), 1)
        entry = json.loads(lines[0])
        self.assertEqual(entry["from_state"], "IDLE")
        self.assertEqual(entry["to_state"], "RECON-CORPUS")

    def test_transition_to_same_state_is_a_noop(self):
        campaign = make_campaign(self.tmp_path)
        campaign.transition("IDLE", "tester", "re-entry")
        self.assertFalse(campaign.audit_path.exists())

    def test_record_halt_does_not_change_state_but_is_audited(self):
        campaign = make_campaign(self.tmp_path)
        campaign.record_halt("IDLE", "tester", "gate1 not approved")

        self.assertEqual(campaign.state, "IDLE")
        entry = json.loads(campaign.audit_path.read_text().splitlines()[0])
        self.assertEqual(entry["from_state"], "IDLE")
        self.assertEqual(entry["to_state"], "IDLE")
        self.assertTrue(entry["note"].startswith("HALTED:"))

    def test_write_json_creates_state_subdirectory(self):
        campaign = make_campaign(self.tmp_path)
        path = campaign.write_json("RECON-CORPUS", "snapshot.json", {"ok": True})
        self.assertTrue(path.exists())
        self.assertEqual(json.loads(path.read_text()), {"ok": True})


if __name__ == "__main__":
    unittest.main()
