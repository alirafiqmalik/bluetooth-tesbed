"""Shared tamarin-prover subprocess plumbing for VALIDATE and PROVE -- the two stages that shell
out to it, differing only in flags and timeout.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from .campaign import REPO_ROOT


def run_tamarin(args: list[str], timeout: int) -> subprocess.CompletedProcess:
    """Runs `tamarin-prover <args>` from the repo root. Raises subprocess.TimeoutExpired on
    timeout -- callers must treat that as `inconclusive` (design §6.2), never as a verdict."""
    return subprocess.run(
        ["tamarin-prover", *args],
        capture_output=True, text=True, timeout=timeout, cwd=REPO_ROOT,
    )


def model_path(entry: dict) -> Path:
    return REPO_ROOT / entry["path"]
