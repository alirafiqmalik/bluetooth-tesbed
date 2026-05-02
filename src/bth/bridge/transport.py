"""Transport configuration and the CI-safe mock RF medium.

TransportSpec says how a node's HCI controller is reached. In tests we use
TransportSpec.mock() and a shared MockRfMedium (plain bumble LocalLink) so
no physical hardware is required. In production, replace with
TransportSpec.from_string("usb:0"), etc.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from bumble.controller import Controller
from bumble.link import LocalLink


class TransportKind(Enum):
    MOCK = "mock"
    USB = "usb"
    HCI_SOCKET = "hci-socket"
    SERIAL = "serial"


@dataclass(frozen=True)
class TransportSpec:
    kind: TransportKind
    address: str = ""

    @classmethod
    def mock(cls) -> "TransportSpec":
        return cls(kind=TransportKind.MOCK)

    @classmethod
    def from_string(cls, s: str) -> "TransportSpec":
        if s.startswith("usb:"):
            return cls(kind=TransportKind.USB, address=s[4:])
        if s.startswith("hci-socket:"):
            return cls(kind=TransportKind.HCI_SOCKET, address=s[11:])
        if s.startswith("serial:"):
            return cls(kind=TransportKind.SERIAL, address=s[7:])
        raise ValueError(f"unknown transport spec: {s!r}")

    def hci_transport_string(self) -> str:
        """Return the bumble open_transport() string for real-hardware transports.

        Raises ValueError for MOCK specs — those go through MockRfMedium.make_controller().
        """
        if self.kind is TransportKind.MOCK:
            raise ValueError("MOCK transport has no HCI transport string; use MockRfMedium")
        return f"{self.kind.value}:{self.address}"


class MockRfMedium:
    """Shared LocalLink acting as the mock RF channel between virtual devices.

    In CI: create one MockRfMedium, pass it to both the mock peripheral and
    each mock central so they all talk to each other, mimicking real RF.
    """

    def __init__(self) -> None:
        self.link: LocalLink = LocalLink()
        self._controller_count = 0

    def make_controller(self, name: str, address: str | None = None) -> Controller:
        self._controller_count += 1
        kwargs: dict = {"link": self.link}
        if address is not None:
            kwargs["public_address"] = address
        return Controller(name, **kwargs)
