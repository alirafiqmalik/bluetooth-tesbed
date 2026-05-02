from bth.link.protection import ProtectionLevel, ProtectionTracker


def test_default_unprotected():
    t = ProtectionTracker()
    level = t.get(("A", "B"))
    assert level is ProtectionLevel.NONE


def test_pairing_complete_marks_authenticated():
    t = ProtectionTracker()
    t.on_pairing_complete(("A", "B"), authenticated=True)
    t.on_encryption_enabled(("A", "B"))
    assert t.get(("A", "B")) is ProtectionLevel.ENCRYPTED_AUTHENTICATED


def test_pairing_unauthenticated_then_encrypted():
    t = ProtectionTracker()
    t.on_pairing_complete(("A", "B"), authenticated=False)
    t.on_encryption_enabled(("A", "B"))
    assert t.get(("A", "B")) is ProtectionLevel.ENCRYPTED


def test_link_pair_normalization():
    t = ProtectionTracker()
    t.on_pairing_complete(("A", "B"), authenticated=True)
    t.on_encryption_enabled(("A", "B"))
    assert t.get(("B", "A")) is ProtectionLevel.ENCRYPTED_AUTHENTICATED


def test_disconnect_resets_to_none():
    t = ProtectionTracker()
    t.on_pairing_complete(("A", "B"), authenticated=True)
    t.on_encryption_enabled(("A", "B"))
    t.on_disconnect(("A", "B"))
    assert t.get(("A", "B")) is ProtectionLevel.NONE
