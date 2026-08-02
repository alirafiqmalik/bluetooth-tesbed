"""Parse `btmon -r <file>` decoded text for BR/EDR pairing security parameters.

This is the authoritative half of pairing_probe.py's result: the D-Bus agent
in blue_dbus.py tells us BlueZ asked us something, but only the raw HCI
IO Capability / Link Key / Encryption Key Size events, as actually exchanged
with the controller, tell us what association model and key strength a
pairing really used. Verified by hand against a real WH-1000XM4 pairing
capture before this parser was written (see research-notes.md).
"""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field

ADDR_RE = re.compile(r"Address:\s*([0-9A-Fa-f:]{17})")

# The IO-capability association-model table (Core Spec Vol 3 Part C, the SSP
# "mapping of IO capabilities to key generation method" table), simplified:
# NoInputNoOutput on EITHER side always forces Just Works regardless of the
# other side's capability or MITM request, which is the one rule that
# actually matters for headphone/wearable-class targets and is applied as
# an override before consulting the rest of the table.
_JUST_WORKS = "Just Works"
_NUMERIC_COMPARISON = "Numeric Comparison"
_PASSKEY_ENTRY = "Passkey Entry"

_IO_TABLE = {
    ("DisplayOnly", "DisplayOnly"): _JUST_WORKS,
    ("DisplayOnly", "DisplayYesNo"): _JUST_WORKS,
    ("DisplayOnly", "KeyboardOnly"): _PASSKEY_ENTRY,
    ("DisplayOnly", "KeyboardDisplay"): _PASSKEY_ENTRY,
    ("DisplayYesNo", "DisplayOnly"): _JUST_WORKS,
    ("DisplayYesNo", "DisplayYesNo"): _NUMERIC_COMPARISON,
    ("DisplayYesNo", "KeyboardOnly"): _PASSKEY_ENTRY,
    ("DisplayYesNo", "KeyboardDisplay"): _NUMERIC_COMPARISON,
    ("KeyboardOnly", "DisplayOnly"): _PASSKEY_ENTRY,
    ("KeyboardOnly", "DisplayYesNo"): _PASSKEY_ENTRY,
    ("KeyboardOnly", "KeyboardOnly"): _PASSKEY_ENTRY,
    ("KeyboardOnly", "KeyboardDisplay"): _PASSKEY_ENTRY,
    ("KeyboardDisplay", "DisplayOnly"): _PASSKEY_ENTRY,
    ("KeyboardDisplay", "DisplayYesNo"): _NUMERIC_COMPARISON,
    ("KeyboardDisplay", "KeyboardOnly"): _PASSKEY_ENTRY,
    ("KeyboardDisplay", "KeyboardDisplay"): _NUMERIC_COMPARISON,
}


def associate_model(local_io: str | None, remote_io: str | None) -> str:
    if local_io is None or remote_io is None:
        return "unknown (incomplete capture)"
    if local_io == "NoInputNoOutput" or remote_io == "NoInputNoOutput":
        return _JUST_WORKS
    return _IO_TABLE.get((local_io, remote_io), "unknown (unmapped combination)")


