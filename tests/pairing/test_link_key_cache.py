import pytest
from bth.pairing.link_key_cache import LinkKeyCache, LinkKeyEntry


def test_empty_cache_no_keys():
    c = LinkKeyCache()
    assert c.get("F0:F0:F0:F0:F0:01") is None
    assert list(c.entries()) == []


def test_store_and_retrieve():
    c = LinkKeyCache()
    key = b"\x01" * 16
    c.put("F0:F0:F0:F0:F0:01", key, key_type="combination")
    entry = c.get("F0:F0:F0:F0:F0:01")
    assert entry is not None
    assert entry.key == key
    assert entry.key_type == "combination"


def test_address_normalization():
    c = LinkKeyCache()
    c.put("f0:f0:f0:f0:f0:01", b"\x02" * 16, key_type="combination")
    assert c.get("F0:F0:F0:F0:F0:01") is not None


def test_remove():
    c = LinkKeyCache()
    c.put("F0:F0:F0:F0:F0:01", b"\x03" * 16, key_type="combination")
    c.remove("F0:F0:F0:F0:F0:01")
    assert c.get("F0:F0:F0:F0:F0:01") is None


def test_partially_primed_factory():
    keys = {
        "F0:F0:F0:F0:F0:10": b"\x10" * 16,
        "F0:F0:F0:F0:F0:11": b"\x11" * 16,
    }
    c = LinkKeyCache.partially_primed(keys, key_type="combination")
    assert c.get("F0:F0:F0:F0:F0:10") is not None
    assert c.get("F0:F0:F0:F0:F0:11") is not None
    assert c.get("F0:F0:F0:F0:F0:99") is None


def test_invalid_key_length_rejected():
    c = LinkKeyCache()
    with pytest.raises(ValueError, match="16 bytes"):
        c.put("F0:F0:F0:F0:F0:01", b"\x00" * 8, key_type="combination")
