"""TEST-GATEWAY is the safety-critical stage -- these tests exercise its rejection paths against
the real device-registry.json (stable, checked-in data) but with daily_use_lock mocked out, so
no real Bluetooth hardware or lock-file state is touched.
"""
import json
import unittest
from unittest import mock

from ..stages.test_gateway import TestGatewayStage
from .testutil import TempCampaignMixin, make_campaign


def _write_plan(campaign, plan: dict) -> None:
    campaign.write_json("TEST-GATEWAY", "plan.json", plan)


class TestGatewayStageTest(TempCampaignMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.stage = TestGatewayStage()
        patcher = mock.patch(
            "research_bot.orchestration.pipeline.dispatch_table.daily_use_lock.is_locked",
            return_value=False,
        )
        self.mock_is_locked = patcher.start()
        self.addCleanup(patcher.stop)

    def test_no_plan_blocks_without_failing(self):
        campaign = make_campaign(self.tmp_path)
        result = self.stage.run(campaign)
        self.assertTrue(result.ok)
        self.assertIsNone(result.to_state)
        self.assertIn("no test plan", result.note)

    def test_unknown_device_is_rejected(self):
        campaign = make_campaign(self.tmp_path)
        _write_plan(campaign, {
            "device_registry_id": "not-a-real-device",
            "action": "connect",
            "device_address": "AA:BB:CC:DD:EE:FF",
            "capture_required": True,
        })
        result = self.stage.run(campaign)
        decision = json.loads((campaign.dir_for("TEST-GATEWAY") / "gateway-decision.json").read_text())
        self.assertIsNone(result.to_state)
        self.assertTrue(any("unknown device_registry_id" in r for r in decision["rejections"]))

    def test_unknown_action_is_rejected(self):
        campaign = make_campaign(self.tmp_path)
        _write_plan(campaign, {
            "device_registry_id": "target-sony-xm4",
            "action": "raw_hci_command",
            "device_address": "AC:80:0A:2E:43:60",
            "capture_required": True,
        })
        result = self.stage.run(campaign)
        decision = json.loads((campaign.dir_for("TEST-GATEWAY") / "gateway-decision.json").read_text())
        self.assertIsNone(result.to_state)
        self.assertTrue(any("unknown action" in r for r in decision["rejections"]))

    def test_missing_capture_required_is_rejected(self):
        campaign = make_campaign(self.tmp_path)
        _write_plan(campaign, {
            "device_registry_id": "target-sony-xm4",
            "action": "connect",
            "device_address": "AC:80:0A:2E:43:60",
        })
        result = self.stage.run(campaign)
        decision = json.loads((campaign.dir_for("TEST-GATEWAY") / "gateway-decision.json").read_text())
        self.assertIsNone(result.to_state)
        self.assertTrue(any("capture_required" in r for r in decision["rejections"]))

    def test_daily_use_locked_device_is_rejected_even_with_valid_plan(self):
        self.mock_is_locked.return_value = True
        campaign = make_campaign(self.tmp_path)
        _write_plan(campaign, {
            "device_registry_id": "target-sony-xm4",
            "action": "connect",
            "device_address": "AC:80:0A:2E:43:60",
            "capture_required": True,
        })
        result = self.stage.run(campaign)
        decision = json.loads((campaign.dir_for("TEST-GATEWAY") / "gateway-decision.json").read_text())
        self.assertIsNone(result.to_state)
        self.assertTrue(any("daily-use-locked" in r for r in decision["rejections"]))

    def test_valid_plan_is_approved(self):
        campaign = make_campaign(self.tmp_path)
        _write_plan(campaign, {
            "device_registry_id": "target-sony-xm4",
            "action": "connect",
            "device_address": "AC:80:0A:2E:43:60",
            "capture_required": True,
        })
        result = self.stage.run(campaign)
        self.assertTrue(result.ok)
        self.assertEqual(result.to_state, "EXECUTE")


if __name__ == "__main__":
    unittest.main()
