"""Secure Simple Pairing — mode selection.

Given two sides' IO capabilities (and OOB availability), this returns the SSP
mode the BR/EDR spec mandates. Used by the testbed to label pairing events in
the log; bumble itself drives the actual handshake.

Spec reference: Bluetooth Core 5.x, Vol 3, Part C, Section 5.2.2.6 (SSP mode
selection table). Legacy SSP "Out Of Band" mode is selected when either side
has OOB data; otherwise the table maps IO-cap pairs to one of Just Works,
Numeric Comparison, or Passkey Entry.
"""
from __future__ import annotations

from enum import Enum

from bth.nodes.node import IoCapability


class SspMode(Enum):
    JUST_WORKS = "just_works"
    NUMERIC_COMPARISON = "numeric_comparison"
    PASSKEY_ENTRY = "passkey_entry"
    OOB = "oob"


_DISPLAY_CAPABLE = {
    IoCapability.DISPLAY_ONLY, IoCapability.DISPLAY_YES_NO, IoCapability.KEYBOARD_DISPLAY
}
_INPUT_CAPABLE = {IoCapability.KEYBOARD_ONLY, IoCapability.KEYBOARD_DISPLAY}
_YES_NO_CAPABLE = {IoCapability.DISPLAY_YES_NO, IoCapability.KEYBOARD_DISPLAY}


def choose_ssp_mode(init_io: IoCapability, resp_io: IoCapability, *, oob_present: bool) -> SspMode:
    if oob_present:
        return SspMode.OOB

    if (init_io is IoCapability.NO_INPUT_NO_OUTPUT or
            resp_io is IoCapability.NO_INPUT_NO_OUTPUT):
        return SspMode.JUST_WORKS

    init_can_display = init_io in _DISPLAY_CAPABLE
    resp_can_display = resp_io in _DISPLAY_CAPABLE
    init_can_yesno = init_io in _YES_NO_CAPABLE
    resp_can_yesno = resp_io in _YES_NO_CAPABLE
    init_can_input = init_io in _INPUT_CAPABLE
    resp_can_input = resp_io in _INPUT_CAPABLE

    if init_can_display and resp_can_display and init_can_yesno and resp_can_yesno:
        return SspMode.NUMERIC_COMPARISON

    if (init_can_display and resp_can_input) or (init_can_input and resp_can_display):
        return SspMode.PASSKEY_ENTRY

    return SspMode.JUST_WORKS
