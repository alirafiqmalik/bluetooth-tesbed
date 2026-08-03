"""Shared BlueZ D-Bus helpers for the recon and pairing-probe tools.

Talks to bluetoothd directly over D-Bus (via dbus-next, asyncio-based)
instead of scripting the bluetoothctl CLI, which we found unreliable for
this: ANSI escape codes break naive output parsing, backgrounding it in an
interactive shell can leave it job-control-stopped, and there is no clean
way to know when an async operation (like Pair()) has actually finished
versus just been requested.

Uses dbus-next rather than dbus-python: dbus-python was not actually
installed on this machine (a stray namespace directory from an unrelated
package shadowed the name), and dbus-next is a pure-Python, no-native-build
dependency that installs cleanly into a venv without needing a system
package install.
"""
from __future__ import annotations

import asyncio

from dbus_next import BusType, Variant
from dbus_next.aio import MessageBus
from dbus_next.service import ServiceInterface, method

BLUEZ_SERVICE = "org.bluez"
ADAPTER_IFACE = "org.bluez.Adapter1"
DEVICE_IFACE = "org.bluez.Device1"
AGENT_MANAGER_IFACE = "org.bluez.AgentManager1"
AGENT_IFACE = "org.bluez.Agent1"
OBJECT_MANAGER_IFACE = "org.freedesktop.DBus.ObjectManager"
PROPERTIES_IFACE = "org.freedesktop.DBus.Properties"


async def get_bus() -> MessageBus:
    # negotiate_unix_fd=True is required for org.bluez.MediaTransport1.Acquire()'s 'h' (fd)
    # return type to resolve to a real file descriptor rather than failing/returning None --
    # harmless to negotiate even for callers that never pass/receive fds.
    return await MessageBus(bus_type=BusType.SYSTEM, negotiate_unix_fd=True).connect()


async def get_managed_objects(bus: MessageBus) -> dict:
    introspection = await bus.introspect(BLUEZ_SERVICE, "/")
    obj = bus.get_proxy_object(BLUEZ_SERVICE, "/", introspection)
    manager = obj.get_interface(OBJECT_MANAGER_IFACE)
    return await manager.call_get_managed_objects()


def unwrap(value):
    """Recursively unwrap dbus_next Variants into plain Python values."""
    if isinstance(value, Variant):
        return unwrap(value.value)
    if isinstance(value, dict):
        return {k: unwrap(v) for k, v in value.items()}
    if isinstance(value, list):
        return [unwrap(v) for v in value]
    return value


async def find_adapter_path(bus: MessageBus, adapter_name: str = "hci0") -> str:
    objects = await get_managed_objects(bus)
    for path, ifaces in objects.items():
        if ADAPTER_IFACE in ifaces and path.endswith(adapter_name):
            return path
    raise RuntimeError(f"adapter {adapter_name} not found via D-Bus")


def address_to_device_path(adapter_path: str, address: str) -> str:
    return f"{adapter_path}/dev_{address.upper().replace(':', '_')}"


async def find_device_path(bus: MessageBus, address: str, adapter_name: str = "hci0") -> str | None:
    objects = await get_managed_objects(bus)
    target = address.upper()
    for path, ifaces in objects.items():
        dev = ifaces.get(DEVICE_IFACE)
        if dev and str(unwrap(dev.get("Address", Variant("s", "")))).upper() == target and f"/{adapter_name}/" in path:
            return path
    return None


async def get_interface(bus: MessageBus, service: str, path: str, iface_name: str):
    introspection = await bus.introspect(service, path)
    obj = bus.get_proxy_object(service, path, introspection)
    return obj.get_interface(iface_name)


async def device_props(bus: MessageBus, device_path: str) -> dict:
    props_iface = await get_interface(bus, BLUEZ_SERVICE, device_path, PROPERTIES_IFACE)
    raw = await props_iface.call_get_all(DEVICE_IFACE)
    return unwrap(raw)


class AutoAcceptAgent(ServiceInterface):
    """A pairing agent that accepts everything and logs what BlueZ asked it.

    Which agent callback fires (or doesn't) is itself diagnostic signal,
    but the authoritative security-parameter read is still the raw HCI
    IO Capability / User Confirmation exchange captured via btmon and
    parsed separately in btmon_parse.py -- this agent's job is only to
    keep pairing from blocking on real user input and to record what it
    was asked, in order.
    """

    def __init__(self):
        super().__init__(AGENT_IFACE)
        self.events: list[dict] = []

    def _log(self, method_name: str, **kw) -> None:
        self.events.append({"method": method_name, **kw})

    @method()
    def Release(self):
        self._log("Release")

    @method()
    def RequestConfirmation(self, device: "o", passkey: "u"):  # noqa: F821
        self._log("RequestConfirmation", device=str(device), passkey=int(passkey))

    @method()
    def DisplayPasskey(self, device: "o", passkey: "u", entered: "q"):  # noqa: F821
        self._log("DisplayPasskey", device=str(device), passkey=int(passkey))

    @method()
    def RequestPinCode(self, device: "o") -> "s":  # noqa: F821
        self._log("RequestPinCode", device=str(device))
        return "0000"

    @method()
    def RequestPasskey(self, device: "o") -> "u":  # noqa: F821
        self._log("RequestPasskey", device=str(device))
        return 0

    @method()
    def RequestAuthorization(self, device: "o"):  # noqa: F821
        self._log("RequestAuthorization", device=str(device))

    @method()
    def AuthorizeService(self, device: "o", uuid: "s"):  # noqa: F821
        self._log("AuthorizeService", device=str(device), uuid=str(uuid))

    @method()
    def Cancel(self):
        self._log("Cancel")


async def register_agent(
    bus: MessageBus, path: str = "/research/agent", capability: str = "KeyboardDisplay"
) -> AutoAcceptAgent:
    agent = AutoAcceptAgent()
    bus.export(path, agent)
    agent_manager = await get_interface(bus, BLUEZ_SERVICE, "/org/bluez", AGENT_MANAGER_IFACE)
    await agent_manager.call_register_agent(path, capability)
    await agent_manager.call_request_default_agent(path)
    return agent
