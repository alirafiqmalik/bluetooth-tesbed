import pytest

from bth.nodes.node import IoCapability
from bth.pairing.ssp import SspMode, choose_ssp_mode


@pytest.mark.parametrize("init_io,resp_io,expected", [
    (IoCapability.NO_INPUT_NO_OUTPUT, IoCapability.DISPLAY_YES_NO, SspMode.JUST_WORKS),
    (IoCapability.DISPLAY_YES_NO, IoCapability.NO_INPUT_NO_OUTPUT, SspMode.JUST_WORKS),
    (IoCapability.DISPLAY_YES_NO, IoCapability.DISPLAY_YES_NO, SspMode.NUMERIC_COMPARISON),
    (IoCapability.DISPLAY_ONLY, IoCapability.KEYBOARD_ONLY, SspMode.PASSKEY_ENTRY),
    (IoCapability.KEYBOARD_ONLY, IoCapability.DISPLAY_ONLY, SspMode.PASSKEY_ENTRY),
    (IoCapability.KEYBOARD_DISPLAY, IoCapability.KEYBOARD_DISPLAY, SspMode.NUMERIC_COMPARISON),
    (IoCapability.NO_INPUT_NO_OUTPUT, IoCapability.NO_INPUT_NO_OUTPUT, SspMode.JUST_WORKS),
])
def test_choose_ssp_mode_table(init_io, resp_io, expected):
    assert choose_ssp_mode(init_io, resp_io, oob_present=False) == expected


def test_oob_overrides_io_capabilities():
    mode = choose_ssp_mode(
        IoCapability.NO_INPUT_NO_OUTPUT,
        IoCapability.NO_INPUT_NO_OUTPUT,
        oob_present=True,
    )
    assert mode == SspMode.OOB
