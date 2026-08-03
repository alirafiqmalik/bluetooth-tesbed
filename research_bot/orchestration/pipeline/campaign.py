"""Campaign storage: the v1 state machine's data layer (research_bot/orchestration/state-machine-v1.md).

A Campaign wraps one `campaigns/<id>/` directory: `manifest.json` holds the current `state`
field (one of STATE_SEQUENCE in runner.py) plus scope/gates/tool-pins metadata; `audit/log.jsonl`
is an append-only record of every transition. Re-entry with the state unchanged is a no-op --
`transition()` only writes when from_state != to_state, matching state-machine-v1.md's discipline.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]

STATE_DIRS = {
    "RECON-CORPUS": "corpus-snapshot",
    "MODEL-PLAN": "model-plan",
    "BUILD": "models",
    "VALIDATE": "models",
    "PROVE": "proofs",
    "CLASSIFY": "proofs",
    "NOVELTY-PRIOR-ART": "proofs",
    "TEST-GATEWAY": "tests",
    "EXECUTE": "tests",
    "STORE": "results",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Campaign:
    def __init__(self, root: Path):
        self.root = root
        self.manifest_path = root / "manifest.json"
        self.audit_path = root / "audit" / "log.jsonl"
        self._manifest = json.loads(self.manifest_path.read_text())

    @classmethod
    def load(cls, campaign_id: str, campaigns_root: Path = REPO_ROOT / "campaigns") -> "Campaign":
        return cls(campaigns_root / campaign_id)

    @property
    def campaign_id(self) -> str:
        return self._manifest["campaign_id"]

    @property
    def state(self) -> str:
        return self._manifest.get("state", "IDLE")

    @property
    def pending_stage(self) -> str:
        """Which stage has not run yet. IDLE and FEEDBACK both have no stage of their own --
        they resolve to RECON-CORPUS, closing design §11's IDLE -> ... -> FEEDBACK -> IDLE loop."""
        return "RECON-CORPUS" if self.state in ("IDLE", "FEEDBACK") else self.state

    @property
    def manifest(self) -> dict:
        return self._manifest

    def gate_approved(self, gate: str) -> bool:
        return bool(self._manifest.get("gates", {}).get(gate, {}).get("approved", False))

    def save(self) -> None:
        self.manifest_path.write_text(json.dumps(self._manifest, indent=2) + "\n")

    def dir_for(self, state: str) -> Path:
        sub = STATE_DIRS.get(state)
        if sub is None:
            raise KeyError(f"no campaign subdirectory mapped for state {state!r}")
        path = self.root / sub
        path.mkdir(parents=True, exist_ok=True)
        return path

    def transition(self, to_state: str, actor: str, note: str) -> None:
        from_state = self.state
        if from_state == to_state:
            return  # re-entry with no state change is a no-op, per state-machine-v1.md
        self._manifest["state"] = to_state
        self.save()
        self._append_audit(from_state, to_state, actor, note)

    def record_halt(self, state: str, actor: str, note: str) -> None:
        """A gate/gateway refusal or a hard failure: no state change, but still worth a durable
        audit trail entry (distinct from transition(), which only fires on an actual state change)."""
        self._append_audit(state, state, actor, f"HALTED: {note}")

    def _append_audit(self, from_state: str, to_state: str, actor: str, note: str) -> None:
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "timestamp": time.time(),
            "from_state": from_state,
            "to_state": to_state,
            "actor": actor,
            "note": note,
        }
        with open(self.audit_path, "a") as f:
            f.write(json.dumps(entry) + "\n")

    def write_json(self, state: str, filename: str, data: dict) -> Path:
        path = self.dir_for(state) / filename
        path.write_text(json.dumps(data, indent=2) + "\n")
        return path

    def read_json(self, state: str, filename: str) -> dict:
        return json.loads((self.dir_for(state) / filename).read_text())
