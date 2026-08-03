"""EXECUTE: dispatch a TEST-GATEWAY-approved plan through the fixed harness dispatch table.

Defaults to a dry run (reports what *would* run without touching hardware) unless the plan
explicitly sets `"live": true` -- a plan is inert by default, live execution is an explicit,
visible opt-in every time (design §9.2's "immediate stop on unexpected behavior" posture starts
from "don't touch hardware unless clearly told to").
"""
from __future__ import annotations

import asyncio
import json
import time

from ..campaign import Campaign
from ..dispatch_table import ALLOWED_ACTIONS
from ..stage_base import Stage, StageResult


class ExecuteStage(Stage):
    name = "EXECUTE"

    def run(self, campaign: Campaign) -> StageResult:
        decision_path = campaign.dir_for("TEST-GATEWAY") / "gateway-decision.json"
        if not decision_path.exists():
            return StageResult(False, None, "no tests/gateway-decision.json -- run TEST-GATEWAY first")
        decision = json.loads(decision_path.read_text())
        if decision["rejections"]:
            return StageResult(False, None, "TEST-GATEWAY rejected this plan -- cannot execute")

        plan = decision["plan"]
        record = {"plan": plan, "started": time.time()}
        if not plan.get("live"):
            record["dry_run"] = True
            record["outcome"] = 'dry-run-only -- set plan["live"]=true to actually dispatch'
        else:
            func = ALLOWED_ACTIONS[plan["action"]]
            try:
                result = asyncio.run(func(device_address=plan.get("device_address")))
                record["dry_run"] = False
                record["outcome"] = "dispatched"
                record["result"] = str(result)
            except SystemExit as exc:
                record["dry_run"] = False
                record["outcome"] = "refused-by-harness"
                record["error"] = str(exc)
        record["finished"] = time.time()

        campaign.write_json(self.name, "execution-record.json", record)
        return StageResult(True, "STORE", record["outcome"])
