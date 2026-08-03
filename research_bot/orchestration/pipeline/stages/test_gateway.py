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


def _check_device_registered(plan: dict, registry: dict) -> str | None:
    device_id = plan.get("device_registry_id")
    device = registry.get(device_id)
    if device is None:
        return f"unknown device_registry_id: {device_id!r}"
    if not device.get("registered"):
        return f"device {device_id!r} is not registered -- unregistered devices are a hard exclusion (design §2)"
    return None


def _check_known_action(plan: dict, registry: dict) -> str | None:
    action = plan.get("action")
    if action not in ALLOWED_ACTIONS:
        return f"unknown action {action!r} -- not in the fixed dispatch table"
    return None


def _check_not_daily_use_locked(plan: dict, registry: dict) -> str | None:
    address = plan.get("device_address")
    if address and daily_use_lock.is_locked(address):
        return f"{address} is daily-use-locked -- refusing regardless of gate approval"
    return None


def _check_capture_required(plan: dict, registry: dict) -> str | None:
    if not plan.get("capture_required"):
        return "plan does not declare capture_required -- mandatory per design §9.2"
    return None


# Each check is an independent policy dimension over (plan, device_registry); TEST-GATEWAY runs
# all of them and rejects on any hit. Add a new policy (rate limits, session interlock, per
# design §9) by appending another entry here, not by growing run()'s own logic.
POLICY_CHECKS = [
    _check_device_registered,
    _check_known_action,
    _check_not_daily_use_locked,
    _check_capture_required,
]


class TestGatewayStage(Stage):
    name = "TEST-GATEWAY"

    def run(self, campaign: Campaign) -> StageResult:
        plan_path = campaign.dir_for(self.name) / "plan.json"
        if not plan_path.exists():
            return StageResult(True, None, f"blocked: no test plan at {plan_path} -- write one to request an experiment")

        plan = json.loads(plan_path.read_text())
        registry = _load_registry()
        rejections = [msg for check in POLICY_CHECKS if (msg := check(plan, registry))]

        campaign.write_json(self.name, "gateway-decision.json", {"plan": plan, "rejections": rejections})

        if rejections:
            return StageResult(True, None, f"blocked: {'; '.join(rejections)}")
        return StageResult(
            True, "EXECUTE",
            f"plan approved for device {plan.get('device_registry_id')!r}, action {plan.get('action')!r}",
        )