@dataclass
class PairingRecord:
    address: str
    # BR/EDR (SSP) fields
    local_io_capability: str | None = None
    local_authentication: str | None = None
    remote_io_capability: str | None = None
    remote_authentication: str | None = None
    link_key_type: str | None = None
    encryption_key_size_bytes: int | None = None
    simple_pairing_status: str | None = None
    # LE (SMP) fields -- a separate namespace since a dual-mode device can
    # show up under both, with potentially different results per transport
    le_local_io_capability: str | None = None
    le_local_auth_requirement: str | None = None
    le_remote_io_capability: str | None = None
    le_remote_auth_requirement: str | None = None
    le_max_encryption_key_size_bytes: int | None = None
    le_pairing_failed_reason: str | None = None
    events_seen: list[str] = field(default_factory=list)

    @property
    def association_model(self) -> str:
        return associate_model(self.local_io_capability, self.remote_io_capability)

    @property
    def authenticated_key(self) -> bool | None:
        if self.link_key_type is None:
            return None
        return "Unauthenticated" not in self.link_key_type

    @property
    def le_association_model(self) -> str:
        return associate_model(self.le_local_io_capability, self.le_remote_io_capability)

    @property
    def le_secure_connections_requested(self) -> bool | None:
        if self.le_local_auth_requirement is None:
            return None
        return "SC" in self.le_local_auth_requirement.split(", ") or ", SC" in self.le_local_auth_requirement or self.le_local_auth_requirement == "SC"

    def to_dict(self) -> dict:
        return {
            "address": self.address,
            "bredr": {
                "local_io_capability": self.local_io_capability,
                "local_authentication": self.local_authentication,
                "remote_io_capability": self.remote_io_capability,
                "remote_authentication": self.remote_authentication,
                "association_model": self.association_model if self.local_io_capability or self.remote_io_capability else None,
                "link_key_type": self.link_key_type,
                "authenticated_key": self.authenticated_key,
                "encryption_key_size_bytes": self.encryption_key_size_bytes,
                "simple_pairing_status": self.simple_pairing_status,
            },
            "le": {
                "local_io_capability": self.le_local_io_capability,
                "local_authentication_requirement": self.le_local_auth_requirement,
                "remote_io_capability": self.le_remote_io_capability,
                "remote_authentication_requirement": self.le_remote_auth_requirement,
                "association_model": self.le_association_model if self.le_local_io_capability or self.le_remote_io_capability else None,
                "max_encryption_key_size_bytes": self.le_max_encryption_key_size_bytes,
                "pairing_failed_reason": self.le_pairing_failed_reason,
            },
            "events_seen": self.events_seen,
        }


def decode_snoop(snoop_path: str) -> str:
    result = subprocess.run(
        ["btmon", "-r", snoop_path], capture_output=True, text=True, check=True
    )
    return result.stdout


_EVENT_HEADER_RE = re.compile(
    r"^[<>@]\s+(HCI Event|HCI Command|MGMT Event|MGMT Command|LE-ACL|BR-ACL)"
)
_HANDLE_ADDR_RE = re.compile(r"Handle:\s*(\d+)\s*\([A-Z-]+\)\s*Address:\s*([0-9A-Fa-f:]{17})")
_LE_ACL_HANDLE_RE = re.compile(r"LE-ACL:\s*Handle\s+(\d+)")


def _split_into_blocks(decoded_text: str) -> list[list[str]]:
    """Split decoded btmon text into one block per top-level event/command."""
    blocks: list[list[str]] = []
    current: list[str] = []
    for raw_line in decoded_text.splitlines():
        stripped = raw_line.strip()
        if _EVENT_HEADER_RE.match(stripped):
            if current:
                blocks.append(current)
            current = [stripped]
        elif current:
            current.append(stripped)
    if current:
        blocks.append(current)
    return blocks


def _build_handle_address_map(blocks: list[list[str]]) -> dict[int, str]:
    """Map ACL connection handle -> BD address, from any block that shows both.

    LE-ACL data frames only carry a truncated address in their own header
    (e.g. "LE-ACL: Handle 2048 [EB:6A:45.."), so SMP pairing PDUs -- which
    ride inside those frames -- need the handle resolved via a full
    "Handle: N (LE-ACL) Address: XX:XX:.." line from some other event in
    the same capture (Number of Completed Packets, LE Connection Complete,
    etc.) to know which device they belong to.
    """
    handle_map: dict[int, str] = {}
    for block in blocks:
        for line in block:
            m = _HANDLE_ADDR_RE.search(line)
            if m:
                handle_map[int(m.group(1))] = m.group(2).upper()
    return handle_map


