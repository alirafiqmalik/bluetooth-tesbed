from bth.profiles.a2dp import (
    AvdtpCommand,
    AvdtpSignal,
    MediaToken,
    decode_avdtp_signal,
    decode_media_token,
    encode_avdtp_signal,
    encode_media_token,
)


def test_avdtp_signal_round_trip_start():
    sig = AvdtpSignal(transaction=3, command=AvdtpCommand.START, seid=1)
    raw = encode_avdtp_signal(sig)
    assert isinstance(raw, bytes)
    decoded = decode_avdtp_signal(raw)
    assert decoded == sig


def test_avdtp_signal_round_trip_suspend():
    sig = AvdtpSignal(transaction=7, command=AvdtpCommand.SUSPEND, seid=2)
    assert decode_avdtp_signal(encode_avdtp_signal(sig)) == sig


def test_avdtp_command_distinct():
    cmds = {AvdtpCommand.DISCOVER, AvdtpCommand.GET_CAPABILITIES,
            AvdtpCommand.SET_CONFIGURATION, AvdtpCommand.OPEN,
            AvdtpCommand.START, AvdtpCommand.SUSPEND, AvdtpCommand.CLOSE}
    assert len(cmds) == 7


def test_media_token_round_trip():
    tok = MediaToken(seq=42, source="laptop1", payload_size_bytes=672)
    raw = encode_media_token(tok)
    decoded = decode_media_token(raw)
    assert decoded == tok


def test_media_token_is_opaque_to_codec():
    """Spec invariant: media payloads are tagged tokens, not real audio."""
    tok = MediaToken(seq=1, source="phone", payload_size_bytes=1024)
    assert tok.payload_size_bytes == 1024
    raw = encode_media_token(tok)
    assert len(raw) < 64
