"""Verifies the environment is sane: bumble imports and bth imports."""


def test_bth_importable():
    import bth
    assert bth.__version__ == "0.1.0"


def test_bumble_importable():
    import bumble
    import bumble.device  # noqa: F401
    import bumble.link    # noqa: F401
