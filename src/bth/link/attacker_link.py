"""AttackerLink — programmable in-process radio for the testbed.

Phase 3: adds threat-model-gated primitives (replay, forge, rewrite_frame).
replay is always allowed (logs protection level for interpretability).
forge and rewrite_frame require plaintext access and are blocked when the
targeted link has ENCRYPTED or ENCRYPTED_AUTHENTICATED protection unless
unsafe=True is passed.
"""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from dataclasses import replace
from enum import Enum

from bumble import core
from bumble.link import LocalLink

from bth.link.decoders import DecodedFrame, FrameLayer, decode_hci_acl
from bth.link.exceptions import ThreatModelViolation
from bth.link.predicates import Predicate
from bth.link.protection import ProtectionLevel, ProtectionTracker


class DispatchOutcome(Enum):
    DELIVERED = "delivered"
    DROPPED = "dropped"
    DELAYED = "delayed"
    REROUTED = "rerouted"


class _Tap:
    __slots__ = ("predicate", "callback")
    def __init__(self, predicate: Predicate, callback: Callable[[DecodedFrame], None]) -> None:
        self.predicate = predicate
        self.callback = callback


class _Observer:
    def __init__(self, predicate: Predicate) -> None:
        self.predicate = predicate
        self.queue: asyncio.Queue[DecodedFrame | None] = asyncio.Queue()


class _Rule:
    __slots__ = ("predicate", "kind", "params")
    def __init__(self, predicate: Predicate, kind: str, params: dict) -> None:
        self.predicate = predicate
        self.kind = kind
        self.params = params