def parse_pairing_events(decoded_text: str, address: str) -> PairingRecord:
    """Scan decoded btmon text for the most recent pairing exchange with `address`.

    Each event is processed exactly once, from its own self-contained block
    (header line through the next event's header), so later occurrences of
    the same event type simply overwrite earlier ones and the result
    reflects the most recent pairing attempt in the capture.
    """
    record = PairingRecord(address=address.upper())
    target = record.address
    blocks = _split_into_blocks(decoded_text)
    handle_map = _build_handle_address_map(blocks)

    for block in blocks:
        joined = "\n".join(block)

        le_handle_match = _LE_ACL_HANDLE_RE.search(block[0])
        if le_handle_match and "SMP:" in joined:
            handle = int(le_handle_match.group(1))
            if handle_map.get(handle) == target:
                _apply_smp_block(record, block, joined)
            continue

        addr_match = ADDR_RE.search(joined)
        if addr_match is None or addr_match.group(1).upper() != target:
            continue

        # Matched on the HCI opcode/event code, not the English event name:
        # btmon truncates long names for column alignment (e.g.
        # "IO Capability Req.." for the Reply command), but the "(0xNN)" /
        # "(0xNN|0xNNNN)" code is never truncated. Some codes (Read
        # Encryption Key Size) only carry their data in the wrapping
        # "Command Complete" event's body, not its own header, so this
        # searches the whole block rather than just the header line.
        # Some opcodes appear twice in a capture: once on the request/event
        # block that carries the actual field data, and once on the
        # wrapping "Command Complete" event, which only carries Status.
        # `or` here keeps the first good value instead of letting the
        # second, data-less block null it back out.
        if "(0x01|0x002b)" in joined:  # IO Capability Request Reply (local -> controller)
            record.local_io_capability = _extract_field(block, "IO capability") or record.local_io_capability
            record.local_authentication = _extract_field(block, "Authentication") or record.local_authentication
            record.events_seen.append("IO Capability Request Reply (local)")
        elif "(0x32)" in joined:  # IO Capability Response (remote -> us)
            record.remote_io_capability = _extract_field(block, "IO capability") or record.remote_io_capability
            record.remote_authentication = _extract_field(block, "Authentication") or record.remote_authentication
            record.events_seen.append("IO Capability Response (remote)")
        elif "(0x36)" in joined:  # Simple Pairing Complete
            record.simple_pairing_status = _extract_field(block, "Status") or record.simple_pairing_status
            record.events_seen.append("Simple Pairing Complete")
        elif "(0x18)" in joined:  # Link Key Notification
            record.link_key_type = _extract_field(block, "Key type") or record.link_key_type
            record.events_seen.append("Link Key Notification")
        elif "(0x05|0x0008)" in joined:  # Read Encryption Key Size (request or its Command Complete)
            size = _extract_field(block, "Key size")
            if size is not None:
                try:
                    record.encryption_key_size_bytes = int(size)
                except ValueError:
                    pass
                record.events_seen.append("Read Encryption Key Size")

    return record


def _apply_smp_block(record: PairingRecord, block: list[str], joined: str) -> None:
    """Fill LE/SMP fields from one LE-ACL block already confirmed to belong
    to the target device. Direction is read off the block's own "<"/">"
    prefix: "<" is a PDU we sent (so it describes OUR capability), ">" is
    a PDU we received (the remote's capability), matching how btmon marks
    host-to-controller vs controller-to-host traffic throughout.
    """
    outbound = block[0].startswith("<")
    if "Pairing Request (0x01)" in joined or "Pairing Response (0x02)" in joined:
        io_cap = _extract_field(block, "IO capability")
        auth_req = _extract_field(block, "Authentication requirement")
        key_size = _extract_field(block, "Max encryption key size")
        if outbound:
            record.le_local_io_capability = io_cap or record.le_local_io_capability
            record.le_local_auth_requirement = auth_req or record.le_local_auth_requirement
        else:
            record.le_remote_io_capability = io_cap or record.le_remote_io_capability
            record.le_remote_auth_requirement = auth_req or record.le_remote_auth_requirement
        if key_size is not None:
            try:
                record.le_max_encryption_key_size_bytes = int(key_size)
            except ValueError:
                pass
        record.events_seen.append(
            f"SMP Pairing {'Request' if 'Request' in joined else 'Response'} "
            f"({'local' if outbound else 'remote'})"
        )
    elif "Pairing Failed (0x05)" in joined:
        record.le_pairing_failed_reason = _extract_field(block, "Reason") or record.le_pairing_failed_reason
        record.events_seen.append("SMP Pairing Failed")


def _extract_field(block: list[str], label: str) -> str | None:
    for line in block:
        if line.startswith(f"{label}:"):
            value = line[len(label) + 1 :].strip()
            # Strip a trailing parenthetical hex code, e.g. "DisplayYesNo (0x01)"
            return re.sub(r"\s*\(0x[0-9A-Fa-f]+\)\s*$", "", value)
    return None


def probe_address(snoop_path: str, address: str) -> PairingRecord:
    decoded = decode_snoop(snoop_path)
    return parse_pairing_events(decoded, address)
