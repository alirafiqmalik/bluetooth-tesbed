from bth.profiles.avrcp import AvrcpCommand, AvrcpMessage, encode, decode


def test_avrcp_play():
    m = AvrcpMessage(transaction=1, command=AvrcpCommand.PLAY)
    assert decode(encode(m)) == m


def test_avrcp_pause():
    m = AvrcpMessage(transaction=2, command=AvrcpCommand.PAUSE)
    assert decode(encode(m)) == m


def test_avrcp_next_prev_distinct():
    n = AvrcpMessage(transaction=3, command=AvrcpCommand.NEXT)
    p = AvrcpMessage(transaction=3, command=AvrcpCommand.PREVIOUS)
    assert n != p
