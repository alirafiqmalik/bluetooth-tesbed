import pytest

from bth.profiles.hfp import (
    HfpAt,
    ScoToken,
    decode_at,
    decode_sco,
    encode_at,
    encode_sco,
)


def test_at_dial():
    msg = HfpAt(command="ATD", args="+15555550100")
    assert decode_at(encode_at(msg)) == msg


def test_at_answer():
    msg = HfpAt(command="ATA", args="")
    assert decode_at(encode_at(msg)) == msg


def test_at_hangup():
    msg = HfpAt(command="AT+CHUP", args="")
    assert decode_at(encode_at(msg)) == msg


def test_at_round_trip_with_args():
    msg = HfpAt(command="AT+VGS", args="9")
    assert decode_at(encode_at(msg)) == msg


def test_sco_token_round_trip():
    tok = ScoToken(seq=12, source="phone", payload_size_bytes=60)
    assert decode_sco(encode_sco(tok)) == tok


def test_at_decode_invalid_raises():
    with pytest.raises(ValueError):
        decode_at(b"NOT-AT-COMMAND")
