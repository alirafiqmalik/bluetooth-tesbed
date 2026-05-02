"""Whole-testbed snapshot.

Useful for assertion targets and for debugging mid-scenario. Captures link
state, node identities, and (optionally) the head of the event log.
"""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def take_snapshot(*, link, nodes: Iterable, event_log: Any | None) -> dict:
    snap: dict = {
        "link": link.snapshot(),
        "nodes": [
            {"name": n.name, "role": n.role.value, "address": n.address}
            for n in nodes
        ],
    }
    if event_log is not None:
        snap["event_log_size"] = event_log._seq
    return snap