class AttackerLink(LocalLink):
    def __init__(self) -> None:
        super().__init__()
        self._taps: list[_Tap] = []
        self._observers: list[_Observer] = []
        self._rules: list[_Rule] = []
        self._delayed: list[tuple[int, DecodedFrame]] = []
        self._reorder_buffer: list[tuple[int, DecodedFrame]] = []
        self._reorder_counter = 0
        self._now_ms = 0
        self.last_outgoing: DecodedFrame | None = None
        self.protection = ProtectionTracker()
        self._primitive_log_hooks: list[Callable[[dict], None]] = []

    # bumble LocalLink hook --------------------------------------------------

    def send_acl_data(
        self,
        sender_controller,
        destination_address,
        transport,
        data: bytes,
    ) -> None:
        """Intercept ACL frames before delivery, then tap/dispatch them."""
        if transport == core.PhysicalTransport.BR_EDR:
            src = str(sender_controller.public_address)
            dst = str(destination_address)
        else:
            src = str(sender_controller.random_address)
            dst = str(destination_address)

        try:
            decoded = decode_hci_acl(data, src=src, dst=dst,
                                     encrypted=False, authenticated=False)
        except ValueError:
            # Malformed or too-short data; pass through without tapping.
            super().send_acl_data(sender_controller, destination_address, transport, data)
            return

        outcome = self._dispatch(decoded)

        if outcome is DispatchOutcome.DROPPED:
            return
        if outcome is DispatchOutcome.DELAYED:
            # Delayed frames are held in _delayed and replayed on _tick.
            # Don't forward to bumble yet; the caller must tick the link.
            return
        if outcome is DispatchOutcome.REROUTED:
            # _dispatch already delivered the rerouted frame to taps; skip bumble.
            return

        # DELIVERED (possibly rewritten): forward the (potentially mutated) raw bytes.
        forward_data = self.last_outgoing.raw if self.last_outgoing is not None else data
        super().send_acl_data(sender_controller, destination_address, transport, forward_data)

    # passive ----------------------------------------------------------------

    def tap(self, predicate: Predicate, callback: Callable[[DecodedFrame], None]) -> None:
        self._taps.append(_Tap(predicate, callback))

    def observe(self, predicate: Predicate) -> AsyncIterator[DecodedFrame]:
        obs = _Observer(predicate)
        self._observers.append(obs)
        return self._iterate(obs)

    async def _iterate(self, obs: _Observer) -> AsyncIterator[DecodedFrame]:
        while True:
            item = await obs.queue.get()
            if item is None:
                return
            yield item

    def snapshot(self) -> dict:
        return {
            "protection": {
                pair: self.protection.get(pair)
                for pair in self.protection._levels.keys()
            },
            "taps": len(self._taps),
            "observers": len(self._observers),
            "rules": [r.kind for r in self._rules],
        }

    # active framing-level ---------------------------------------------------

    def drop(self, predicate: Predicate) -> None:
        self._rules.append(_Rule(predicate, "drop", {}))

    def delay(self, predicate: Predicate, ms: int) -> None:
        self._rules.append(_Rule(predicate, "delay", {"ms": ms}))

    def reorder(self, predicate: Predicate, *, after: int) -> None:
        self._rules.append(_Rule(predicate, "reorder", {"after": after, "remaining": after}))

    def reroute(self, predicate: Predicate, *, new_dst: str) -> None:
        self._rules.append(_Rule(predicate, "reroute", {"new_dst": new_dst}))

    def rewrite(self, predicate: Predicate,
                mutator: Callable[[DecodedFrame], DecodedFrame], *,
                unsafe: bool = False) -> None:
        self._rules.append(_Rule(predicate, "rewrite",
                                 {"mutator": mutator, "unsafe": unsafe}))

    # frame dispatch ---------------------------------------------------------

    def _deliver(self, frame: DecodedFrame) -> None:
        self.last_outgoing = frame
        for t in self._taps:
            if t.predicate(frame):
                t.callback(frame)
        for o in list(self._observers):
            if o.predicate(frame):
                o.queue.put_nowait(frame)

    def _dispatch(self, frame: DecodedFrame) -> DispatchOutcome:
        applicable = [r for r in self._rules if r.predicate(frame)]
        for r in applicable:
            if r.kind == "drop":
                return DispatchOutcome.DROPPED
            if r.kind == "reroute":
                rerouted = replace(frame, dst=r.params["new_dst"])
                self._deliver(rerouted)
                return DispatchOutcome.REROUTED
            if r.kind == "delay":
                self._delayed.append((self._now_ms + r.params["ms"], frame))
                return DispatchOutcome.DELAYED
            if r.kind == "reorder":
                self._reorder_buffer.append((r.params["remaining"], frame))
                return DispatchOutcome.DELAYED
            if r.kind == "rewrite":
                level = self._check_or_raise(
                    primitive="rewrite",
                    pair=(frame.src, frame.dst),
                    unsafe=r.params["unsafe"],
                )
                new_frame = r.params["mutator"](frame)
                self._deliver(new_frame)
                self._log("rewrite", src=frame.src, dst=frame.dst,
                          protection=level.value, unsafe=r.params["unsafe"])
                return DispatchOutcome.DELIVERED
        self._deliver(frame)
        self._advance_reorder_counters()
        return DispatchOutcome.DELIVERED

    def _advance_reorder_counters(self) -> None:
        new_buffer: list[tuple[int, DecodedFrame]] = []
        for remaining, fr in self._reorder_buffer:
            if remaining <= 1:
                self._deliver(fr)
            else:
                new_buffer.append((remaining - 1, fr))
        self._reorder_buffer = new_buffer

    async def _tick(self, ms: int) -> None:
        self._now_ms += ms
        ready = [f for due, f in self._delayed if due <= self._now_ms]
        self._delayed = [(due, f) for due, f in self._delayed if due > self._now_ms]
        for f in ready:
            self._deliver(f)

    def _observe_close(self) -> None:
        for o in self._observers:
            o.queue.put_nowait(None)
        self._observers.clear()

    # threat-model-gated primitives ------------------------------------------

    def on_primitive_log(self, hook: Callable[[dict], None]) -> None:
        self._primitive_log_hooks.append(hook)

    def _log(self, primitive: str, **fields) -> None:
        rec = {"primitive": primitive, **fields}
        for h in self._primitive_log_hooks:
            h(rec)

    def _check_or_raise(
        self, *, primitive: str, pair: tuple[str, str], unsafe: bool
    ) -> ProtectionLevel:
        level = self.protection.get(pair)
        if level is not ProtectionLevel.NONE and not unsafe:
            raise ThreatModelViolation(
                f"{primitive} against frame between {pair[0]} and {pair[1]} "
                f"blocked by protection level {level.name}; pass unsafe=True to override"
            )
        return level

    def replay(self, frame: DecodedFrame, *, to: str | None = None,
               count: int = 1, after_ms: int = 0) -> None:
        pair = (frame.src, frame.dst)
        level = self.protection.get(pair)
        target_dst = to or frame.dst
        for _ in range(count):
            replayed = replace(frame, dst=target_dst)
            self._deliver(replayed)
        self._log("replay", src=frame.src, dst=target_dst, count=count,
                  protection=level.value, after_ms=after_ms)

    def forge(self, *, src: str, dst: str, layer: FrameLayer, payload: bytes,
              unsafe: bool = False) -> None:
        level = self._check_or_raise(primitive="forge", pair=(src, dst), unsafe=unsafe)
        forged = DecodedFrame(
            layer=layer, src=src, dst=dst,
            encrypted=False, authenticated=False, raw=payload, payload=payload,
        )
        self._deliver(forged)
        self._log("forge", src=src, dst=dst, layer=layer.value,
                  protection=level.value, unsafe=unsafe)

    def rewrite_frame(self, frame: DecodedFrame, *,
                      mutator: Callable[[DecodedFrame], DecodedFrame],
                      unsafe: bool = False) -> DecodedFrame:
        level = self._check_or_raise(
            primitive="rewrite", pair=(frame.src, frame.dst), unsafe=unsafe,
        )
        new_frame = mutator(frame)
        self._deliver(new_frame)
        self._log("rewrite", src=frame.src, dst=frame.dst,
                  protection=level.value, unsafe=unsafe)
        return new_frame
