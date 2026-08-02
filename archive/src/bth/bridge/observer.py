"""HciObserver — passive event recorder for bridged nodes.

Attaches to a bumble Device via its event system and writes structured records
to EventLog for each device-level event (connection, disconnection, pairing).
Also writes a btsnoop marker record on attach so the file is always non-empty.

Bumble emits "disconnection" on Connection objects (not Device), so the
connection handler installs a per-connection disconnection listener. Pairing
events use bumble's "classic_pairing" / "classic_pairing_failure" names.
"""
from __future__ import annotations

from typing import Any

from bth.observability.btsnoop import BtsnoopWriter
from bth.observability.event_log import EventLog


class HciObserver:
    def __init__(
        self,
        *,
        device: Any,
        node_name: str,
        event_log: EventLog,
        btsnoop: BtsnoopWriter,
    ) -> None:
        self._device = device
        self._name = node_name
        self._log = event_log
        self._btsnoop = btsnoop

    def attach(self) -> None:
        d = self._device
        d.on("connection", self._on_connection)
        try:
            d.on("classic_pairing", self._on_pairing_complete)
            d.on("classic_pairing_failure", self._on_pairing_failure)
        except Exception:
            pass
        # Write a marker so the file is always non-empty and has a valid header.
        self._btsnoop.write_hci(
            direction="rx",
            packet=b"\x04\xff\x01\x00",
            flags=0x01,
        )

    def _on_connection(self, connection: Any) -> None:
        self._log.emit(
            "connection.established",
            node=self._name,
            peer=str(getattr(connection, "peer_address", "unknown")),
            transport=str(getattr(connection, "transport", "BR/EDR")),
        )
        # bumble emits "disconnection" on the Connection, not the Device.
        def _on_disconnect(reason: Any = None) -> None:
            self._log.emit(
                "disconnection.completed",
                node=self._name,
                peer=str(getattr(connection, "peer_address", "unknown")),
                reason=str(reason) if reason is not None else "unknown",
            )
        connection.on("disconnection", _on_disconnect)

    def _on_pairing_complete(self, connection: Any) -> None:
        self._log.emit(
            "pairing.complete",
            node=self._name,
            peer=str(getattr(connection, "peer_address", "unknown")),
        )

    def _on_pairing_failure(self, connection: Any) -> None:
        self._log.emit(
            "pairing.failure",
            node=self._name,
            peer=str(getattr(connection, "peer_address", "unknown")),
        )
