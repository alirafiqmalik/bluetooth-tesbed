"""SDP service-record helpers.

These describe what each Node advertises via SDP. They're consumed by the
Node->bumble.Device wiring (later in scenarios.defaults). v1 ships only the
records the default scenario needs; extending this is straightforward.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ServiceRecord:
    profile: str
    role: str
    service_class_uuids: tuple[str, ...]


_BASE = "0000{:04x}-0000-1000-8000-00805f9b34fb"


def a2dp_sink_record() -> ServiceRecord:
    return ServiceRecord(profile="A2DP", role="sink", service_class_uuids=(_BASE.format(0x110B),))


def a2dp_source_record() -> ServiceRecord:
    return ServiceRecord(profile="A2DP", role="source", service_class_uuids=(_BASE.format(0x110A),))


def avrcp_target_record() -> ServiceRecord:
    return ServiceRecord(
        profile="AVRCP", role="target", service_class_uuids=(_BASE.format(0x110C),)
    )


def hfp_hf_record() -> ServiceRecord:
    return ServiceRecord(profile="HFP", role="hf", service_class_uuids=(_BASE.format(0x111E),))


def hfp_ag_record() -> ServiceRecord:
    return ServiceRecord(profile="HFP", role="ag", service_class_uuids=(_BASE.format(0x111F),))
