import unittest
from unittest import mock

from .. import runner as runner_module
from ..runner import PipelineRunner
from ..stage_base import Stage, StageResult
from .testutil import TempCampaignMixin, make_campaign


class CampaignPendingStageTest(TempCampaignMixin, unittest.TestCase):
    def test_idle_and_feedback_both_resolve_to_recon_corpus(self):
        self.assertEqual(make_campaign(self.tmp_path, {"state": "IDLE"}).pending_stage, "RECON-CORPUS")
        self.assertEqual(make_campaign(self.tmp_path, {"state": "FEEDBACK"}).pending_stage, "RECON-CORPUS")

    def test_any_other_state_is_its_own_pending_stage(self):
        self.assertEqual(make_campaign(self.tmp_path, {"state": "BUILD"}).pending_stage, "BUILD")
        self.assertEqual(make_campaign(self.tmp_path, {"state": "GATE1"}).pending_stage, "GATE1")


class _AdvanceStage(Stage):
    """Reports a fixed to_state -- for testing the happy path without touching real stages."""
    def __init__(self, to_state):
        self.to_state = to_state

    def run(self, campaign):
        return StageResult(True, self.to_state, f"advanced, {self.to_state} now pending")


class _BlockedStage(Stage):
    def run(self, campaign):
        return StageResult(True, None, "blocked: gate1 not approved")


class _FailingStage(Stage):
    def run(self, campaign):
        return StageResult(False, None, "model failed to parse")


class PipelineRunnerTest(TempCampaignMixin, unittest.TestCase):
    def test_step_advances_state_and_appends_audit(self):
        stages = {"RECON-CORPUS": _AdvanceStage("MODEL-PLAN")}
        campaign = make_campaign(self.tmp_path)  # starts at IDLE -> pending RECON-CORPUS

        with mock.patch.object(runner_module, "STAGES", stages):
            result = PipelineRunner().step(campaign)

        self.assertTrue(result.ok)
        self.assertEqual(campaign.state, "MODEL-PLAN")
        self.assertEqual(len(campaign.audit_path.read_text().splitlines()), 1)

    def test_step_does_not_skip_a_pending_stage(self):
        """Regression test: step() must run the stage named by the campaign's *current* pending
        state, not jump ahead to whatever follows it in STATE_SEQUENCE."""
        stages = {
            "MODEL-PLAN": _AdvanceStage("GATE1"),
            "GATE1": _AdvanceStage("BUILD"),
        }
        campaign = make_campaign(self.tmp_path, {"state": "MODEL-PLAN"})

        with mock.patch.object(runner_module, "STAGES", stages):
            PipelineRunner().step(campaign)

        self.assertEqual(campaign.state, "GATE1")  # not "BUILD" -- GATE1 hasn't run yet

    def test_step_on_blocked_gate_does_not_advance(self):
        stages = {"GATE1": _BlockedStage()}
        campaign = make_campaign(self.tmp_path, {"state": "GATE1"})

        with mock.patch.object(runner_module, "STAGES", stages):
            result = PipelineRunner().step(campaign)

        self.assertTrue(result.ok)
        self.assertIsNone(result.to_state)
        self.assertEqual(campaign.state, "GATE1")  # unchanged
        self.assertIn("HALTED", campaign.audit_path.read_text())

    def test_run_to_stops_on_failure_without_skipping_ahead(self):
        stages = {
            "BUILD": _AdvanceStage("VALIDATE"),
            "VALIDATE": _FailingStage(),
        }
        campaign = make_campaign(self.tmp_path, {"state": "BUILD"})

        with mock.patch.object(runner_module, "STAGES", stages):
            result = PipelineRunner().run_to(campaign, "PROVE")

        self.assertFalse(result.ok)
        self.assertEqual(campaign.state, "VALIDATE")  # BUILD completed, stuck on VALIDATE's failure

    def test_reentry_at_same_state_is_idempotent(self):
        """The first step() is a real IDLE -> RECON-CORPUS transition (audited). Once the
        campaign is already at RECON-CORPUS, a stage reporting RECON-CORPUS again as to_state is
        a self-loop -- re-entry with the same input is a no-op, so the second step() must not
        append a further audit entry (state-machine-v1.md)."""
        stages = {"RECON-CORPUS": _AdvanceStage("RECON-CORPUS")}  # self-loop once already there
        campaign = make_campaign(self.tmp_path)

        with mock.patch.object(runner_module, "STAGES", stages):
            PipelineRunner().step(campaign)  # IDLE -> RECON-CORPUS: a real, audited transition
            lines_after_first = campaign.audit_path.read_text().splitlines()
            PipelineRunner().step(campaign)  # RECON-CORPUS -> RECON-CORPUS: a no-op re-entry
            lines_after_second = campaign.audit_path.read_text().splitlines()

        self.assertEqual(len(lines_after_first), 1)
        self.assertEqual(lines_after_second, lines_after_first)


if __name__ == "__main__":
    unittest.main()
