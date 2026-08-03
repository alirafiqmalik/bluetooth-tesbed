"""Shared fixture: a throwaway campaign directory under a tmp dir, no repo pollution."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from ..campaign import Campaign

MINIMAL_MANIFEST = {
    "campaign_id": "campaign-test",
    "scope": "unit test fixture",
    "state": "IDLE",
    "gates": {
        "gate1": {"approved": False},
        "gate2": {"approved": False},
    },
    "corpus_refs": [],
    "model_ref": None,
    "model_files": [],
}


def make_campaign(tmp_path: Path, manifest_overrides: dict | None = None) -> Campaign:
    """Safe to call more than once against the same tmp_path -- each call (re)writes the
    manifest at the same root, for tests that just want a fresh Campaign view of a new state."""
    root = tmp_path / "campaign-test"
    (root / "audit").mkdir(parents=True, exist_ok=True)
    manifest = {**MINIMAL_MANIFEST, **(manifest_overrides or {})}
    (root / "manifest.json").write_text(json.dumps(manifest))
    return Campaign(root)


class TempCampaignMixin:
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmpdir.name)

    def tearDown(self):
        self._tmpdir.cleanup()
