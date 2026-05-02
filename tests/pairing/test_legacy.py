import pytest

from bth.pairing.legacy import LegacyPairing, LegacyPinPolicy


def test_fixed_pin_policy():
    p = LegacyPinPolicy.fixed("0000")
    assert p.pin_for_peer("F0:F0:F0:F0:F0:01") == "0000"


def test_per_peer_policy():
    p = LegacyPinPolicy.per_peer({"F0:F0:F0:F0:F0:01": "1234"})
    assert p.pin_for_peer("F0:F0:F0:F0:F0:01") == "1234"
    assert p.pin_for_peer("F0:F0:F0:F0:F0:02") is None


def test_legacy_pairing_disabled_by_default():
    lp = LegacyPairing(allow=False, pin_policy=LegacyPinPolicy.fixed("0000"))
    assert lp.allow is False


def test_legacy_pairing_can_be_enabled_for_downgrade():
    lp = LegacyPairing(allow=True, pin_policy=LegacyPinPolicy.fixed("0000"))
    assert lp.allow is True
    assert lp.pin_policy.pin_for_peer("any") == "0000"


def test_legacy_pairing_requires_pin_when_allowed():
    with pytest.raises(ValueError, match="pin_policy"):
        LegacyPairing(allow=True, pin_policy=None)  # type: ignore[arg-type]
