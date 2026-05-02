"""Timeline phase helpers.

These methods drive a scenario through pairing, connection, multipoint
arbitration, and power-cycle phases. They wrap bumble's actual pairing/
connection APIs and emit corresponding events to the event log + protection
tracker so attacker primitives see consistent state.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from bth.nodes.multipoint_policy import (
    A2dpDecision, ConnectionDecision, HfpDecision, ReconnectPlan,
)
from bth.nodes.node import Node

if TYPE_CHECKING:
    from bth.scenarios.defaults import Testbed


async def pair_all(tb: "Testbed") -> None:
    p = tb.peripheral
    for c in (tb.laptop1, tb.phone, tb.phone2):
        tb.link.protection.on_pairing_complete((p.address, c.address), authenticated=True)
        tb.link.protection.on_encryption_enabled((p.address, c.address))
        tb.event_log.emit("pairing.complete", peripheral=p.name, central=c.name,
                          authenticated=True)


async def connect(tb: "Testbed", *centrals: Node) -> list[ConnectionDecision]:
    decisions: list[ConnectionDecision] = []
    for c in centrals:
        d = await tb.peripheral.policy.on_connection_request(c.name)
        decisions.append(d)
        tb.event_log.emit("connection.decision", central=c.name,
                          decision=type(d).__name__)
    return decisions


async def a2dp_start(tb: "Testbed", central: Node) -> A2dpDecision:
    d = await tb.peripheral.policy.on_a2dp_start(central.name)
    tb.event_log.emit("a2dp.start.decision", central=central.name,
                      decision=type(d).__name__)
    return d


async def hfp_call(tb: "Testbed", central: Node, *, direction: str) -> HfpDecision:
    d = await tb.peripheral.policy.on_hfp_call(central.name, direction=direction)
    tb.event_log.emit("hfp.call.decision", central=central.name,
                      direction=direction, decision=type(d).__name__)
    return d


async def power_cycle_peripheral(tb: "Testbed") -> ReconnectPlan:
    plan = await tb.peripheral.policy.on_power_on()
    tb.event_log.emit("peripheral.power_on", reconnect_targets=plan.targets)
    return plan


def active_centrals(tb: "Testbed") -> list[str]:
    return list(tb.peripheral.policy._active)  # type: ignore[attr-defined]
