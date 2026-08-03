"""TEST-GATEWAY: the deterministic policy gateway (design §9) between an approved plan and real hardware.

Reads campaigns/<id>/tests/plan.json -- treated as untrusted input regardless of who or what
wrote it (design §9's "test-plan LLM (untrusted JSON only)"). Rejects unknown devices,
unregistered devices, unknown verbs, daily-use-locked devices, and missing capture
requirements. This is the one stage standing directly between a plan and real hardware: it must
fail closed on anything it doesn't recognize, never fail open.
"""
from __future__ import annotations

import json

from ..campaign import Campaign, REPO_ROOT
from ..dispatch_table import ALLOWED_ACTIONS, daily_use_lock
from ..stage_base import Stage, StageResult

DEVICE_REGISTRY_PATH = REPO_ROOT / "research_bot" / "gateway" / "device-registry.json"


def _load_registry() -> dict:
    registry = json.loads(DEVICE_REGISTRY_PATH.read_text())
    return {d["device_registry_id"]: d for d in registry["devices"]}


class TestGatewayStage(Stage):
    name = "TEST-GATEWAY"

    def run(self, campaign: Campaign) -> StageResult:
        plan_path = campaign.dir_for(self.name) / "plan.json"
        if not plan_path.exists():
            return StageResult(True, None, f"blocked: no test plan at {plan_path} -- write one to request an experiment")

        plan = json.loads(plan_path.read_text())
        rejections = []

        device_id = plan.get("device_registry_id")
        device = _load_registry().get(device_id)
        if device is None:
            rejections.append(f"unknown device_registry_id: {device_id!r}")
        elif not device.get("registered"):
            rejections.append(f"device {device_id!r} is not registered -- unregistered devices are a hard exclusion (design §2)")

        action = plan.get("action")
        if action not in ALLOWED_ACTIONS:
            rejections.append(f"unknown action {action!r} -- not in the fixed dispatch table")

        address = plan.get("device_address")
        if address and daily_use_lock.is_locked(address):
            rejections.append(f"{address} is daily-use-locked -- refusing regardless of gate approval")

        if not plan.get("capture_required"):
            rejections.append("plan does not declare capture_required -- mandatory per design §9.2")

        campaign.write_json(self.name, "gateway-decision.json", {"plan": plan, "rejections": rejections})

        if rejections:
            return StageResult(True, None, f"blocked: {'; '.join(rejections)}")
        return StageResult(True, "EXECUTE", f"plan approved for device {device_id!r}, action {action!r}")
