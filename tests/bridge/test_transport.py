import pytest

from bth.bridge.transport import MockRfMedium, TransportKind, TransportSpec


def test_mock_spec_factory():
    spec = TransportSpec.mock()
    assert spec.kind is TransportKind.MOCK
    assert spec.address == ""


def test_usb_spec_parsing():
    spec = TransportSpec.from_string("usb:0")
    assert spec.kind is TransportKind.USB
    assert spec.address == "0"


def test_hci_socket_spec_parsing():
    spec = TransportSpec.from_string("hci-socket:hci0")
    assert spec.kind is TransportKind.HCI_SOCKET
    assert spec.address == "hci0"


def test_serial_spec_parsing():
    spec = TransportSpec.from_string("serial:/dev/ttyUSB0")
    assert spec.kind is TransportKind.SERIAL
    assert spec.address == "/dev/ttyUSB0"


def test_unknown_spec_raises():
    with pytest.raises(ValueError, match="unknown transport"):
        TransportSpec.from_string("bluetooth:garbage")


def test_mock_rf_medium_is_local_link():
    from bumble.link import LocalLink
    medium = MockRfMedium()
    assert isinstance(medium.link, LocalLink)


@pytest.mark.asyncio
async def test_mock_rf_medium_can_attach_controller():
    from bumble.controller import Controller
    medium = MockRfMedium()
    ctrl = medium.make_controller("test-ctrl")
    assert isinstance(ctrl, Controller)


def test_transport_spec_equality():
    a = TransportSpec.from_string("usb:1")
    b = TransportSpec.from_string("usb:1")
    c = TransportSpec.from_string("usb:2")
    assert a == b
    assert a != c
