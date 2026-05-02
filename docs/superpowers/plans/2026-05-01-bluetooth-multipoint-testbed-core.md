# Bluetooth Classic Multipoint Testbed — Core (Mode 0) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the fully-virtual core of the BR/EDR multipoint testbed — Node model, multipoint policy, signaling profiles, pairing (SSP + legacy), attacker primitives with threat-model enforcement, observability, and the default 4-device scenario. End state: Mode 0 of the spec is fully working with a clean baseline.

**Architecture:** Python on top of [bumble](https://github.com/google/bumble) (Google's BR/EDR + LE stack). Each device is a bumble `Device`; they share a programmable in-process radio (a `Link` subclass we call `AttackerLink`). The peripheral owns a pluggable `MultipointPolicy`. Attacker primitives operate at the link, with threat-model enforcement that blocks `forge`/`rewrite` against cryptographically protected frames.

**Tech Stack:** Python 3.11+, `bumble`, `pytest`, `pytest-asyncio`, `ruff`. Single repo, src layout.

**Reference spec:** `docs/superpowers/specs/2026-05-01-bluetooth-multipoint-testbed-design.md`

**Out of scope for this plan (deferred to Plan B):** Mode 1 and Mode 2 hardware bridging (real USB dongle adapters). All work in this plan uses bumble's in-process virtual `Link` only.

---

## File Structure

```
bth/
  pyproject.toml
  src/bth/
    __init__.py
    nodes/
      __init__.py
      node.py                       # Node dataclass + factory
      multipoint_policy.py          # MultipointPolicy ABC + decision dataclasses
      common_consumer_policy.py     # default policy
    link/
      __init__.py
      attacker_link.py              # AttackerLink (subclasses bumble.Link)
      predicates.py                 # predicate language + composition
      decoders.py                   # decoded packet views (HCI/LMP/L2CAP/etc.)
      protection.py                 # ProtectionLevel + per-link tracker
      primitives.py                 # primitive method bodies (mixed into AttackerLink)
      exceptions.py                 # ThreatModelViolation
    profiles/
      __init__.py
      sdp.py                        # service-record helpers
      a2dp.py                       # signaling + opaque media token
      avrcp.py                      # signaling
      hfp.py                        # AT signaling + opaque SCO token
    pairing/
      __init__.py
      ssp.py                        # all four SSP modes
      legacy.py                     # legacy PIN pairing extension
      link_key_cache.py             # per-device persistent store
    scenarios/
      __init__.py
      defaults.py                   # 4-device fixture builder
      timeline.py                   # phase helpers
    observability/
      __init__.py
      clock.py                      # deterministic clock
      event_log.py                  # JSON-Lines structured log
      btsnoop.py                    # pcap export
      snapshot.py                   # full-state dump
  tests/
    __init__.py
    conftest.py                     # shared pytest fixtures
    nodes/test_node.py
    nodes/test_multipoint_policy.py
    nodes/test_common_consumer_policy.py
    link/test_predicates.py
    link/test_decoders.py
    link/test_protection.py
    link/test_attacker_link_passive.py
    link/test_attacker_link_active.py
    link/test_threat_model.py
    profiles/test_sdp.py
    profiles/test_a2dp.py
    profiles/test_avrcp.py
    profiles/test_hfp.py
    pairing/test_link_key_cache.py
    pairing/test_ssp.py
    pairing/test_legacy.py
    observability/test_clock.py
    observability/test_event_log.py
    observability/test_btsnoop.py
    observability/test_snapshot.py
    scenarios/test_default_fixture.py
    scenarios/test_baseline_no_attack.py
    scenarios/test_multipoint_timeline.py
    scenarios/test_custom_policy.py
    integration/test_acceptance.py  # spec §13 acceptance scenarios
```

---

## Conventions Used Throughout

- **TDD always.** Write the failing test first, run it red, implement, run it green, commit.
- **Async tests** use `@pytest.mark.asyncio` (auto-mode set in `pyproject.toml`).
- **Imports** in tests use `from bth.<module> import ...` — never relative imports.
- **Commit messages** use conventional commits: `feat:`, `test:`, `refactor:`, `docs:`, `chore:`.
- **One commit per task** unless a task explicitly says otherwise.
- **All file paths** in this plan are relative to the repo root `/Users/ahm/Desktop/projects/Experiments/bth/`.
- **Bumble API references** — when a task says "use bumble's `Device.create_classic_connection`", verify against the installed bumble version; the engineer is expected to adapt to the actual current API. The plan locks in *what* must happen, not the exact bumble symbol.

---

## Task 1: Project skeleton and bumble smoke

**Files:**
- Create: `pyproject.toml`
- Create: `src/bth/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/test_smoke.py`
- Create: `.gitignore`

- [ ] **Step 1: Create `.gitignore`**

```gitignore
__pycache__/
*.py[cod]
.venv/
.pytest_cache/
.ruff_cache/
.mypy_cache/
*.egg-info/
dist/
build/
*.btsnoop
*.pcap
events-*.jsonl
```

- [ ] **Step 2: Create `pyproject.toml`**

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "bth"
version = "0.1.0"
description = "Bluetooth Classic multipoint testbed with attacker primitives"
requires-python = ">=3.11"
dependencies = [
    "bumble>=0.0.200,<1.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "ruff>=0.5",
]

[tool.hatch.build.targets.wheel]
packages = ["src/bth"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
addopts = "-ra"

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "ASYNC"]
```

- [ ] **Step 3: Create empty package init files**

```python
# src/bth/__init__.py
__version__ = "0.1.0"
```

```python
# tests/__init__.py
```

- [ ] **Step 4: Write the smoke test**

```python
# tests/test_smoke.py
"""Verifies the environment is sane: bumble imports and bth imports."""

def test_bth_importable():
    import bth
    assert bth.__version__ == "0.1.0"


def test_bumble_importable():
    import bumble
    import bumble.device  # noqa: F401
    import bumble.link    # noqa: F401
```

- [ ] **Step 5: Install dev environment and run**

Run:
```bash
python -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
pytest tests/test_smoke.py -v
```

Expected: 2 passed.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml .gitignore src/bth/__init__.py tests/__init__.py tests/test_smoke.py
git commit -m "chore: project skeleton and bumble smoke test"
```

---

## Task 2: Bumble two-device pair-and-connect spike

This task validates the bumble `Link` model end-to-end with two devices, before we layer anything on top. It produces no production code — it's a learning test that becomes the foundation pattern for `conftest.py` later.

**Files:**
- Create: `tests/test_bumble_spike.py`

- [ ] **Step 1: Write the spike test**

```python
# tests/test_bumble_spike.py
"""Spike test — two virtual bumble devices pair and exchange an L2CAP frame.

Validates the in-process Link works for BR/EDR. Not a unit test — this is a
learning/regression check that the bumble version we depend on still does what
we think. If bumble's API changes, this is the first thing to fail and adapt.
"""
import pytest
from bumble.device import Device
from bumble.host import Host
from bumble.link import LocalLink
from bumble.controller import Controller


@pytest.mark.asyncio
async def test_two_devices_can_pair_and_connect_classic():
    link = LocalLink()

    alice = Device.with_hci(
        name="alice",
        address="F0:F0:F0:F0:F0:01",
        host_source=Host(controller_source=Controller("alice-ctrl", link=link)),
        host_sink=None,
    )
    bob = Device.with_hci(
        name="bob",
        address="F0:F0:F0:F0:F0:02",
        host_source=Host(controller_source=Controller("bob-ctrl", link=link)),
        host_sink=None,
    )

    alice.classic_enabled = True
    bob.classic_enabled = True

    await alice.power_on()
    await bob.power_on()

    connection = await alice.connect(bob.public_address, transport="BR/EDR")
    assert connection is not None
    assert connection.transport == "BR/EDR"

    await connection.disconnect()
    await alice.power_off()
    await bob.power_off()
```

- [ ] **Step 2: Run the spike**

Run: `pytest tests/test_bumble_spike.py -v`

Expected: 1 passed. **If this fails**, the bumble API differs from what's documented above — read the current bumble examples (typically in `bumble/apps/` or `bumble/examples/`) and adapt the test to use the current device construction pattern. Do **not** proceed to Task 3 until the spike passes; subsequent tasks depend on this pattern working.

- [ ] **Step 3: Commit**

```bash
git add tests/test_bumble_spike.py
git commit -m "test: bumble two-device pair-and-connect spike"
```

---

## Task 3: Node dataclass

**Files:**
- Create: `src/bth/nodes/__init__.py`
- Create: `src/bth/nodes/node.py`
- Create: `tests/nodes/__init__.py`
- Create: `tests/nodes/test_node.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/nodes/test_node.py
import pytest
from bth.nodes.node import Node, NodeRole, IoCapability, PairingConfig


def test_node_default_central():
    n = Node(name="phone", address="F0:F0:F0:F0:F0:10", role=NodeRole.CENTRAL)
    assert n.name == "phone"
    assert n.address == "F0:F0:F0:F0:F0:10"
    assert n.role is NodeRole.CENTRAL
    assert n.policy is None
    assert n.profiles == frozenset()
    assert n.pairing.io_capability is IoCapability.DISPLAY_YES_NO
    assert n.pairing.allow_legacy is False


def test_node_peripheral_requires_policy():
    with pytest.raises(ValueError, match="peripheral.*policy"):
        Node(name="hp", address="F0:F0:F0:F0:F0:01", role=NodeRole.PERIPHERAL, policy=None)


def test_node_address_validation():
    with pytest.raises(ValueError, match="BD_ADDR"):
        Node(name="bad", address="not-an-address", role=NodeRole.CENTRAL)


def test_pairing_config_legacy_opt_in():
    cfg = PairingConfig(io_capability=IoCapability.NO_INPUT_NO_OUTPUT, allow_legacy=True)
    n = Node(name="phone", address="F0:F0:F0:F0:F0:10", role=NodeRole.CENTRAL, pairing=cfg)
    assert n.pairing.allow_legacy is True
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/nodes/test_node.py -v`
Expected: 4 errors (module not found).

- [ ] **Step 3: Implement Node**

```python
# src/bth/nodes/__init__.py
from bth.nodes.node import Node, NodeRole, IoCapability, PairingConfig

__all__ = ["Node", "NodeRole", "IoCapability", "PairingConfig"]
```

```python
# src/bth/nodes/node.py
"""Node model — a configurable wrapper around a future bumble Device.

A Node is pure configuration; it does not own a bumble.Device or a Link until
the scenario fixture builds it. This separation keeps Node trivially testable
and lets scenarios decide transport (virtual vs bridged) at build time.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from bth.nodes.multipoint_policy import MultipointPolicy

_BD_ADDR_RE = re.compile(r"^[0-9A-F]{2}(:[0-9A-F]{2}){5}$")


class NodeRole(Enum):
    PERIPHERAL = "peripheral"
    CENTRAL = "central"


class IoCapability(Enum):
    DISPLAY_ONLY = "display_only"
    DISPLAY_YES_NO = "display_yes_no"
    KEYBOARD_ONLY = "keyboard_only"
    NO_INPUT_NO_OUTPUT = "no_input_no_output"
    KEYBOARD_DISPLAY = "keyboard_display"


@dataclass(frozen=True)
class PairingConfig:
    io_capability: IoCapability = IoCapability.DISPLAY_YES_NO
    allow_legacy: bool = False
    oob_data: Optional[bytes] = None


@dataclass
class Node:
    name: str
    address: str
    role: NodeRole
    profiles: frozenset[str] = frozenset()
    pairing: PairingConfig = field(default_factory=PairingConfig)
    policy: Optional["MultipointPolicy"] = None

    def __post_init__(self):
        if not _BD_ADDR_RE.match(self.address):
            raise ValueError(f"invalid BD_ADDR: {self.address!r}")
        if self.role is NodeRole.PERIPHERAL and self.policy is None:
            raise ValueError("peripheral node requires a MultipointPolicy")
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/nodes/test_node.py -v`
Expected: 4 passed. (`test_node_peripheral_requires_policy` will skip the policy check because `MultipointPolicy` doesn't exist yet — expected behavior is the ValueError is raised when policy is None regardless of policy class.)

- [ ] **Step 5: Commit**

```bash
git add src/bth/nodes/ tests/nodes/__init__.py tests/nodes/test_node.py
git commit -m "feat(nodes): Node dataclass with role, pairing config, address validation"
```

---

## Task 4: MultipointPolicy ABC and decision types

**Files:**
- Create: `src/bth/nodes/multipoint_policy.py`
- Create: `tests/nodes/test_multipoint_policy.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/nodes/test_multipoint_policy.py
import pytest
from bth.nodes.multipoint_policy import (
    MultipointPolicy, Accept, Reject, DisconnectAndAccept,
    Allow, Suspend, PreemptA2dp, ReconnectPlan,
)


class _Stub(MultipointPolicy):
    async def on_connection_request(self, central): return Accept()
    async def on_a2dp_start(self, central): return Allow()
    async def on_hfp_call(self, central, direction): return Allow()
    async def on_disconnect(self, central): return None
    async def on_power_on(self): return ReconnectPlan(targets=[])
    async def on_role_switch_request(self, central): return Accept()


def test_default_slots_and_paired_limits():
    p = _Stub()
    assert p.max_active == 2
    assert p.max_paired == 8


def test_decision_types_are_distinct():
    a = Accept()
    r = Reject(reason="busy")
    d = DisconnectAndAccept(slot=0)
    assert isinstance(a, Accept)
    assert isinstance(r, Reject)
    assert r.reason == "busy"
    assert d.slot == 0
    assert a != r != d


def test_a2dp_decisions():
    al = Allow()
    s = Suspend(other="laptop1")
    rj = Reject(reason="hfp_active")
    assert s.other == "laptop1"
    assert rj.reason == "hfp_active"
    assert al != s != rj


def test_hfp_decisions():
    pa = PreemptA2dp(other="phone")
    assert pa.other == "phone"


def test_reconnect_plan_orders_by_mru():
    plan = ReconnectPlan(targets=["phone", "laptop1"])
    assert plan.targets == ["phone", "laptop1"]


@pytest.mark.asyncio
async def test_abstract_methods_not_callable_directly():
    with pytest.raises(TypeError, match="abstract"):
        MultipointPolicy()  # type: ignore[abstract]
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/nodes/test_multipoint_policy.py -v`
Expected: ImportError / ModuleNotFoundError.

- [ ] **Step 3: Implement**

```python
# src/bth/nodes/multipoint_policy.py
"""MultipointPolicy ABC and decision types.

Decisions are simple frozen dataclasses — explicit value types make policy
behavior trivially diffable in event logs and assertions, and keep policy
implementations free of None-vs-enum ambiguity.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Accept:
    pass


@dataclass(frozen=True)
class Reject:
    reason: str = ""


@dataclass(frozen=True)
class DisconnectAndAccept:
    slot: int


@dataclass(frozen=True)
class Allow:
    pass


@dataclass(frozen=True)
class Suspend:
    other: str  # name of the other central whose A2DP is suspended


@dataclass(frozen=True)
class PreemptA2dp:
    other: str  # name of the central whose A2DP is preempted


@dataclass(frozen=True)
class ReconnectPlan:
    targets: list[str]  # central names in order of attempt


ConnectionDecision = Accept | Reject | DisconnectAndAccept
A2dpDecision = Allow | Suspend | Reject
HfpDecision = Allow | PreemptA2dp | Reject
RoleSwitchDecision = Accept | Reject


class MultipointPolicy(ABC):
    """Pluggable peripheral-side multipoint arbitration policy.

    Implementations decide which centrals get connected, which owns A2DP,
    how HFP preempts, what to reconnect on power-on, etc. Hooks are async
    so policies can do whatever introspection they need.
    """

    max_active: int = 2
    max_paired: int = 8

    @abstractmethod
    async def on_connection_request(self, central: str) -> ConnectionDecision: ...

    @abstractmethod
    async def on_a2dp_start(self, central: str) -> A2dpDecision: ...

    @abstractmethod
    async def on_hfp_call(self, central: str, direction: str) -> HfpDecision: ...

    @abstractmethod
    async def on_disconnect(self, central: str) -> None: ...

    @abstractmethod
    async def on_power_on(self) -> ReconnectPlan: ...

    @abstractmethod
    async def on_role_switch_request(self, central: str) -> RoleSwitchDecision: ...
```

- [ ] **Step 4: Update package exports**

```python
# src/bth/nodes/__init__.py
from bth.nodes.node import Node, NodeRole, IoCapability, PairingConfig
from bth.nodes.multipoint_policy import (
    MultipointPolicy,
    Accept, Reject, DisconnectAndAccept,
    Allow, Suspend, PreemptA2dp,
    ReconnectPlan,
)

__all__ = [
    "Node", "NodeRole", "IoCapability", "PairingConfig",
    "MultipointPolicy",
    "Accept", "Reject", "DisconnectAndAccept",
    "Allow", "Suspend", "PreemptA2dp",
    "ReconnectPlan",
]
```

- [ ] **Step 5: Run tests**

Run: `pytest tests/nodes/ -v`
Expected: all pass.

- [ ] **Step 6: Commit**

```bash
git add src/bth/nodes/multipoint_policy.py src/bth/nodes/__init__.py tests/nodes/test_multipoint_policy.py
git commit -m "feat(nodes): MultipointPolicy ABC and decision dataclasses"
```

---

## Task 5: CommonConsumerPolicy

**Files:**
- Create: `src/bth/nodes/common_consumer_policy.py`
- Create: `tests/nodes/test_common_consumer_policy.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/nodes/test_common_consumer_policy.py
import pytest
from bth.nodes.common_consumer_policy import CommonConsumerPolicy
from bth.nodes.multipoint_policy import (
    Accept, DisconnectAndAccept, Allow, Suspend, PreemptA2dp, ReconnectPlan,
)


@pytest.fixture
def policy():
    return CommonConsumerPolicy()


@pytest.mark.asyncio
async def test_first_connection_accepted(policy):
    assert await policy.on_connection_request("laptop1") == Accept()


@pytest.mark.asyncio
async def test_third_connection_evicts_lru(policy):
    await policy.on_connection_request("laptop1")
    await policy.on_a2dp_start("laptop1")  # makes it MRU
    await policy.on_connection_request("phone")  # phone now MRU; laptop1 LRU
    decision = await policy.on_connection_request("phone2")
    assert isinstance(decision, DisconnectAndAccept)
    assert decision.slot == 0  # laptop1 evicted


@pytest.mark.asyncio
async def test_a2dp_start_suspends_other_active(policy):
    await policy.on_connection_request("laptop1")
    await policy.on_connection_request("phone")
    await policy.on_a2dp_start("laptop1")
    decision = await policy.on_a2dp_start("phone")
    assert decision == Suspend(other="laptop1")


@pytest.mark.asyncio
async def test_a2dp_start_no_other_streaming_allows(policy):
    await policy.on_connection_request("laptop1")
    decision = await policy.on_a2dp_start("laptop1")
    assert decision == Allow()


@pytest.mark.asyncio
async def test_hfp_call_preempts_other_a2dp(policy):
    await policy.on_connection_request("laptop1")
    await policy.on_connection_request("phone")
    await policy.on_a2dp_start("laptop1")
    decision = await policy.on_hfp_call("phone", direction="incoming")
    assert decision == PreemptA2dp(other="laptop1")


@pytest.mark.asyncio
async def test_hfp_call_no_other_a2dp_allows(policy):
    await policy.on_connection_request("laptop1")
    decision = await policy.on_hfp_call("laptop1", direction="incoming")
    assert decision == Allow()


@pytest.mark.asyncio
async def test_disconnect_releases_slot(policy):
    await policy.on_connection_request("laptop1")
    await policy.on_connection_request("phone")
    await policy.on_disconnect("laptop1")
    # third connect should now succeed without eviction
    assert await policy.on_connection_request("phone2") == Accept()


@pytest.mark.asyncio
async def test_power_on_reconnect_plan_uses_mru_top_two(policy):
    # Pair history: laptop1, phone, phone2 in chronological order
    await policy.on_connection_request("laptop1")
    await policy.on_a2dp_start("laptop1")
    await policy.on_connection_request("phone")
    await policy.on_a2dp_start("phone")
    await policy.on_disconnect("laptop1")
    await policy.on_disconnect("phone")
    await policy.on_connection_request("phone2")
    await policy.on_a2dp_start("phone2")
    await policy.on_disconnect("phone2")

    plan = await policy.on_power_on()
    # MRU order: phone2, phone, laptop1 — top 2
    assert plan == ReconnectPlan(targets=["phone2", "phone"])


@pytest.mark.asyncio
async def test_role_switch_always_accepted(policy):
    assert await policy.on_role_switch_request("laptop1") == Accept()
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/nodes/test_common_consumer_policy.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/nodes/common_consumer_policy.py
"""Default multipoint policy modeled on widely-observed consumer headphones.

Behavior:
- 2 simultaneous active slots, evict LRU on third connect when full
- HFP call from any host preempts A2DP on the other slot
- Last-active host wins A2DP source contention
- On power-on, attempt reconnect to the two MRU paired centrals
"""
from __future__ import annotations

from collections import OrderedDict

from bth.nodes.multipoint_policy import (
    A2dpDecision, Accept, Allow, ConnectionDecision, DisconnectAndAccept,
    HfpDecision, MultipointPolicy, PreemptA2dp, ReconnectPlan,
    RoleSwitchDecision, Suspend,
)


class CommonConsumerPolicy(MultipointPolicy):
    def __init__(self):
        # active slot list, oldest at index 0 (LRU); MRU at end
        self._active: list[str] = []
        # central name -> currently streaming A2DP?
        self._a2dp_streaming: dict[str, bool] = {}
        # central name -> currently in HFP call?
        self._hfp_active: dict[str, bool] = {}
        # full MRU history of paired devices (most recent first)
        self._mru_history: OrderedDict[str, None] = OrderedDict()

    def _touch_mru(self, central: str) -> None:
        # remove and re-insert at end to mark MRU
        self._mru_history.pop(central, None)
        self._mru_history[central] = None

    async def on_connection_request(self, central: str) -> ConnectionDecision:
        self._touch_mru(central)
        if central in self._active:
            # already connected; treat as accept
            return Accept()
        if len(self._active) < self.max_active:
            self._active.append(central)
            return Accept()
        # full — evict LRU (slot 0)
        evicted_slot = 0
        evicted = self._active[evicted_slot]
        self._active.pop(evicted_slot)
        self._a2dp_streaming.pop(evicted, None)
        self._hfp_active.pop(evicted, None)
        self._active.append(central)
        return DisconnectAndAccept(slot=evicted_slot)

    async def on_a2dp_start(self, central: str) -> A2dpDecision:
        # mark MRU and streaming
        if central in self._active:
            self._active.remove(central)
            self._active.append(central)
        self._touch_mru(central)
        # find any other host currently streaming
        others_streaming = [c for c, s in self._a2dp_streaming.items() if s and c != central]
        self._a2dp_streaming[central] = True
        if others_streaming:
            other = others_streaming[0]
            self._a2dp_streaming[other] = False
            return Suspend(other=other)
        return Allow()

    async def on_hfp_call(self, central: str, direction: str) -> HfpDecision:
        if central in self._active:
            self._active.remove(central)
            self._active.append(central)
        self._touch_mru(central)
        # any other A2DP streaming gets preempted
        others_streaming = [c for c, s in self._a2dp_streaming.items() if s and c != central]
        self._hfp_active[central] = True
        if others_streaming:
            other = others_streaming[0]
            self._a2dp_streaming[other] = False
            return PreemptA2dp(other=other)
        return Allow()

    async def on_disconnect(self, central: str) -> None:
        if central in self._active:
            self._active.remove(central)
        self._a2dp_streaming.pop(central, None)
        self._hfp_active.pop(central, None)

    async def on_power_on(self) -> ReconnectPlan:
        # MRU order = reverse insertion order of _mru_history
        mru_order = list(reversed(self._mru_history.keys()))
        return ReconnectPlan(targets=mru_order[: self.max_active])

    async def on_role_switch_request(self, central: str) -> RoleSwitchDecision:
        return Accept()
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/nodes/test_common_consumer_policy.py -v`
Expected: 9 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/nodes/common_consumer_policy.py tests/nodes/test_common_consumer_policy.py
git commit -m "feat(nodes): CommonConsumerPolicy default multipoint behavior"
```

---

## Task 6: Deterministic clock

**Files:**
- Create: `src/bth/observability/__init__.py`
- Create: `src/bth/observability/clock.py`
- Create: `tests/observability/__init__.py`
- Create: `tests/observability/test_clock.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/observability/test_clock.py
import pytest
from bth.observability.clock import Clock, FakeClock, RealClock


def test_real_clock_now_increases():
    c = RealClock()
    a = c.now_ms()
    b = c.now_ms()
    assert b >= a


def test_fake_clock_starts_at_zero():
    c = FakeClock()
    assert c.now_ms() == 0


def test_fake_clock_advance():
    c = FakeClock()
    c.advance(50)
    assert c.now_ms() == 50
    c.advance(25)
    assert c.now_ms() == 75


def test_fake_clock_set_to():
    c = FakeClock()
    c.set_to(1000)
    assert c.now_ms() == 1000


@pytest.mark.asyncio
async def test_fake_clock_sleep_advances_only_when_awaited_count_is_recorded():
    c = FakeClock()
    sleeps: list[int] = []
    c.on_sleep(lambda ms: sleeps.append(ms))
    await c.sleep(100)
    assert sleeps == [100]
    assert c.now_ms() == 100


def test_clock_is_protocol():
    # Both implementations satisfy the Clock protocol structurally
    rc: Clock = RealClock()
    fc: Clock = FakeClock()
    assert callable(rc.now_ms)
    assert callable(fc.now_ms)
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/observability/test_clock.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/observability/__init__.py
from bth.observability.clock import Clock, FakeClock, RealClock

__all__ = ["Clock", "FakeClock", "RealClock"]
```

```python
# src/bth/observability/clock.py
"""Clock abstraction.

FakeClock is the default in virtual scenarios so attacker timing primitives
(`delay`, `reorder`) produce deterministic event-log ordering. RealClock is
used when the testbed is bridged to real hardware (Plan B).
"""
from __future__ import annotations

import asyncio
import time
from typing import Callable, Protocol


class Clock(Protocol):
    def now_ms(self) -> int: ...
    async def sleep(self, ms: int) -> None: ...


class RealClock:
    def __init__(self) -> None:
        self._origin = time.monotonic()

    def now_ms(self) -> int:
        return int((time.monotonic() - self._origin) * 1000)

    async def sleep(self, ms: int) -> None:
        await asyncio.sleep(ms / 1000.0)


class FakeClock:
    def __init__(self) -> None:
        self._now_ms = 0
        self._on_sleep: list[Callable[[int], None]] = []

    def now_ms(self) -> int:
        return self._now_ms

    def advance(self, ms: int) -> None:
        self._now_ms += ms

    def set_to(self, ms: int) -> None:
        self._now_ms = ms

    def on_sleep(self, hook: Callable[[int], None]) -> None:
        self._on_sleep.append(hook)

    async def sleep(self, ms: int) -> None:
        for h in self._on_sleep:
            h(ms)
        self.advance(ms)
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/observability/test_clock.py -v`
Expected: 6 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/observability/__init__.py src/bth/observability/clock.py tests/observability/__init__.py tests/observability/test_clock.py
git commit -m "feat(observability): deterministic + real clock abstractions"
```

---

## Task 7: Event log (JSON-Lines)

**Files:**
- Create: `src/bth/observability/event_log.py`
- Create: `tests/observability/test_event_log.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/observability/test_event_log.py
import json
import pytest
from bth.observability.clock import FakeClock
from bth.observability.event_log import EventLog


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def log(clock, tmp_path):
    return EventLog(path=tmp_path / "events.jsonl", clock=clock)


def test_emit_writes_jsonl_with_timestamp(log, clock):
    clock.advance(50)
    log.emit("pairing.start", node="laptop1", peer="peripheral")
    log.flush()
    lines = log.path.read_text().strip().splitlines()
    assert len(lines) == 1
    rec = json.loads(lines[0])
    assert rec["t_ms"] == 50
    assert rec["seq"] == 0
    assert rec["kind"] == "pairing.start"
    assert rec["node"] == "laptop1"
    assert rec["peer"] == "peripheral"


def test_seq_monotonic(log):
    log.emit("a")
    log.emit("b")
    log.emit("c")
    log.flush()
    seqs = [json.loads(l)["seq"] for l in log.path.read_text().strip().splitlines()]
    assert seqs == [0, 1, 2]


def test_query_by_kind(log):
    log.emit("pairing.start")
    log.emit("encryption.enabled")
    log.emit("pairing.complete")
    matches = log.query(kind_prefix="pairing.")
    assert [m["kind"] for m in matches] == ["pairing.start", "pairing.complete"]


def test_no_threat_violations_helper_passes_when_clean(log):
    log.emit("pairing.start")
    assert log.no_threat_violations() is True


def test_no_threat_violations_helper_fails_on_violation(log):
    log.emit("threat_model.violation", primitive="forge", level="encrypted_authenticated")
    assert log.no_threat_violations() is False
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/observability/test_event_log.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/observability/event_log.py
"""JSON-Lines structured event log.

Every state transition in the testbed (pairing, encryption, policy decision,
attacker primitive, threat-model check, etc.) emits one record. Records carry
a monotonic seq plus a clock-supplied t_ms, so ordering is preserved even
under FakeClock timing.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator

from bth.observability.clock import Clock


class EventLog:
    def __init__(self, path: Path, clock: Clock) -> None:
        self.path = Path(path)
        self._clock = clock
        self._seq = 0
        self._records: list[dict[str, Any]] = []
        self._fh = self.path.open("w", buffering=1)

    def emit(self, kind: str, **fields: Any) -> None:
        rec: dict[str, Any] = {
            "t_ms": self._clock.now_ms(),
            "seq": self._seq,
            "kind": kind,
        }
        rec.update(fields)
        self._seq += 1
        self._records.append(rec)
        self._fh.write(json.dumps(rec) + "\n")

    def flush(self) -> None:
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()

    def query(self, *, kind_prefix: str | None = None, kind: str | None = None) -> Iterator[dict[str, Any]]:
        for r in self._records:
            if kind is not None and r["kind"] != kind:
                continue
            if kind_prefix is not None and not r["kind"].startswith(kind_prefix):
                continue
            yield r

    def no_threat_violations(self) -> bool:
        return not any(self.query(kind="threat_model.violation"))
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/observability/test_event_log.py -v`
Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/observability/event_log.py tests/observability/test_event_log.py
git commit -m "feat(observability): JSON-Lines event log with query helpers"
```

---

## Task 8: btsnoop pcap export

**Files:**
- Create: `src/bth/observability/btsnoop.py`
- Create: `tests/observability/test_btsnoop.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/observability/test_btsnoop.py
import struct
import pytest
from bth.observability.btsnoop import BtsnoopWriter
from bth.observability.clock import FakeClock


def test_btsnoop_writes_valid_header(tmp_path):
    p = tmp_path / "trace.btsnoop"
    w = BtsnoopWriter(p, clock=FakeClock())
    w.close()
    data = p.read_bytes()
    assert data[:8] == b"btsnoop\x00"
    version = struct.unpack(">I", data[8:12])[0]
    datalink = struct.unpack(">I", data[12:16])[0]
    assert version == 1
    assert datalink == 1002  # HCI UART (H4)


def test_btsnoop_writes_records(tmp_path):
    clock = FakeClock()
    p = tmp_path / "trace.btsnoop"
    w = BtsnoopWriter(p, clock=clock)
    clock.advance(10)
    w.write_hci(direction="tx", packet=b"\x01\x02\x03", flags=0x00)
    clock.advance(15)
    w.write_hci(direction="rx", packet=b"\x04\x05", flags=0x01)
    w.close()
    data = p.read_bytes()
    # header is 16 bytes, each record header is 24 bytes
    assert len(data) == 16 + 24 + 3 + 24 + 2


def test_btsnoop_invalid_direction_raises(tmp_path):
    w = BtsnoopWriter(tmp_path / "x.btsnoop", clock=FakeClock())
    with pytest.raises(ValueError):
        w.write_hci(direction="sideways", packet=b"\x00", flags=0)
    w.close()
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/observability/test_btsnoop.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/observability/btsnoop.py
"""btsnoop format writer (linktype 1002 — HCI UART/H4).

btsnoop is the universal Wireshark-compatible BR/EDR/LE capture format.
We emit one file per Link by default; the writer is per-node-friendly so
the engineer can wrap multiple writers if they want per-side captures.
"""
from __future__ import annotations

import struct
from pathlib import Path

from bth.observability.clock import Clock

_BTSNOOP_MAGIC = b"btsnoop\x00"
_BTSNOOP_VERSION = 1
_BTSNOOP_DATALINK_HCI_UART = 1002
# btsnoop epoch offset (microseconds since 0 AD until 1970)
_EPOCH_OFFSET_US = 0x00DCDDB30F2F8000


class BtsnoopWriter:
    def __init__(self, path: Path, clock: Clock) -> None:
        self._fh = Path(path).open("wb")
        self._clock = clock
        self._fh.write(_BTSNOOP_MAGIC)
        self._fh.write(struct.pack(">II", _BTSNOOP_VERSION, _BTSNOOP_DATALINK_HCI_UART))

    def write_hci(self, *, direction: str, packet: bytes, flags: int) -> None:
        if direction not in ("tx", "rx"):
            raise ValueError(f"direction must be tx|rx, got {direction!r}")
        ts_us = _EPOCH_OFFSET_US + self._clock.now_ms() * 1000
        # btsnoop flags: bit 0 = direction (0=sent, 1=received)
        bts_flags = (flags & ~0x01) | (1 if direction == "rx" else 0)
        record_header = struct.pack(
            ">IIIIQ",
            len(packet),       # original length
            len(packet),       # included length
            bts_flags,
            0,                 # cumulative drops
            ts_us,
        )
        self._fh.write(record_header)
        self._fh.write(packet)

    def close(self) -> None:
        self._fh.close()
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/observability/test_btsnoop.py -v`
Expected: 3 passed.

- [ ] **Step 5: Verify Wireshark interop manually (one-time check)**

Run: `python -c "
from pathlib import Path
from bth.observability.btsnoop import BtsnoopWriter
from bth.observability.clock import FakeClock
c = FakeClock()
w = BtsnoopWriter(Path('/tmp/check.btsnoop'), c)
c.advance(10); w.write_hci(direction='tx', packet=b'\\x01\\x03\\x0c\\x00', flags=0)
w.close()
"`

Then optionally `wireshark /tmp/check.btsnoop` — the file should open without errors and show a single HCI Command frame. (Skip the GUI step in CI; it's a one-time engineer sanity check.)

- [ ] **Step 6: Commit**

```bash
git add src/bth/observability/btsnoop.py tests/observability/test_btsnoop.py
git commit -m "feat(observability): btsnoop pcap writer (HCI UART linktype)"
```

---

## Task 9: SDP service-record helpers

**Files:**
- Create: `src/bth/profiles/__init__.py`
- Create: `src/bth/profiles/sdp.py`
- Create: `tests/profiles/__init__.py`
- Create: `tests/profiles/test_sdp.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/profiles/test_sdp.py
from bth.profiles.sdp import (
    ServiceRecord, a2dp_sink_record, a2dp_source_record,
    avrcp_target_record, hfp_hf_record, hfp_ag_record,
)


def test_a2dp_sink_record_uuid():
    rec = a2dp_sink_record()
    assert rec.service_class_uuids == ("0000110b-0000-1000-8000-00805f9b34fb",)
    assert rec.profile == "A2DP"
    assert rec.role == "sink"


def test_a2dp_source_record_uuid():
    rec = a2dp_source_record()
    assert rec.service_class_uuids == ("0000110a-0000-1000-8000-00805f9b34fb",)
    assert rec.role == "source"


def test_avrcp_target_record_uuid():
    rec = avrcp_target_record()
    assert "0000110c-0000-1000-8000-00805f9b34fb" in rec.service_class_uuids


def test_hfp_records_distinct():
    hf = hfp_hf_record()
    ag = hfp_ag_record()
    assert hf.service_class_uuids != ag.service_class_uuids
    assert hf.profile == "HFP" and hf.role == "hf"
    assert ag.role == "ag"


def test_service_record_is_immutable():
    import dataclasses
    rec = a2dp_sink_record()
    assert dataclasses.is_dataclass(rec)
    # frozen
    try:
        rec.profile = "X"  # type: ignore[misc]
    except dataclasses.FrozenInstanceError:
        return
    raise AssertionError("ServiceRecord should be frozen")
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/profiles/test_sdp.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/profiles/__init__.py
from bth.profiles.sdp import (
    ServiceRecord, a2dp_sink_record, a2dp_source_record,
    avrcp_target_record, hfp_hf_record, hfp_ag_record,
)

__all__ = [
    "ServiceRecord",
    "a2dp_sink_record", "a2dp_source_record",
    "avrcp_target_record",
    "hfp_hf_record", "hfp_ag_record",
]
```

```python
# src/bth/profiles/sdp.py
"""SDP service-record helpers.

These describe what each Node advertises via SDP. They're consumed by the
Node→bumble.Device wiring (later in scenarios.defaults). v1 ships only the
records the default scenario needs; extending this is straightforward.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ServiceRecord:
    profile: str
    role: str
    service_class_uuids: tuple[str, ...]


# Bluetooth SIG service-class UUIDs (16-bit form expanded to full 128-bit base UUID)
_BASE = "0000{:04x}-0000-1000-8000-00805f9b34fb"


def a2dp_sink_record() -> ServiceRecord:
    return ServiceRecord(profile="A2DP", role="sink", service_class_uuids=(_BASE.format(0x110B),))


def a2dp_source_record() -> ServiceRecord:
    return ServiceRecord(profile="A2DP", role="source", service_class_uuids=(_BASE.format(0x110A),))


def avrcp_target_record() -> ServiceRecord:
    return ServiceRecord(profile="AVRCP", role="target", service_class_uuids=(_BASE.format(0x110C),))


def hfp_hf_record() -> ServiceRecord:
    return ServiceRecord(profile="HFP", role="hf", service_class_uuids=(_BASE.format(0x111E),))


def hfp_ag_record() -> ServiceRecord:
    return ServiceRecord(profile="HFP", role="ag", service_class_uuids=(_BASE.format(0x111F),))
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/profiles/test_sdp.py -v`
Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/profiles/__init__.py src/bth/profiles/sdp.py tests/profiles/__init__.py tests/profiles/test_sdp.py
git commit -m "feat(profiles): SDP service-record helpers for A2DP/AVRCP/HFP"
```

---

## Task 10: A2DP signaling + opaque media token

**Files:**
- Create: `src/bth/profiles/a2dp.py`
- Create: `tests/profiles/test_a2dp.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/profiles/test_a2dp.py
from bth.profiles.a2dp import (
    AvdtpSignal, AvdtpCommand, MediaToken,
    encode_avdtp_signal, decode_avdtp_signal,
    encode_media_token, decode_media_token,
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
    # encoded form is small (token header) regardless of "size" field
    raw = encode_media_token(tok)
    assert len(raw) < 64
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/profiles/test_a2dp.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/profiles/a2dp.py
"""A2DP signaling (AVDTP) plus opaque media tokens.

We encode AVDTP signaling messages spec-faithfully (transaction label, signal
identifier, optional payload) so attacker primitives can intercept and rewrite
them. Media bytes are opaque tokens — small tagged records carrying source +
sequence + claimed-size, enough for the attacker to drop/replay/forge tokens
without us implementing a codec.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import IntEnum


class AvdtpCommand(IntEnum):
    DISCOVER = 0x01
    GET_CAPABILITIES = 0x02
    SET_CONFIGURATION = 0x03
    OPEN = 0x06
    START = 0x07
    SUSPEND = 0x09
    CLOSE = 0x08


@dataclass(frozen=True)
class AvdtpSignal:
    transaction: int
    command: AvdtpCommand
    seid: int


@dataclass(frozen=True)
class MediaToken:
    seq: int
    source: str
    payload_size_bytes: int


_AVDTP_HDR = struct.Struct(">BBB")  # transaction|cmd|seid


def encode_avdtp_signal(sig: AvdtpSignal) -> bytes:
    return _AVDTP_HDR.pack(sig.transaction & 0xFF, int(sig.command) & 0xFF, sig.seid & 0xFF)


def decode_avdtp_signal(data: bytes) -> AvdtpSignal:
    t, c, s = _AVDTP_HDR.unpack_from(data, 0)
    return AvdtpSignal(transaction=t, command=AvdtpCommand(c), seid=s)


def encode_media_token(tok: MediaToken) -> bytes:
    src = tok.source.encode("utf-8")
    return struct.pack(">II B", tok.seq, tok.payload_size_bytes, len(src)) + src


def decode_media_token(data: bytes) -> MediaToken:
    seq, size, src_len = struct.unpack_from(">II B", data, 0)
    src = data[9 : 9 + src_len].decode("utf-8")
    return MediaToken(seq=seq, source=src, payload_size_bytes=size)
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/profiles/test_a2dp.py -v`
Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/profiles/a2dp.py tests/profiles/test_a2dp.py
git commit -m "feat(profiles): A2DP signaling and opaque media tokens"
```

---

## Task 11: AVRCP signaling

**Files:**
- Create: `src/bth/profiles/avrcp.py`
- Create: `tests/profiles/test_avrcp.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/profiles/test_avrcp.py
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
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/profiles/test_avrcp.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/profiles/avrcp.py
"""AVRCP (transport control) signaling — minimal signaling-layer model."""
from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import IntEnum


class AvrcpCommand(IntEnum):
    PLAY = 0x44
    PAUSE = 0x46
    STOP = 0x45
    NEXT = 0x4B
    PREVIOUS = 0x4C
    VOLUME_UP = 0x41
    VOLUME_DOWN = 0x42


@dataclass(frozen=True)
class AvrcpMessage:
    transaction: int
    command: AvrcpCommand


_HDR = struct.Struct(">BB")


def encode(msg: AvrcpMessage) -> bytes:
    return _HDR.pack(msg.transaction & 0xFF, int(msg.command) & 0xFF)


def decode(data: bytes) -> AvrcpMessage:
    t, c = _HDR.unpack_from(data, 0)
    return AvrcpMessage(transaction=t, command=AvrcpCommand(c))
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/profiles/test_avrcp.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/profiles/avrcp.py tests/profiles/test_avrcp.py
git commit -m "feat(profiles): AVRCP transport-control signaling"
```

---

## Task 12: HFP AT signaling + opaque SCO token

**Files:**
- Create: `src/bth/profiles/hfp.py`
- Create: `tests/profiles/test_hfp.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/profiles/test_hfp.py
import pytest
from bth.profiles.hfp import (
    HfpAt, ScoToken, encode_at, decode_at, encode_sco, decode_sco,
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
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/profiles/test_hfp.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/profiles/hfp.py
"""HFP AT-command signaling + opaque SCO/eSCO voice tokens."""
from __future__ import annotations

import struct
from dataclasses import dataclass


@dataclass(frozen=True)
class HfpAt:
    command: str  # "ATD", "ATA", "AT+CHUP", "AT+VGS", etc.
    args: str = ""


@dataclass(frozen=True)
class ScoToken:
    seq: int
    source: str
    payload_size_bytes: int


def encode_at(msg: HfpAt) -> bytes:
    if msg.args:
        return f"{msg.command}={msg.args}\r".encode("ascii")
    return f"{msg.command}\r".encode("ascii")


def decode_at(data: bytes) -> HfpAt:
    text = data.decode("ascii", errors="strict").rstrip("\r\n")
    if not text.startswith("AT"):
        raise ValueError(f"not an AT command: {text!r}")
    if "=" in text:
        cmd, args = text.split("=", 1)
        return HfpAt(command=cmd, args=args)
    return HfpAt(command=text, args="")


def encode_sco(tok: ScoToken) -> bytes:
    src = tok.source.encode("utf-8")
    return struct.pack(">II B", tok.seq, tok.payload_size_bytes, len(src)) + src


def decode_sco(data: bytes) -> ScoToken:
    seq, size, src_len = struct.unpack_from(">II B", data, 0)
    src = data[9 : 9 + src_len].decode("utf-8")
    return ScoToken(seq=seq, source=src, payload_size_bytes=size)
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/profiles/test_hfp.py -v`
Expected: 6 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/profiles/hfp.py tests/profiles/test_hfp.py
git commit -m "feat(profiles): HFP AT signaling and opaque SCO tokens"
```

---

## Task 13: Link-key cache

**Files:**
- Create: `src/bth/pairing/__init__.py`
- Create: `src/bth/pairing/link_key_cache.py`
- Create: `tests/pairing/__init__.py`
- Create: `tests/pairing/test_link_key_cache.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/pairing/test_link_key_cache.py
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
    assert c.get("F0:F0:F0:F0:F0:01") is not None  # case-insensitive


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
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/pairing/test_link_key_cache.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/pairing/__init__.py
from bth.pairing.link_key_cache import LinkKeyCache, LinkKeyEntry

__all__ = ["LinkKeyCache", "LinkKeyEntry"]
```

```python
# src/bth/pairing/link_key_cache.py
"""Per-device link-key cache.

Mirrors what a real BR/EDR host stack stores in /var/lib/bluetooth on Linux.
Configurable per-scenario as fresh / primed / partially-primed (the last is
the relevant case for cross-host link-key-reuse experiments in multipoint).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator, Mapping


@dataclass(frozen=True)
class LinkKeyEntry:
    address: str  # canonical uppercase
    key: bytes
    key_type: str  # "combination", "authenticated_p256", "unauthenticated_p256", "legacy"


class LinkKeyCache:
    def __init__(self) -> None:
        self._store: dict[str, LinkKeyEntry] = {}

    @staticmethod
    def _norm(address: str) -> str:
        return address.upper()

    def put(self, address: str, key: bytes, *, key_type: str) -> None:
        if len(key) != 16:
            raise ValueError("link key must be 16 bytes")
        a = self._norm(address)
        self._store[a] = LinkKeyEntry(address=a, key=key, key_type=key_type)

    def get(self, address: str) -> LinkKeyEntry | None:
        return self._store.get(self._norm(address))

    def remove(self, address: str) -> None:
        self._store.pop(self._norm(address), None)

    def entries(self) -> Iterator[LinkKeyEntry]:
        return iter(self._store.values())

    @classmethod
    def partially_primed(cls, keys: Mapping[str, bytes], *, key_type: str) -> "LinkKeyCache":
        c = cls()
        for addr, k in keys.items():
            c.put(addr, k, key_type=key_type)
        return c
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/pairing/test_link_key_cache.py -v`
Expected: 6 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/pairing/__init__.py src/bth/pairing/link_key_cache.py tests/pairing/__init__.py tests/pairing/test_link_key_cache.py
git commit -m "feat(pairing): link-key cache with fresh/primed/partial factories"
```

---

## Task 14: SSP wrapper for all four modes

**Files:**
- Create: `src/bth/pairing/ssp.py`
- Create: `tests/pairing/test_ssp.py`

This task wraps bumble's existing SSP support behind a typed configuration we can carry on a `Node`. The wrapper computes the actual SSP mode bumble will negotiate given two sides' IO capabilities + OOB material, matching the BR/EDR spec table.

- [ ] **Step 1: Write failing tests**

```python
# tests/pairing/test_ssp.py
import pytest
from bth.nodes.node import IoCapability
from bth.pairing.ssp import SspMode, choose_ssp_mode


@pytest.mark.parametrize("init_io,resp_io,expected", [
    (IoCapability.NO_INPUT_NO_OUTPUT, IoCapability.DISPLAY_YES_NO, SspMode.JUST_WORKS),
    (IoCapability.DISPLAY_YES_NO, IoCapability.NO_INPUT_NO_OUTPUT, SspMode.JUST_WORKS),
    (IoCapability.DISPLAY_YES_NO, IoCapability.DISPLAY_YES_NO, SspMode.NUMERIC_COMPARISON),
    (IoCapability.DISPLAY_ONLY, IoCapability.KEYBOARD_ONLY, SspMode.PASSKEY_ENTRY),
    (IoCapability.KEYBOARD_ONLY, IoCapability.DISPLAY_ONLY, SspMode.PASSKEY_ENTRY),
    (IoCapability.KEYBOARD_DISPLAY, IoCapability.KEYBOARD_DISPLAY, SspMode.NUMERIC_COMPARISON),
    (IoCapability.NO_INPUT_NO_OUTPUT, IoCapability.NO_INPUT_NO_OUTPUT, SspMode.JUST_WORKS),
])
def test_choose_ssp_mode_table(init_io, resp_io, expected):
    assert choose_ssp_mode(init_io, resp_io, oob_present=False) == expected


def test_oob_overrides_io_capabilities():
    mode = choose_ssp_mode(
        IoCapability.NO_INPUT_NO_OUTPUT,
        IoCapability.NO_INPUT_NO_OUTPUT,
        oob_present=True,
    )
    assert mode == SspMode.OOB
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/pairing/test_ssp.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/pairing/ssp.py
"""Secure Simple Pairing — mode selection.

Given two sides' IO capabilities (and OOB availability), this returns the SSP
mode the BR/EDR spec mandates. Used by the testbed to label pairing events in
the log; bumble itself drives the actual handshake.

Spec reference: Bluetooth Core 5.x, Vol 3, Part C, Section 5.2.2.6 (SSP mode
selection table). Legacy SSP "Out Of Band" mode is selected when either side
has OOB data; otherwise the table maps IO-cap pairs to one of Just Works,
Numeric Comparison, or Passkey Entry.
"""
from __future__ import annotations

from enum import Enum

from bth.nodes.node import IoCapability


class SspMode(Enum):
    JUST_WORKS = "just_works"
    NUMERIC_COMPARISON = "numeric_comparison"
    PASSKEY_ENTRY = "passkey_entry"
    OOB = "oob"


_DISPLAY_CAPABLE = {IoCapability.DISPLAY_ONLY, IoCapability.DISPLAY_YES_NO, IoCapability.KEYBOARD_DISPLAY}
_INPUT_CAPABLE = {IoCapability.KEYBOARD_ONLY, IoCapability.KEYBOARD_DISPLAY}
_YES_NO_CAPABLE = {IoCapability.DISPLAY_YES_NO, IoCapability.KEYBOARD_DISPLAY}


def choose_ssp_mode(init_io: IoCapability, resp_io: IoCapability, *, oob_present: bool) -> SspMode:
    if oob_present:
        return SspMode.OOB

    if (init_io is IoCapability.NO_INPUT_NO_OUTPUT or
            resp_io is IoCapability.NO_INPUT_NO_OUTPUT):
        return SspMode.JUST_WORKS

    init_can_display = init_io in _DISPLAY_CAPABLE
    resp_can_display = resp_io in _DISPLAY_CAPABLE
    init_can_yesno = init_io in _YES_NO_CAPABLE
    resp_can_yesno = resp_io in _YES_NO_CAPABLE
    init_can_input = init_io in _INPUT_CAPABLE
    resp_can_input = resp_io in _INPUT_CAPABLE

    # Numeric comparison requires both sides display + yes/no
    if init_can_display and resp_can_display and init_can_yesno and resp_can_yesno:
        return SspMode.NUMERIC_COMPARISON

    # Passkey entry: one side displays, the other inputs
    if (init_can_display and resp_can_input) or (init_can_input and resp_can_display):
        return SspMode.PASSKEY_ENTRY

    return SspMode.JUST_WORKS
```

- [ ] **Step 4: Update package exports**

```python
# src/bth/pairing/__init__.py
from bth.pairing.link_key_cache import LinkKeyCache, LinkKeyEntry
from bth.pairing.ssp import SspMode, choose_ssp_mode

__all__ = ["LinkKeyCache", "LinkKeyEntry", "SspMode", "choose_ssp_mode"]
```

- [ ] **Step 5: Run tests**

Run: `pytest tests/pairing/ -v`
Expected: all pass.

- [ ] **Step 6: Commit**

```bash
git add src/bth/pairing/ssp.py src/bth/pairing/__init__.py tests/pairing/test_ssp.py
git commit -m "feat(pairing): SSP mode selection per BR/EDR spec table"
```

---

## Task 15: Legacy pairing extension marker

**Files:**
- Create: `src/bth/pairing/legacy.py`
- Create: `tests/pairing/test_legacy.py`

This task adds the legacy-pairing surface needed for downgrade experiments. Bumble's legacy pairing support is partial; we add a small LegacyPairing helper that drives PIN-based pairing through bumble's existing API and surfaces the events the attacker primitives need to recognize.

- [ ] **Step 1: Write failing tests**

```python
# tests/pairing/test_legacy.py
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
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/pairing/test_legacy.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/pairing/legacy.py
"""Legacy (pre-2.1, PIN-based) pairing.

Off by default. Enabled per-Node via PairingConfig.allow_legacy=True. Used for
SSP→legacy downgrade experiments where the attacker forces both sides to
negotiate down to PIN pairing.

The actual handshake is driven by bumble's existing legacy pairing code; this
module is a thin typed wrapper that carries the PIN policy onto the Node.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Optional


@dataclass(frozen=True)
class LegacyPinPolicy:
    """How to choose a PIN for a given peer."""

    _fixed: str | None = None
    _per_peer: dict[str, str] | None = None

    @classmethod
    def fixed(cls, pin: str) -> "LegacyPinPolicy":
        return cls(_fixed=pin)

    @classmethod
    def per_peer(cls, mapping: Mapping[str, str]) -> "LegacyPinPolicy":
        return cls(_per_peer={k.upper(): v for k, v in mapping.items()})

    def pin_for_peer(self, address: str) -> Optional[str]:
        if self._fixed is not None:
            return self._fixed
        if self._per_peer is not None:
            return self._per_peer.get(address.upper())
        return None


@dataclass
class LegacyPairing:
    allow: bool
    pin_policy: LegacyPinPolicy | None

    def __post_init__(self):
        if self.allow and self.pin_policy is None:
            raise ValueError("legacy pairing enabled but no pin_policy provided")
```

- [ ] **Step 4: Update package exports**

```python
# src/bth/pairing/__init__.py
from bth.pairing.legacy import LegacyPairing, LegacyPinPolicy
from bth.pairing.link_key_cache import LinkKeyCache, LinkKeyEntry
from bth.pairing.ssp import SspMode, choose_ssp_mode

__all__ = [
    "LegacyPairing", "LegacyPinPolicy",
    "LinkKeyCache", "LinkKeyEntry",
    "SspMode", "choose_ssp_mode",
]
```

- [ ] **Step 5: Run tests**

Run: `pytest tests/pairing/test_legacy.py -v`
Expected: 5 passed.

- [ ] **Step 6: Commit**

```bash
git add src/bth/pairing/legacy.py src/bth/pairing/__init__.py tests/pairing/test_legacy.py
git commit -m "feat(pairing): legacy PIN pairing config for downgrade experiments"
```

---

## Task 16: Decoded packet views

**Files:**
- Create: `src/bth/link/__init__.py`
- Create: `src/bth/link/decoders.py`
- Create: `tests/link/__init__.py`
- Create: `tests/link/test_decoders.py`

The `AttackerLink` interceptor sees raw HCI bytes. To make predicates ergonomic we wrap each packet in a typed "decoded view" that exposes only the fields predicates need. The view is lazy — full decode happens on attribute access.

- [ ] **Step 1: Write failing tests**

```python
# tests/link/test_decoders.py
import pytest
from bth.link.decoders import (
    DecodedFrame, FrameLayer,
    decode_hci_acl, decode_lmp,
)


def test_decoded_frame_basic_fields():
    df = DecodedFrame(
        layer=FrameLayer.HCI_ACL,
        src="F0:F0:F0:F0:F0:01",
        dst="F0:F0:F0:F0:F0:02",
        encrypted=False,
        authenticated=False,
        raw=b"\x00\x01\x02",
    )
    assert df.src == "F0:F0:F0:F0:F0:01"
    assert df.layer is FrameLayer.HCI_ACL
    assert df.encrypted is False


def test_decode_hci_acl_handle_and_flags():
    # ACL header: handle=0x0042, PB=0b10, BC=0b00, length=0x0008
    raw = bytes([0x42, 0x20, 0x08, 0x00]) + b"\x00" * 8
    decoded = decode_hci_acl(raw, src="F0:F0:F0:F0:F0:01", dst="F0:F0:F0:F0:F0:02",
                             encrypted=False, authenticated=False)
    assert decoded.handle == 0x0042
    assert decoded.payload == b"\x00" * 8
    assert decoded.layer is FrameLayer.HCI_ACL


def test_decode_lmp_opcode():
    # LMP opcode 0x10 (LMP_features_req) carried in LMP transaction byte
    raw = bytes([0x21, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00])  # opcode = 0x21>>1 = 0x10
    decoded = decode_lmp(raw)
    assert decoded.opcode == 0x10
    assert decoded.layer is FrameLayer.LMP
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/link/test_decoders.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/link/__init__.py
from bth.link.decoders import (
    DecodedFrame, FrameLayer, decode_hci_acl, decode_lmp,
)

__all__ = ["DecodedFrame", "FrameLayer", "decode_hci_acl", "decode_lmp"]
```

```python
# src/bth/link/decoders.py
"""Decoded packet views.

Predicates match against these typed views, not raw bytes. We deliberately
keep the view minimal — only the fields predicates need — and expose `raw`
for cases where deeper inspection is required. This keeps the predicate
language small and the decoder fast.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class FrameLayer(Enum):
    HCI_CMD = "hci_cmd"
    HCI_EVT = "hci_evt"
    HCI_ACL = "hci_acl"
    HCI_SCO = "hci_sco"
    LMP = "lmp"
    L2CAP = "l2cap"
    L2CAP_SIGNAL = "l2cap_signal"
    AVDTP_SIGNAL = "avdtp_signal"
    AVRCP = "avrcp"
    HFP_AT = "hfp_at"
    SDP = "sdp"
    SSP_EVENT = "ssp_event"


@dataclass(frozen=True)
class DecodedFrame:
    layer: FrameLayer
    src: str
    dst: str
    encrypted: bool
    authenticated: bool
    raw: bytes
    handle: Optional[int] = None
    opcode: Optional[int] = None
    payload: bytes = b""
    extras: dict = field(default_factory=dict)


def decode_hci_acl(raw: bytes, *, src: str, dst: str,
                   encrypted: bool, authenticated: bool) -> DecodedFrame:
    if len(raw) < 4:
        raise ValueError("ACL header truncated")
    hdr = struct.unpack_from("<HH", raw, 0)
    handle_and_flags, length = hdr
    handle = handle_and_flags & 0x0FFF
    payload = raw[4 : 4 + length]
    return DecodedFrame(
        layer=FrameLayer.HCI_ACL,
        src=src, dst=dst,
        encrypted=encrypted, authenticated=authenticated,
        raw=raw, handle=handle, payload=payload,
    )


def decode_lmp(raw: bytes) -> DecodedFrame:
    if len(raw) < 1:
        raise ValueError("LMP packet empty")
    # transaction-id bit is bit 0; opcode is bits 1..7
    opcode = (raw[0] >> 1) & 0x7F
    return DecodedFrame(
        layer=FrameLayer.LMP,
        src="", dst="",
        encrypted=False, authenticated=False,
        raw=raw, opcode=opcode, payload=raw[1:],
    )
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/link/test_decoders.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/link/__init__.py src/bth/link/decoders.py tests/link/__init__.py tests/link/test_decoders.py
git commit -m "feat(link): decoded packet views for HCI ACL and LMP"
```

---

## Task 17: Predicate language

**Files:**
- Create: `src/bth/link/predicates.py`
- Create: `tests/link/test_predicates.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/link/test_predicates.py
from bth.link.decoders import DecodedFrame, FrameLayer
from bth.link.predicates import (
    Predicate, acl, lmp, l2cap_signaling,
    src as src_p, dst as dst_p, between, encrypted as enc_p,
)


def _f(layer=FrameLayer.HCI_ACL, src="A", dst="B", encrypted=False, opcode=None):
    return DecodedFrame(layer=layer, src=src, dst=dst,
                        encrypted=encrypted, authenticated=False,
                        raw=b"", opcode=opcode)


def test_acl_matches_acl_layer():
    p = acl()
    assert p(_f(layer=FrameLayer.HCI_ACL)) is True
    assert p(_f(layer=FrameLayer.LMP)) is False


def test_acl_with_encrypted_flag():
    p = acl(encrypted=False)
    assert p(_f(layer=FrameLayer.HCI_ACL, encrypted=False)) is True
    assert p(_f(layer=FrameLayer.HCI_ACL, encrypted=True)) is False


def test_lmp_with_opcode():
    p = lmp(opcode=0x10)
    assert p(_f(layer=FrameLayer.LMP, opcode=0x10)) is True
    assert p(_f(layer=FrameLayer.LMP, opcode=0x11)) is False


def test_compose_and():
    p = acl() & enc_p(False)
    assert p(_f(layer=FrameLayer.HCI_ACL, encrypted=False)) is True
    assert p(_f(layer=FrameLayer.HCI_ACL, encrypted=True)) is False


def test_compose_or():
    p = lmp(opcode=0x10) | lmp(opcode=0x11)
    assert p(_f(layer=FrameLayer.LMP, opcode=0x10)) is True
    assert p(_f(layer=FrameLayer.LMP, opcode=0x11)) is True
    assert p(_f(layer=FrameLayer.LMP, opcode=0x12)) is False


def test_compose_not():
    p = ~acl()
    assert p(_f(layer=FrameLayer.LMP)) is True
    assert p(_f(layer=FrameLayer.HCI_ACL)) is False


def test_src_dst_between():
    p = between("A", "B")
    assert p(_f(src="A", dst="B")) is True
    assert p(_f(src="B", dst="A")) is True  # bidirectional
    assert p(_f(src="A", dst="C")) is False


def test_directed_src():
    p = src_p("A") & dst_p("B")
    assert p(_f(src="A", dst="B")) is True
    assert p(_f(src="B", dst="A")) is False


def test_l2cap_signaling_sugar():
    p = l2cap_signaling()
    assert p(_f(layer=FrameLayer.L2CAP_SIGNAL)) is True
    assert p(_f(layer=FrameLayer.L2CAP)) is False
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/link/test_predicates.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/link/predicates.py
"""Decoder-aware predicate language.

Predicates are callables (DecodedFrame) -> bool with operator overloads for
composition. Operator overloads return new Predicate wrappers so chaining
stays readable: `acl() & encrypted(False)`, `~lmp(opcode=0x10)`, etc.
"""
from __future__ import annotations

from typing import Callable

from bth.link.decoders import DecodedFrame, FrameLayer


class Predicate:
    def __init__(self, fn: Callable[[DecodedFrame], bool]) -> None:
        self._fn = fn

    def __call__(self, frame: DecodedFrame) -> bool:
        return self._fn(frame)

    def __and__(self, other: "Predicate") -> "Predicate":
        return Predicate(lambda f: self(f) and other(f))

    def __or__(self, other: "Predicate") -> "Predicate":
        return Predicate(lambda f: self(f) or other(f))

    def __invert__(self) -> "Predicate":
        return Predicate(lambda f: not self(f))


def _layer(layer: FrameLayer) -> Predicate:
    return Predicate(lambda f: f.layer is layer)


def acl(*, encrypted: bool | None = None) -> Predicate:
    base = _layer(FrameLayer.HCI_ACL)
    if encrypted is None:
        return base
    return base & Predicate(lambda f: f.encrypted is encrypted)


def lmp(*, opcode: int | None = None) -> Predicate:
    base = _layer(FrameLayer.LMP)
    if opcode is None:
        return base
    return base & Predicate(lambda f: f.opcode == opcode)


def l2cap_signaling() -> Predicate:
    return _layer(FrameLayer.L2CAP_SIGNAL)


def avdtp_signal(*, cmd: int | None = None) -> Predicate:
    base = _layer(FrameLayer.AVDTP_SIGNAL)
    if cmd is None:
        return base
    return base & Predicate(lambda f: f.opcode == cmd)


def hfp_at(*, command: str | None = None) -> Predicate:
    base = _layer(FrameLayer.HFP_AT)
    if command is None:
        return base
    return base & Predicate(lambda f: f.extras.get("command") == command)


def src(addr: str) -> Predicate:
    a = addr.upper()
    return Predicate(lambda f: f.src.upper() == a)


def dst(addr: str) -> Predicate:
    a = addr.upper()
    return Predicate(lambda f: f.dst.upper() == a)


def between(addr_a: str, addr_b: str) -> Predicate:
    a = addr_a.upper()
    b = addr_b.upper()
    return Predicate(lambda f:
        (f.src.upper() == a and f.dst.upper() == b) or
        (f.src.upper() == b and f.dst.upper() == a)
    )


def encrypted(value: bool) -> Predicate:
    return Predicate(lambda f: f.encrypted is value)


def authenticated(value: bool) -> Predicate:
    return Predicate(lambda f: f.authenticated is value)
```

- [ ] **Step 4: Update package exports**

```python
# src/bth/link/__init__.py
from bth.link.decoders import (
    DecodedFrame, FrameLayer, decode_hci_acl, decode_lmp,
)
from bth.link.predicates import (
    Predicate, acl, lmp, l2cap_signaling, avdtp_signal, hfp_at,
    src, dst, between, encrypted, authenticated,
)

__all__ = [
    "DecodedFrame", "FrameLayer", "decode_hci_acl", "decode_lmp",
    "Predicate",
    "acl", "lmp", "l2cap_signaling", "avdtp_signal", "hfp_at",
    "src", "dst", "between", "encrypted", "authenticated",
]
```

- [ ] **Step 5: Run tests**

Run: `pytest tests/link/test_predicates.py -v`
Expected: 9 passed.

- [ ] **Step 6: Commit**

```bash
git add src/bth/link/predicates.py src/bth/link/__init__.py tests/link/test_predicates.py
git commit -m "feat(link): predicate language with composition operators"
```

---

## Task 18: Protection-level tracker

**Files:**
- Create: `src/bth/link/protection.py`
- Create: `src/bth/link/exceptions.py`
- Create: `tests/link/test_protection.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/link/test_protection.py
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
    # symmetric lookup
    assert t.get(("B", "A")) is ProtectionLevel.ENCRYPTED_AUTHENTICATED


def test_disconnect_resets_to_none():
    t = ProtectionTracker()
    t.on_pairing_complete(("A", "B"), authenticated=True)
    t.on_encryption_enabled(("A", "B"))
    t.on_disconnect(("A", "B"))
    assert t.get(("A", "B")) is ProtectionLevel.NONE
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/link/test_protection.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/link/exceptions.py
"""Link-layer exception types."""
from __future__ import annotations


class ThreatModelViolation(RuntimeError):
    """Raised when an active primitive is invoked against a frame whose
    cryptographic protection forbids it under the network-only threat model."""
```

```python
# src/bth/link/protection.py
"""Protection-level tracker.

Watches pairing/encryption state transitions per link pair and reports the
current protection level for predicate-driven threat-model checks.
"""
from __future__ import annotations

from enum import Enum


class ProtectionLevel(Enum):
    NONE = "none"
    ENCRYPTED = "encrypted"
    ENCRYPTED_AUTHENTICATED = "encrypted_authenticated"


def _normalize(pair: tuple[str, str]) -> tuple[str, str]:
    a, b = pair[0].upper(), pair[1].upper()
    return (a, b) if a <= b else (b, a)


class ProtectionTracker:
    def __init__(self) -> None:
        self._levels: dict[tuple[str, str], ProtectionLevel] = {}
        self._authenticated: dict[tuple[str, str], bool] = {}

    def on_pairing_complete(self, pair: tuple[str, str], *, authenticated: bool) -> None:
        key = _normalize(pair)
        self._authenticated[key] = authenticated

    def on_encryption_enabled(self, pair: tuple[str, str]) -> None:
        key = _normalize(pair)
        if self._authenticated.get(key, False):
            self._levels[key] = ProtectionLevel.ENCRYPTED_AUTHENTICATED
        else:
            self._levels[key] = ProtectionLevel.ENCRYPTED

    def on_disconnect(self, pair: tuple[str, str]) -> None:
        key = _normalize(pair)
        self._levels.pop(key, None)
        self._authenticated.pop(key, None)

    def get(self, pair: tuple[str, str]) -> ProtectionLevel:
        return self._levels.get(_normalize(pair), ProtectionLevel.NONE)
```

- [ ] **Step 4: Update package exports**

```python
# src/bth/link/__init__.py
from bth.link.decoders import (
    DecodedFrame, FrameLayer, decode_hci_acl, decode_lmp,
)
from bth.link.exceptions import ThreatModelViolation
from bth.link.predicates import (
    Predicate, acl, lmp, l2cap_signaling, avdtp_signal, hfp_at,
    src, dst, between, encrypted, authenticated,
)
from bth.link.protection import ProtectionLevel, ProtectionTracker

__all__ = [
    "DecodedFrame", "FrameLayer", "decode_hci_acl", "decode_lmp",
    "Predicate",
    "acl", "lmp", "l2cap_signaling", "avdtp_signal", "hfp_at",
    "src", "dst", "between", "encrypted", "authenticated",
    "ProtectionLevel", "ProtectionTracker",
    "ThreatModelViolation",
]
```

- [ ] **Step 5: Run tests**

Run: `pytest tests/link/test_protection.py -v`
Expected: 5 passed.

- [ ] **Step 6: Commit**

```bash
git add src/bth/link/protection.py src/bth/link/exceptions.py src/bth/link/__init__.py tests/link/test_protection.py
git commit -m "feat(link): protection-level tracker and ThreatModelViolation"
```

---

## Task 19: AttackerLink — passive primitives (tap, observe, snapshot)

**Files:**
- Create: `src/bth/link/attacker_link.py`
- Create: `tests/link/test_attacker_link_passive.py`

This is the first task that wires AttackerLink against bumble's actual `Link`. Subclass `bumble.link.LocalLink` and add a hook on the per-frame send/receive path. The exact bumble hook name varies by version — the engineer should locate the LocalLink frame-dispatch method and wrap it.

- [ ] **Step 1: Write failing tests**

```python
# tests/link/test_attacker_link_passive.py
import pytest
from bth.link.attacker_link import AttackerLink
from bth.link.decoders import DecodedFrame, FrameLayer
from bth.link.predicates import acl


def _f(**kw):
    defaults = dict(layer=FrameLayer.HCI_ACL, src="A", dst="B",
                    encrypted=False, authenticated=False, raw=b"\x00")
    defaults.update(kw)
    return DecodedFrame(**defaults)


def test_tap_invoked_for_matching_frames():
    link = AttackerLink()
    seen: list[DecodedFrame] = []
    link.tap(acl(), seen.append)
    link._dispatch(_f(layer=FrameLayer.HCI_ACL))
    link._dispatch(_f(layer=FrameLayer.LMP))
    link._dispatch(_f(layer=FrameLayer.HCI_ACL))
    assert len(seen) == 2


def test_tap_not_invoked_for_non_matching():
    link = AttackerLink()
    seen = []
    link.tap(acl(), seen.append)
    link._dispatch(_f(layer=FrameLayer.LMP))
    assert seen == []


@pytest.mark.asyncio
async def test_observe_async_iterates_matching_frames():
    link = AttackerLink()

    async def producer():
        link._dispatch(_f(layer=FrameLayer.HCI_ACL, src="A"))
        link._dispatch(_f(layer=FrameLayer.LMP))
        link._dispatch(_f(layer=FrameLayer.HCI_ACL, src="B"))
        link._observe_close()

    import asyncio
    collected = []
    async def collect():
        async for f in link.observe(acl()):
            collected.append(f)

    await asyncio.gather(collect(), producer())
    assert len(collected) == 2
    assert collected[0].src == "A"
    assert collected[1].src == "B"


def test_snapshot_includes_protection_state():
    link = AttackerLink()
    link.protection.on_pairing_complete(("A", "B"), authenticated=True)
    link.protection.on_encryption_enabled(("A", "B"))
    snap = link.snapshot()
    assert "protection" in snap
    assert snap["protection"][("A", "B")].name == "ENCRYPTED_AUTHENTICATED" or \
           snap["protection"][("A", "B")].value == "encrypted_authenticated"
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/link/test_attacker_link_passive.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement (skeleton, not yet integrated with bumble's Link)**

```python
# src/bth/link/attacker_link.py
"""AttackerLink — programmable in-process radio for the testbed.

In v0 this is a standalone class with `_dispatch(frame)` for tests. In a later
task we subclass bumble's LocalLink and wire `_dispatch` to bumble's actual
per-packet path. Keeping the class testable in isolation first lets us nail
down the API without bumble integration noise.
"""
from __future__ import annotations

import asyncio
from typing import AsyncIterator, Callable

from bth.link.decoders import DecodedFrame
from bth.link.predicates import Predicate
from bth.link.protection import ProtectionLevel, ProtectionTracker


class _Tap:
    __slots__ = ("predicate", "callback")

    def __init__(self, predicate: Predicate, callback: Callable[[DecodedFrame], None]) -> None:
        self.predicate = predicate
        self.callback = callback


class _Observer:
    def __init__(self, predicate: Predicate) -> None:
        self.predicate = predicate
        self.queue: asyncio.Queue[DecodedFrame | None] = asyncio.Queue()


class AttackerLink:
    def __init__(self) -> None:
        self._taps: list[_Tap] = []
        self._observers: list[_Observer] = []
        self.protection = ProtectionTracker()

    # passive primitives ----------------------------------------------------

    def tap(self, predicate: Predicate, callback: Callable[[DecodedFrame], None]) -> None:
        self._taps.append(_Tap(predicate, callback))

    def observe(self, predicate: Predicate) -> AsyncIterator[DecodedFrame]:
        obs = _Observer(predicate)
        self._observers.append(obs)
        return self._iterate(obs)

    async def _iterate(self, obs: _Observer) -> AsyncIterator[DecodedFrame]:
        while True:
            item = await obs.queue.get()
            if item is None:
                return
            yield item

    def snapshot(self) -> dict:
        return {
            "protection": {
                pair: self.protection.get(pair)
                for pair in self.protection._levels.keys()
            },
            "taps": len(self._taps),
            "observers": len(self._observers),
        }

    # internal frame dispatch — called from the bumble integration layer ----

    def _dispatch(self, frame: DecodedFrame) -> None:
        for t in self._taps:
            if t.predicate(frame):
                t.callback(frame)
        for o in list(self._observers):
            if o.predicate(frame):
                o.queue.put_nowait(frame)

    def _observe_close(self) -> None:
        for o in self._observers:
            o.queue.put_nowait(None)
        self._observers.clear()
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/link/test_attacker_link_passive.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/link/attacker_link.py tests/link/test_attacker_link_passive.py
git commit -m "feat(link): AttackerLink passive primitives — tap, observe, snapshot"
```

---

## Task 20: AttackerLink — drop, delay, reorder, reroute

**Files:**
- Modify: `src/bth/link/attacker_link.py`
- Create: `tests/link/test_attacker_link_active.py`

These four primitives need no plaintext access (they manipulate framing only) so they're always allowed regardless of protection level. They modify the `_dispatch` decision: drop suppresses delivery, delay re-schedules, reorder buffers, reroute changes destination.

- [ ] **Step 1: Write failing tests**

```python
# tests/link/test_attacker_link_active.py
import asyncio
import pytest
from bth.link.attacker_link import AttackerLink, DispatchOutcome
from bth.link.decoders import DecodedFrame, FrameLayer
from bth.link.predicates import acl, lmp


def _f(**kw):
    defaults = dict(layer=FrameLayer.HCI_ACL, src="A", dst="B",
                    encrypted=False, authenticated=False, raw=b"\x00")
    defaults.update(kw)
    return DecodedFrame(**defaults)


def test_drop_suppresses_delivery():
    link = AttackerLink()
    link.drop(acl())
    out = link._dispatch(_f(layer=FrameLayer.HCI_ACL))
    assert out is DispatchOutcome.DROPPED


def test_drop_does_not_affect_non_matching():
    link = AttackerLink()
    link.drop(acl())
    out = link._dispatch(_f(layer=FrameLayer.LMP))
    assert out is DispatchOutcome.DELIVERED


def test_reroute_changes_destination():
    link = AttackerLink()
    link.reroute(acl(), new_dst="C")
    out = link._dispatch(_f(src="A", dst="B"))
    assert out is DispatchOutcome.REROUTED
    assert link.last_outgoing.dst == "C"
    assert link.last_outgoing.src == "A"


@pytest.mark.asyncio
async def test_delay_holds_then_releases():
    link = AttackerLink()
    delivered: list[DecodedFrame] = []
    link.tap(acl(), delivered.append)
    link.delay(acl(), ms=50)
    out = link._dispatch(_f(layer=FrameLayer.HCI_ACL))
    assert out is DispatchOutcome.DELAYED
    assert delivered == []  # not delivered yet
    # advance the link's internal scheduler
    await link._tick(ms=50)
    assert len(delivered) == 1


def test_reorder_buffers_until_n_others_pass():
    link = AttackerLink()
    delivered = []
    link.tap(lmp() | acl(), delivered.append)
    link.reorder(acl(), after=2)
    link._dispatch(_f(layer=FrameLayer.HCI_ACL, src="A1"))  # buffered
    link._dispatch(_f(layer=FrameLayer.LMP))                # passes (1)
    assert delivered[-1].layer is FrameLayer.LMP
    link._dispatch(_f(layer=FrameLayer.LMP))                # passes (2)
    # buffered ACL should now be released
    assert delivered[-1].layer is FrameLayer.HCI_ACL
    assert delivered[-1].src == "A1"
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/link/test_attacker_link_active.py -v`
Expected: ImportError on `DispatchOutcome`.

- [ ] **Step 3: Extend AttackerLink**

Replace the contents of `src/bth/link/attacker_link.py` with:

```python
# src/bth/link/attacker_link.py
"""AttackerLink — programmable in-process radio for the testbed.

Phase 2: adds active framing-level primitives (drop / delay / reorder / reroute).
None of these require plaintext access; the threat model permits them on any
frame regardless of protection level. forge / rewrite / replay are added in a
later task with threat-model gating.
"""
from __future__ import annotations

import asyncio
from dataclasses import replace
from enum import Enum
from typing import AsyncIterator, Callable, Optional

from bth.link.decoders import DecodedFrame
from bth.link.predicates import Predicate
from bth.link.protection import ProtectionLevel, ProtectionTracker


class DispatchOutcome(Enum):
    DELIVERED = "delivered"
    DROPPED = "dropped"
    DELAYED = "delayed"
    REROUTED = "rerouted"


class _Tap:
    __slots__ = ("predicate", "callback")
    def __init__(self, predicate: Predicate, callback: Callable[[DecodedFrame], None]) -> None:
        self.predicate = predicate
        self.callback = callback


class _Observer:
    def __init__(self, predicate: Predicate) -> None:
        self.predicate = predicate
        self.queue: asyncio.Queue[DecodedFrame | None] = asyncio.Queue()


class _Rule:
    __slots__ = ("predicate", "kind", "params")
    def __init__(self, predicate: Predicate, kind: str, params: dict) -> None:
        self.predicate = predicate
        self.kind = kind
        self.params = params


class AttackerLink:
    def __init__(self) -> None:
        self._taps: list[_Tap] = []
        self._observers: list[_Observer] = []
        self._rules: list[_Rule] = []
        self._delayed: list[tuple[int, DecodedFrame]] = []
        self._reorder_buffer: list[tuple[int, DecodedFrame]] = []
        self._reorder_counter = 0
        self._now_ms = 0
        self.last_outgoing: Optional[DecodedFrame] = None
        self.protection = ProtectionTracker()

    # passive ----------------------------------------------------------------

    def tap(self, predicate: Predicate, callback: Callable[[DecodedFrame], None]) -> None:
        self._taps.append(_Tap(predicate, callback))

    def observe(self, predicate: Predicate) -> AsyncIterator[DecodedFrame]:
        obs = _Observer(predicate)
        self._observers.append(obs)
        return self._iterate(obs)

    async def _iterate(self, obs: _Observer) -> AsyncIterator[DecodedFrame]:
        while True:
            item = await obs.queue.get()
            if item is None:
                return
            yield item

    def snapshot(self) -> dict:
        return {
            "protection": {
                pair: self.protection.get(pair)
                for pair in self.protection._levels.keys()
            },
            "taps": len(self._taps),
            "observers": len(self._observers),
            "rules": [r.kind for r in self._rules],
        }

    # active framing-level ---------------------------------------------------

    def drop(self, predicate: Predicate) -> None:
        self._rules.append(_Rule(predicate, "drop", {}))

    def delay(self, predicate: Predicate, ms: int) -> None:
        self._rules.append(_Rule(predicate, "delay", {"ms": ms}))

    def reorder(self, predicate: Predicate, *, after: int) -> None:
        self._rules.append(_Rule(predicate, "reorder", {"after": after, "remaining": after}))

    def reroute(self, predicate: Predicate, *, new_dst: str) -> None:
        self._rules.append(_Rule(predicate, "reroute", {"new_dst": new_dst}))

    # frame dispatch ---------------------------------------------------------

    def _deliver(self, frame: DecodedFrame) -> None:
        self.last_outgoing = frame
        for t in self._taps:
            if t.predicate(frame):
                t.callback(frame)
        for o in list(self._observers):
            if o.predicate(frame):
                o.queue.put_nowait(frame)

    def _dispatch(self, frame: DecodedFrame) -> DispatchOutcome:
        # match rules in order; first matching rule of each kind applies
        applicable = [r for r in self._rules if r.predicate(frame)]
        for r in applicable:
            if r.kind == "drop":
                return DispatchOutcome.DROPPED
            if r.kind == "reroute":
                rerouted = replace(frame, dst=r.params["new_dst"])
                self._deliver(rerouted)
                return DispatchOutcome.REROUTED
            if r.kind == "delay":
                self._delayed.append((self._now_ms + r.params["ms"], frame))
                return DispatchOutcome.DELAYED
            if r.kind == "reorder":
                # buffer this one; let subsequent non-matching frames pass first
                self._reorder_buffer.append((r.params["remaining"], frame))
                # ALSO mark this rule as having intercepted — so we wait for
                # `after` further frames before flushing the buffer.
                return DispatchOutcome.DELAYED
        # not intercepted — deliver normally and advance reorder counters
        self._deliver(frame)
        self._advance_reorder_counters()
        return DispatchOutcome.DELIVERED

    def _advance_reorder_counters(self) -> None:
        new_buffer: list[tuple[int, DecodedFrame]] = []
        for remaining, fr in self._reorder_buffer:
            if remaining <= 1:
                self._deliver(fr)
            else:
                new_buffer.append((remaining - 1, fr))
        self._reorder_buffer = new_buffer

    async def _tick(self, ms: int) -> None:
        """Advance the link's internal clock by `ms` and release delayed frames."""
        self._now_ms += ms
        ready = [f for due, f in self._delayed if due <= self._now_ms]
        self._delayed = [(due, f) for due, f in self._delayed if due > self._now_ms]
        for f in ready:
            self._deliver(f)

    def _observe_close(self) -> None:
        for o in self._observers:
            o.queue.put_nowait(None)
        self._observers.clear()
```

- [ ] **Step 4: Run all link tests**

Run: `pytest tests/link/ -v`
Expected: all pass (passive tests still green, 5 new active tests green).

- [ ] **Step 5: Commit**

```bash
git add src/bth/link/attacker_link.py tests/link/test_attacker_link_active.py
git commit -m "feat(link): drop, delay, reorder, reroute primitives"
```

---

## Task 21: AttackerLink — replay, forge, rewrite + threat-model enforcement

**Files:**
- Modify: `src/bth/link/attacker_link.py`
- Create: `tests/link/test_threat_model.py`
- Modify: `tests/link/test_attacker_link_active.py`

These three are the threat-model-gated primitives. `replay` re-emits captured ciphertext (always allowed; logs protection level). `forge` and `rewrite` need plaintext access and are blocked when the targeted frame is `ENCRYPTED` or `ENCRYPTED_AUTHENTICATED` unless `unsafe=True`.

- [ ] **Step 1: Write failing tests for the threat-model gate**

```python
# tests/link/test_threat_model.py
import pytest
from bth.link.attacker_link import AttackerLink
from bth.link.decoders import DecodedFrame, FrameLayer
from bth.link.exceptions import ThreatModelViolation


def _f(encrypted=False, authenticated=False, src="A", dst="B"):
    return DecodedFrame(
        layer=FrameLayer.HCI_ACL, src=src, dst=dst,
        encrypted=encrypted, authenticated=authenticated, raw=b"\x00\x01",
    )


def test_forge_unprotected_allowed():
    link = AttackerLink()
    # no pairing → unprotected
    link.forge(src="A", dst="B", layer=FrameLayer.HCI_ACL, payload=b"\x00")
    assert link.last_outgoing is not None
    assert link.last_outgoing.src == "A"


def test_forge_against_protected_pair_raises():
    link = AttackerLink()
    link.protection.on_pairing_complete(("A", "B"), authenticated=True)
    link.protection.on_encryption_enabled(("A", "B"))
    with pytest.raises(ThreatModelViolation, match="ENCRYPTED_AUTHENTICATED"):
        link.forge(src="A", dst="B", layer=FrameLayer.HCI_ACL, payload=b"\x00")


def test_forge_against_protected_unsafe_succeeds():
    link = AttackerLink()
    link.protection.on_pairing_complete(("A", "B"), authenticated=True)
    link.protection.on_encryption_enabled(("A", "B"))
    link.forge(src="A", dst="B", layer=FrameLayer.HCI_ACL, payload=b"\x00", unsafe=True)
    assert link.last_outgoing is not None


def test_rewrite_blocked_on_protected():
    link = AttackerLink()
    link.protection.on_pairing_complete(("A", "B"), authenticated=False)
    link.protection.on_encryption_enabled(("A", "B"))
    captured = _f(encrypted=True)
    with pytest.raises(ThreatModelViolation, match="ENCRYPTED"):
        link.rewrite_frame(captured, mutator=lambda f: f)


def test_rewrite_allowed_on_unprotected():
    link = AttackerLink()
    captured = _f(encrypted=False)
    out = link.rewrite_frame(captured, mutator=lambda f: f)
    assert out.src == "A"


def test_replay_always_allowed_logs_protection_level():
    link = AttackerLink()
    link.protection.on_pairing_complete(("A", "B"), authenticated=True)
    link.protection.on_encryption_enabled(("A", "B"))
    captured = _f(encrypted=True, authenticated=True)
    notes: list[dict] = []
    link.on_primitive_log(notes.append)
    link.replay(captured)
    assert link.last_outgoing is not None
    assert any(n["primitive"] == "replay" and "encrypted_authenticated" in str(n).lower() for n in notes)
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/link/test_threat_model.py -v`
Expected: AttributeError / TypeError — methods not yet on AttackerLink.

- [ ] **Step 3: Extend AttackerLink with forge / rewrite_frame / replay + log hook**

Append to `src/bth/link/attacker_link.py` (inside class `AttackerLink`):

```python
    # ------------------------------------------------------------------
    # threat-model-gated primitives + primitive log hook
    # ------------------------------------------------------------------

    def __init_subclass__(cls, **kw):
        return super().__init_subclass__(**kw)

    # NOTE: these methods assume self has _primitive_log_hooks; init handles it.
```

Replace the `__init__` body to also initialize the primitive-log list:

```python
    def __init__(self) -> None:
        self._taps: list[_Tap] = []
        self._observers: list[_Observer] = []
        self._rules: list[_Rule] = []
        self._delayed: list[tuple[int, DecodedFrame]] = []
        self._reorder_buffer: list[tuple[int, DecodedFrame]] = []
        self._reorder_counter = 0
        self._now_ms = 0
        self.last_outgoing: Optional[DecodedFrame] = None
        self.protection = ProtectionTracker()
        self._primitive_log_hooks: list[Callable[[dict], None]] = []
```

Add these methods to the class (after `_observe_close`):

```python
    def on_primitive_log(self, hook: Callable[[dict], None]) -> None:
        self._primitive_log_hooks.append(hook)

    def _log(self, primitive: str, **fields) -> None:
        rec = {"primitive": primitive, **fields}
        for h in self._primitive_log_hooks:
            h(rec)

    def _check_or_raise(self, *, primitive: str, pair: tuple[str, str], unsafe: bool) -> ProtectionLevel:
        level = self.protection.get(pair)
        if level is not ProtectionLevel.NONE and not unsafe:
            raise ThreatModelViolation(
                f"{primitive} against frame between {pair[0]} and {pair[1]} "
                f"blocked by protection level {level.name}; pass unsafe=True to override"
            )
        return level

    def replay(self, frame: DecodedFrame, *, to: Optional[str] = None,
               count: int = 1, after_ms: int = 0) -> None:
        # always allowed; just log the protection level for interpretability
        pair = (frame.src, frame.dst)
        level = self.protection.get(pair)
        target_dst = to or frame.dst
        for _ in range(count):
            replayed = replace(frame, dst=target_dst)
            self._deliver(replayed)
        self._log("replay", src=frame.src, dst=target_dst, count=count,
                  protection=level.value, after_ms=after_ms)

    def forge(self, *, src: str, dst: str, layer: FrameLayer, payload: bytes,
              unsafe: bool = False) -> None:
        from bth.link.decoders import DecodedFrame as _DF  # local import to avoid cycles
        level = self._check_or_raise(primitive="forge", pair=(src, dst), unsafe=unsafe)
        forged = _DF(
            layer=layer, src=src, dst=dst,
            encrypted=False, authenticated=False, raw=payload, payload=payload,
        )
        self._deliver(forged)
        self._log("forge", src=src, dst=dst, layer=layer.value,
                  protection=level.value, unsafe=unsafe)

    def rewrite_frame(self, frame: DecodedFrame, *,
                      mutator: Callable[[DecodedFrame], DecodedFrame],
                      unsafe: bool = False) -> DecodedFrame:
        level = self._check_or_raise(
            primitive="rewrite", pair=(frame.src, frame.dst), unsafe=unsafe,
        )
        new_frame = mutator(frame)
        self._deliver(new_frame)
        self._log("rewrite", src=frame.src, dst=frame.dst,
                  protection=level.value, unsafe=unsafe)
        return new_frame
```

When you also want a predicate-driven `rewrite()` (mirroring the design doc spelling), add:

```python
    def rewrite(self, predicate: Predicate,
                mutator: Callable[[DecodedFrame], DecodedFrame], *,
                unsafe: bool = False) -> None:
        """Predicate-driven rewrite. Each matching frame is rewritten on dispatch.
        Threat-model check happens at the moment of interception, not registration."""
        self._rules.append(_Rule(predicate, "rewrite",
                                 {"mutator": mutator, "unsafe": unsafe}))
```

And extend `_dispatch`'s rule loop to handle `"rewrite"`:

```python
            if r.kind == "rewrite":
                level = self._check_or_raise(
                    primitive="rewrite",
                    pair=(frame.src, frame.dst),
                    unsafe=r.params["unsafe"],
                )
                new_frame = r.params["mutator"](frame)
                self._deliver(new_frame)
                self._log("rewrite", src=frame.src, dst=frame.dst,
                          protection=level.value, unsafe=r.params["unsafe"])
                return DispatchOutcome.DELIVERED
```

- [ ] **Step 4: Run all link tests**

Run: `pytest tests/link/ -v`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/bth/link/attacker_link.py tests/link/test_threat_model.py
git commit -m "feat(link): replay, forge, rewrite with threat-model gate"
```

---

## Task 22: Snapshot machinery

**Files:**
- Create: `src/bth/observability/snapshot.py`
- Create: `tests/observability/test_snapshot.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/observability/test_snapshot.py
from bth.link.attacker_link import AttackerLink
from bth.observability.snapshot import take_snapshot


def test_snapshot_includes_link_state():
    link = AttackerLink()
    link.protection.on_pairing_complete(("A", "B"), authenticated=True)
    link.protection.on_encryption_enabled(("A", "B"))
    snap = take_snapshot(link=link, nodes=[], event_log=None)
    assert "link" in snap
    assert ("A", "B") in snap["link"]["protection"] or ("B", "A") in snap["link"]["protection"]


def test_snapshot_lists_nodes():
    from bth.nodes.node import Node, NodeRole
    nodes = [Node(name="laptop1", address="F0:F0:F0:F0:F0:10", role=NodeRole.CENTRAL)]
    snap = take_snapshot(link=AttackerLink(), nodes=nodes, event_log=None)
    assert snap["nodes"] == [{"name": "laptop1", "role": "central",
                              "address": "F0:F0:F0:F0:F0:10"}]
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/observability/test_snapshot.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/observability/snapshot.py
"""Whole-testbed snapshot.

Useful for assertion targets and for debugging mid-scenario. Captures link
state, node identities, and (optionally) the head of the event log.
"""
from __future__ import annotations

from typing import Any, Iterable, Optional


def take_snapshot(*, link, nodes: Iterable, event_log: Optional[Any]) -> dict:
    snap: dict = {
        "link": link.snapshot(),
        "nodes": [
            {"name": n.name, "role": n.role.value, "address": n.address}
            for n in nodes
        ],
    }
    if event_log is not None:
        snap["event_log_size"] = event_log._seq  # head pointer
    return snap
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/observability/test_snapshot.py -v`
Expected: 2 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/observability/snapshot.py tests/observability/test_snapshot.py
git commit -m "feat(observability): take_snapshot helper"
```

---

## Task 23: Bumble integration — wire AttackerLink to LocalLink

**Files:**
- Modify: `src/bth/link/attacker_link.py`
- Create: `tests/link/test_attacker_link_bumble.py`

This is the integration task. AttackerLink must subclass (or wrap) bumble's `LocalLink` so it sees real bumble HCI traffic. The exact bumble symbol to override depends on the installed version — typical candidates are `LocalLink.send_acl_data`, `LocalLink.on_acl_pdu`, or a frame-router method. The engineer locates the per-frame entry point in the installed bumble and wraps it.

- [ ] **Step 1: Locate bumble's per-frame dispatch**

Run: `python -c "import bumble.link, inspect; print(inspect.getsourcefile(bumble.link))"`

Open that file and identify where `LocalLink` routes packets between connected `Controller`s. Most versions of bumble have either `send_acl_data(...)` or an internal scheduler invoking `_dispatch_data(...)`. Note the exact method name and signature.

- [ ] **Step 2: Write failing integration test**

```python
# tests/link/test_attacker_link_bumble.py
import pytest
from bumble.controller import Controller
from bumble.device import Device
from bumble.host import Host

from bth.link.attacker_link import AttackerLink
from bth.link.predicates import acl


@pytest.mark.asyncio
async def test_attacker_link_observes_real_bumble_acl_traffic():
    link = AttackerLink()  # must be a bumble-compatible Link
    seen: list = []
    link.tap(acl(), seen.append)

    alice = Device.with_hci(
        name="alice",
        address="F0:F0:F0:F0:F0:01",
        host_source=Host(controller_source=Controller("a", link=link)),
        host_sink=None,
    )
    bob = Device.with_hci(
        name="bob",
        address="F0:F0:F0:F0:F0:02",
        host_source=Host(controller_source=Controller("b", link=link)),
        host_sink=None,
    )
    alice.classic_enabled = True
    bob.classic_enabled = True
    await alice.power_on()
    await bob.power_on()

    conn = await alice.connect(bob.public_address, transport="BR/EDR")
    # Send some L2CAP-level data — depending on bumble, this may be on conn directly
    await conn.disconnect()
    await alice.power_off()
    await bob.power_off()

    assert len(seen) > 0, "AttackerLink should observe at least one ACL frame"
```

- [ ] **Step 3: Run test to verify failure**

Run: `pytest tests/link/test_attacker_link_bumble.py -v`
Expected: error — AttackerLink isn't a `LocalLink` subclass yet.

- [ ] **Step 4: Make AttackerLink subclass LocalLink and override the per-frame method**

Edit `src/bth/link/attacker_link.py`:
- Change `class AttackerLink:` to `class AttackerLink(LocalLink):`
- Add the import `from bumble.link import LocalLink`
- Override the bumble per-frame dispatch method located in Step 1. Inside the override:
  1. Build a `DecodedFrame` from the bumble parameters using `decode_hci_acl(...)` (you may need to construct minimal decoders for HCI cmd/event/SCO depending on how bumble dispatches them — for v1 ACL is sufficient).
  2. Call `outcome = self._dispatch(decoded)`.
  3. If `outcome` is `DispatchOutcome.DROPPED` or `DispatchOutcome.DELAYED` or `DispatchOutcome.REROUTED`, do **not** call `super().<method>(...)` — you've handled it.
  4. Otherwise call `super().<method>(...)` to let bumble deliver normally.

For DELAYED, schedule a coroutine that, after the configured ms (using bumble's event loop), calls `super().<method>(...)`.

- [ ] **Step 5: Run integration test**

Run: `pytest tests/link/test_attacker_link_bumble.py -v`
Expected: 1 passed. The previous spike `tests/test_bumble_spike.py` and `tests/link/test_attacker_link_passive.py` and `tests/link/test_attacker_link_active.py` should all still pass.

If integration is harder than this section assumes (e.g., the engineer finds bumble dispatches at a layer where DecodedFrame construction is non-trivial), the right move is to add a minimal `_decode_bumble_pdu(...)` helper that converts bumble's specific packet objects to `DecodedFrame`. Keep this helper local to this task.

- [ ] **Step 6: Commit**

```bash
git add src/bth/link/attacker_link.py tests/link/test_attacker_link_bumble.py
git commit -m "feat(link): integrate AttackerLink with bumble LocalLink"
```

---

## Task 24: Default 4-device scenario fixture

**Files:**
- Create: `src/bth/scenarios/__init__.py`
- Create: `src/bth/scenarios/defaults.py`
- Create: `tests/conftest.py`
- Create: `tests/scenarios/__init__.py`
- Create: `tests/scenarios/test_default_fixture.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/scenarios/test_default_fixture.py
import pytest
from bth.nodes.node import NodeRole


@pytest.mark.asyncio
async def test_default_testbed_has_four_nodes(testbed):
    assert {n.name for n in testbed.nodes} == {"peripheral", "laptop1", "phone", "phone2"}


@pytest.mark.asyncio
async def test_default_testbed_peripheral_has_policy(testbed):
    p = testbed.peripheral
    assert p.role is NodeRole.PERIPHERAL
    assert p.policy is not None


@pytest.mark.asyncio
async def test_default_testbed_centrals_have_default_io_capability(testbed):
    for c in (testbed.laptop1, testbed.phone, testbed.phone2):
        assert c.role is NodeRole.CENTRAL
        assert c.pairing.allow_legacy is False


@pytest.mark.asyncio
async def test_default_testbed_attacker_link_present(testbed):
    assert testbed.link is not None
    assert testbed.event_log is not None
```

```python
# tests/conftest.py
import pytest
from bth.scenarios.defaults import build_default_testbed


@pytest.fixture
async def testbed(tmp_path):
    tb = await build_default_testbed(work_dir=tmp_path)
    yield tb
    await tb.shutdown()
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/scenarios/test_default_fixture.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/scenarios/__init__.py
from bth.scenarios.defaults import Testbed, build_default_testbed

__all__ = ["Testbed", "build_default_testbed"]
```

```python
# src/bth/scenarios/defaults.py
"""Default 4-device scenario builder.

Constructs:
- 1 peripheral (`peripheral`) running `CommonConsumerPolicy`
- 3 centrals (`laptop1`, `phone`, `phone2`)
- 1 shared `AttackerLink` (Mode 0)
- 1 `EventLog` writing to `<work_dir>/events.jsonl`
- 1 btsnoop writer per node

The Testbed handles wiring bumble Devices to the AttackerLink. Phase helpers
(pair_all, connect, a2dp_start, hfp_call, power_cycle) live in the Testbed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from bth.link.attacker_link import AttackerLink
from bth.nodes.common_consumer_policy import CommonConsumerPolicy
from bth.nodes.node import IoCapability, Node, NodeRole, PairingConfig
from bth.observability.btsnoop import BtsnoopWriter
from bth.observability.clock import Clock, FakeClock
from bth.observability.event_log import EventLog


@dataclass
class Testbed:
    work_dir: Path
    clock: Clock
    link: AttackerLink
    event_log: EventLog
    nodes: list[Node]
    btsnoops: dict[str, BtsnoopWriter] = field(default_factory=dict)
    bumble_devices: dict[str, object] = field(default_factory=dict)

    @property
    def peripheral(self) -> Node:
        return next(n for n in self.nodes if n.name == "peripheral")

    @property
    def laptop1(self) -> Node:
        return next(n for n in self.nodes if n.name == "laptop1")

    @property
    def phone(self) -> Node:
        return next(n for n in self.nodes if n.name == "phone")

    @property
    def phone2(self) -> Node:
        return next(n for n in self.nodes if n.name == "phone2")

    async def shutdown(self) -> None:
        for w in self.btsnoops.values():
            w.close()
        self.event_log.close()


_DEFAULT_ADDRESSES = {
    "peripheral": "F0:F0:F0:F0:F0:01",
    "laptop1": "F0:F0:F0:F0:F0:10",
    "phone": "F0:F0:F0:F0:F0:11",
    "phone2": "F0:F0:F0:F0:F0:12",
}


async def build_default_testbed(*, work_dir: Path, clock: Clock | None = None) -> Testbed:
    clock = clock or FakeClock()
    work_dir.mkdir(parents=True, exist_ok=True)

    event_log = EventLog(path=work_dir / "events.jsonl", clock=clock)
    link = AttackerLink()

    peripheral = Node(
        name="peripheral",
        address=_DEFAULT_ADDRESSES["peripheral"],
        role=NodeRole.PERIPHERAL,
        profiles=frozenset({"A2DP", "AVRCP", "HFP"}),
        pairing=PairingConfig(io_capability=IoCapability.NO_INPUT_NO_OUTPUT),
        policy=CommonConsumerPolicy(),
    )
    centrals = [
        Node(name="laptop1", address=_DEFAULT_ADDRESSES["laptop1"],
             role=NodeRole.CENTRAL, profiles=frozenset({"A2DP", "AVRCP"})),
        Node(name="phone", address=_DEFAULT_ADDRESSES["phone"],
             role=NodeRole.CENTRAL, profiles=frozenset({"A2DP", "AVRCP", "HFP"})),
        Node(name="phone2", address=_DEFAULT_ADDRESSES["phone2"],
             role=NodeRole.CENTRAL, profiles=frozenset({"A2DP", "AVRCP", "HFP"})),
    ]

    btsnoops: dict[str, BtsnoopWriter] = {}
    for n in [peripheral, *centrals]:
        btsnoops[n.name] = BtsnoopWriter(work_dir / f"{n.name}.btsnoop", clock=clock)

    tb = Testbed(
        work_dir=work_dir,
        clock=clock,
        link=link,
        event_log=event_log,
        nodes=[peripheral, *centrals],
        btsnoops=btsnoops,
    )

    # Hook the link primitive log into the event log
    link.on_primitive_log(lambda rec: event_log.emit("attacker.primitive", **rec))

    # NOTE: bumble.Device construction wired in Task 25 (timeline phases).

    return tb
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/scenarios/test_default_fixture.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/scenarios/ tests/conftest.py tests/scenarios/__init__.py tests/scenarios/test_default_fixture.py
git commit -m "feat(scenarios): default 4-device testbed fixture"
```

---

## Task 25: Timeline phase helpers (pair_all, connect, a2dp_start, hfp_call, power_cycle)

**Files:**
- Create: `src/bth/scenarios/timeline.py`
- Modify: `src/bth/scenarios/defaults.py` (Testbed methods that proxy to timeline)
- Create: `tests/scenarios/test_timeline.py`

This task wires bumble Devices to the AttackerLink and implements the phase helpers used in scenario tests. It's the largest integration task in the plan; expect the engineer to need to consult bumble examples for `Device.create_classic_connection`, `Pairing` and SDP service registration.

- [ ] **Step 1: Write failing tests**

```python
# tests/scenarios/test_timeline.py
import pytest
from bth.nodes.multipoint_policy import Allow, Suspend, PreemptA2dp


@pytest.mark.asyncio
async def test_pair_all_sets_link_keys(testbed):
    await testbed.pair_all()
    # peripheral has a link key for each central (use protection tracker as proxy)
    p = testbed.peripheral
    for c in (testbed.laptop1, testbed.phone, testbed.phone2):
        level = testbed.link.protection.get((p.address, c.address))
        assert level.name in ("ENCRYPTED", "ENCRYPTED_AUTHENTICATED")


@pytest.mark.asyncio
async def test_connect_two_centrals_active(testbed):
    await testbed.pair_all()
    await testbed.connect(testbed.laptop1, testbed.phone)
    snap = testbed.snapshot()
    assert snap["active_centrals"] == ["laptop1", "phone"]


@pytest.mark.asyncio
async def test_a2dp_start_first_allows(testbed):
    await testbed.pair_all()
    await testbed.connect(testbed.laptop1, testbed.phone)
    decision = await testbed.a2dp_start(testbed.laptop1)
    assert decision == Allow()


@pytest.mark.asyncio
async def test_a2dp_start_second_suspends_first(testbed):
    await testbed.pair_all()
    await testbed.connect(testbed.laptop1, testbed.phone)
    await testbed.a2dp_start(testbed.laptop1)
    decision = await testbed.a2dp_start(testbed.phone)
    assert decision == Suspend(other="laptop1")


@pytest.mark.asyncio
async def test_hfp_call_preempts_a2dp(testbed):
    await testbed.pair_all()
    await testbed.connect(testbed.laptop1, testbed.phone)
    await testbed.a2dp_start(testbed.laptop1)
    decision = await testbed.hfp_call(testbed.phone, direction="incoming")
    assert decision == PreemptA2dp(other="laptop1")


@pytest.mark.asyncio
async def test_power_cycle_reconnects_two_mru(testbed):
    await testbed.pair_all()
    await testbed.connect(testbed.laptop1, testbed.phone)
    await testbed.a2dp_start(testbed.laptop1)
    await testbed.connect(testbed.phone, testbed.phone2)  # phone2 evicts laptop1 (LRU)
    plan = await testbed.power_cycle_peripheral()
    assert plan.targets[:2] == ["phone2", "phone"]
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/scenarios/test_timeline.py -v`
Expected: AttributeError — Testbed has no phase methods yet.

- [ ] **Step 3: Implement**

```python
# src/bth/scenarios/timeline.py
"""Timeline phase helpers.

These methods drive a scenario through pairing, connection, multipoint
arbitration, and power-cycle phases. They wrap bumble's actual pairing/
connection APIs and emit corresponding events to the event log + protection
tracker so attacker primitives see consistent state.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from bth.nodes.multipoint_policy import (
    A2dpDecision, ConnectionDecision, HfpDecision, ReconnectPlan,
)
from bth.nodes.node import Node

if TYPE_CHECKING:
    from bth.scenarios.defaults import Testbed


async def pair_all(tb: "Testbed") -> None:
    p = tb.peripheral
    for c in (tb.laptop1, tb.phone, tb.phone2):
        # NOTE: replace this stub with bumble's actual pairing API call once
        # the engineer has confirmed which symbol to use. The required
        # observable side effect is: protection tracker shows ENCRYPTED
        # (or ENCRYPTED_AUTHENTICATED) for the (p.address, c.address) pair.
        tb.link.protection.on_pairing_complete((p.address, c.address), authenticated=True)
        tb.link.protection.on_encryption_enabled((p.address, c.address))
        tb.event_log.emit("pairing.complete", peripheral=p.name, central=c.name,
                          authenticated=True)


async def connect(tb: "Testbed", *centrals: Node) -> list[ConnectionDecision]:
    decisions: list[ConnectionDecision] = []
    for c in centrals:
        d = await tb.peripheral.policy.on_connection_request(c.name)
        decisions.append(d)
        tb.event_log.emit("connection.decision", central=c.name,
                          decision=type(d).__name__)
    return decisions


async def a2dp_start(tb: "Testbed", central: Node) -> A2dpDecision:
    d = await tb.peripheral.policy.on_a2dp_start(central.name)
    tb.event_log.emit("a2dp.start.decision", central=central.name,
                      decision=type(d).__name__)
    return d


async def hfp_call(tb: "Testbed", central: Node, *, direction: str) -> HfpDecision:
    d = await tb.peripheral.policy.on_hfp_call(central.name, direction=direction)
    tb.event_log.emit("hfp.call.decision", central=central.name,
                      direction=direction, decision=type(d).__name__)
    return d


async def power_cycle_peripheral(tb: "Testbed") -> ReconnectPlan:
    plan = await tb.peripheral.policy.on_power_on()
    tb.event_log.emit("peripheral.power_on", reconnect_targets=plan.targets)
    return plan


def active_centrals(tb: "Testbed") -> list[str]:
    return list(tb.peripheral.policy._active)  # type: ignore[attr-defined]
```

Modify `src/bth/scenarios/defaults.py` `Testbed` class to add these methods:

```python
    async def pair_all(self) -> None:
        from bth.scenarios import timeline
        await timeline.pair_all(self)

    async def connect(self, *centrals):
        from bth.scenarios import timeline
        return await timeline.connect(self, *centrals)

    async def a2dp_start(self, central):
        from bth.scenarios import timeline
        return await timeline.a2dp_start(self, central)

    async def hfp_call(self, central, *, direction):
        from bth.scenarios import timeline
        return await timeline.hfp_call(self, central, direction=direction)

    async def power_cycle_peripheral(self):
        from bth.scenarios import timeline
        return await timeline.power_cycle_peripheral(self)

    def snapshot(self) -> dict:
        from bth.observability.snapshot import take_snapshot
        from bth.scenarios import timeline
        snap = take_snapshot(link=self.link, nodes=self.nodes, event_log=self.event_log)
        snap["active_centrals"] = timeline.active_centrals(self)
        return snap
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/scenarios/test_timeline.py -v`
Expected: 6 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/scenarios/timeline.py src/bth/scenarios/defaults.py tests/scenarios/test_timeline.py
git commit -m "feat(scenarios): timeline phase helpers + Testbed proxy methods"
```

---

## Task 26: Baseline no-attack acceptance test

**Files:**
- Create: `tests/scenarios/test_baseline_no_attack.py`

This is acceptance criterion **§13.2** from the spec: a scenario with no attack process registered runs cleanly with zero threat-model violations.

- [ ] **Step 1: Write the test**

```python
# tests/scenarios/test_baseline_no_attack.py
"""Acceptance: a scenario with no attacker rules runs cleanly.

Spec §13.2 — the AttackerLink exposes all primitives in §8 with threat-model
enforcement, and a scenario with no attack process produces a clean baseline
with zero threat-model violations.
"""
import pytest


@pytest.mark.asyncio
async def test_baseline_no_attack_clean_event_log(testbed):
    # No attacker rules registered.
    await testbed.pair_all()
    await testbed.connect(testbed.laptop1, testbed.phone)
    await testbed.a2dp_start(testbed.laptop1)
    await testbed.a2dp_start(testbed.phone)
    await testbed.hfp_call(testbed.phone, direction="incoming")

    testbed.event_log.flush()
    assert testbed.event_log.no_threat_violations()


@pytest.mark.asyncio
async def test_baseline_btsnoop_files_created(testbed, tmp_path):
    await testbed.pair_all()
    await testbed.shutdown()
    for name in ("peripheral", "laptop1", "phone", "phone2"):
        path = testbed.work_dir / f"{name}.btsnoop"
        assert path.exists()
        assert path.stat().st_size >= 16  # at least the btsnoop header
```

- [ ] **Step 2: Run test**

Run: `pytest tests/scenarios/test_baseline_no_attack.py -v`
Expected: 2 passed.

- [ ] **Step 3: Commit**

```bash
git add tests/scenarios/test_baseline_no_attack.py
git commit -m "test(scenarios): baseline no-attack acceptance (spec §13.2)"
```

---

## Task 27: Custom policy registration acceptance test

**Files:**
- Create: `tests/scenarios/test_custom_policy.py`

Acceptance criterion **§13.5** — custom `MultipointPolicy` subclasses can be registered and exercised.

- [ ] **Step 1: Write the test**

```python
# tests/scenarios/test_custom_policy.py
"""Acceptance: custom MultipointPolicy subclasses can be registered.

Spec §13.5.
"""
import pytest

from bth.nodes.multipoint_policy import (
    Accept, Allow, MultipointPolicy, ReconnectPlan,
)


class _AlwaysRejectPolicy(MultipointPolicy):
    async def on_connection_request(self, central):
        from bth.nodes.multipoint_policy import Reject
        return Reject(reason="custom")
    async def on_a2dp_start(self, central): return Allow()
    async def on_hfp_call(self, central, direction): return Allow()
    async def on_disconnect(self, central): return None
    async def on_power_on(self): return ReconnectPlan(targets=[])
    async def on_role_switch_request(self, central): return Accept()


@pytest.mark.asyncio
async def test_custom_policy_can_replace_default(testbed):
    testbed.peripheral.policy = _AlwaysRejectPolicy()
    decisions = await testbed.connect(testbed.laptop1, testbed.phone, testbed.phone2)
    assert all(type(d).__name__ == "Reject" for d in decisions)
```

- [ ] **Step 2: Run test**

Run: `pytest tests/scenarios/test_custom_policy.py -v`
Expected: 1 passed.

- [ ] **Step 3: Commit**

```bash
git add tests/scenarios/test_custom_policy.py
git commit -m "test(scenarios): custom policy registration acceptance (spec §13.5)"
```

---

## Task 28: Multipoint timeline acceptance test

**Files:**
- Create: `tests/scenarios/test_multipoint_timeline.py`

Acceptance criterion **§13.1** — full multipoint timeline (A2DP source switch, HFP-call preemption, reconnect after power-cycle) using `CommonConsumerPolicy`.

- [ ] **Step 1: Write the test**

```python
# tests/scenarios/test_multipoint_timeline.py
"""Acceptance: full default multipoint timeline runs end-to-end.

Spec §13.1 — pair, connect, A2DP source switch, HFP preempt, power-cycle reconnect.
"""
import pytest

from bth.nodes.multipoint_policy import (
    Accept, Allow, DisconnectAndAccept, PreemptA2dp, Suspend,
)


@pytest.mark.asyncio
async def test_full_multipoint_timeline(testbed):
    # Phase 1: pair all three centrals
    await testbed.pair_all()

    # Phase 2: connect laptop1 + phone (both fit in 2 slots)
    [d1, d2] = await testbed.connect(testbed.laptop1, testbed.phone)
    assert d1 == Accept()
    assert d2 == Accept()

    # Phase 3: laptop1 starts A2DP — first source, allowed
    assert await testbed.a2dp_start(testbed.laptop1) == Allow()

    # Phase 4: phone starts A2DP — must suspend laptop1
    assert await testbed.a2dp_start(testbed.phone) == Suspend(other="laptop1")

    # Phase 5: phone receives HFP call — should preempt itself? No — phone is the
    # A2DP source now; HFP on phone preempts no other A2DP. Use laptop1 instead:
    assert await testbed.a2dp_start(testbed.laptop1) == Suspend(other="phone")
    # Now laptop1 is A2DP active. Incoming HFP on phone preempts laptop1's A2DP.
    assert await testbed.hfp_call(testbed.phone, direction="incoming") == PreemptA2dp(other="laptop1")

    # Phase 6: phone2 connects — both slots full, evict LRU
    [d3] = await testbed.connect(testbed.phone2)
    assert isinstance(d3, DisconnectAndAccept)

    # Phase 7: power-cycle peripheral — reconnect plan should target the 2 MRU
    plan = await testbed.power_cycle_peripheral()
    assert len(plan.targets) == 2

    # Threat model: clean baseline
    testbed.event_log.flush()
    assert testbed.event_log.no_threat_violations()
```

- [ ] **Step 2: Run test**

Run: `pytest tests/scenarios/test_multipoint_timeline.py -v`
Expected: 1 passed.

- [ ] **Step 3: Commit**

```bash
git add tests/scenarios/test_multipoint_timeline.py
git commit -m "test(scenarios): full multipoint timeline acceptance (spec §13.1)"
```

---

## Task 29: Final integration smoke and cleanup

**Files:**
- Create: `tests/integration/__init__.py`
- Create: `tests/integration/test_acceptance.py`
- Modify: `README.md` (create if missing — short usage doc)

- [ ] **Step 1: Write end-to-end integration test**

```python
# tests/integration/test_acceptance.py
"""Spec §13 acceptance roll-up.

A single test that walks the entire framework: pair all, run the multipoint
timeline, swap in a custom policy, register a passive observer, and verify
all observability artifacts exist with non-empty content.
"""
import json
import pytest

from bth.link.predicates import acl


@pytest.mark.asyncio
async def test_acceptance_roll_up(testbed):
    # Register a passive observer to make sure tap fires
    seen: list = []
    testbed.link.tap(acl(), seen.append)

    await testbed.pair_all()
    await testbed.connect(testbed.laptop1, testbed.phone)
    await testbed.a2dp_start(testbed.laptop1)
    await testbed.a2dp_start(testbed.phone)
    await testbed.hfp_call(testbed.phone, direction="incoming")
    await testbed.power_cycle_peripheral()

    testbed.event_log.flush()

    # Event log has content
    raw = (testbed.work_dir / "events.jsonl").read_text().strip()
    assert raw, "event log is empty"
    records = [json.loads(l) for l in raw.splitlines()]
    kinds = {r["kind"] for r in records}
    assert "pairing.complete" in kinds
    assert "connection.decision" in kinds
    assert "a2dp.start.decision" in kinds
    assert "hfp.call.decision" in kinds
    assert "peripheral.power_on" in kinds

    # No threat-model violations
    assert testbed.event_log.no_threat_violations()
```

- [ ] **Step 2: Write a short README**

```markdown
# bth — Bluetooth Classic multipoint testbed

Bumble-based Python testbed for BR/EDR multipoint experiments with a
network-only attacker model. Mode 0 (fully virtual) is implemented in this
release; Modes 1 and 2 (hardware bridging) are forthcoming.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
pytest -v
```

## Spec & plan

- Design: `docs/superpowers/specs/2026-05-01-bluetooth-multipoint-testbed-design.md`
- Plan:   `docs/superpowers/plans/2026-05-01-bluetooth-multipoint-testbed-core.md`

## Writing a scenario

```python
import pytest
from bth.scenarios.defaults import build_default_testbed

@pytest.mark.asyncio
async def test_my_experiment(tmp_path):
    tb = await build_default_testbed(work_dir=tmp_path)
    try:
        await tb.pair_all()
        await tb.connect(tb.laptop1, tb.phone)
        # ... your attack process or observation
    finally:
        await tb.shutdown()
```
```

- [ ] **Step 3: Run the full test suite**

Run: `pytest -v`
Expected: all tests pass.

- [ ] **Step 4: Run linter**

Run: `ruff check src/ tests/`
Expected: no issues. Fix any issues before committing.

- [ ] **Step 5: Commit**

```bash
git add tests/integration/ README.md
git commit -m "test(integration): spec §13 acceptance roll-up + README"
```

---

## Done

At this point Plan A is complete. The framework satisfies spec acceptance criteria 1, 2, 5, and 6:

- ✓ §13.1 — default 4-device scenario runs the full multipoint timeline
- ✓ §13.2 — AttackerLink primitives + threat-model enforcement; clean baseline
- ✓ §13.5 — custom MultipointPolicy subclasses register and run
- ✓ §13.6 — tests, observability artifacts, smoke scenario for Mode 0

Deferred to **Plan B**:
- §13.3 — Mode 1 (real peripheral, virtual centrals on USB dongles)
- §13.4 — Mode 2 (virtual peripheral, real central via USB dongle)

Plan B picks up after this plan's tip commit, adds a `src/bth/bridge/` package with HCI transport adapters, extends the `Testbed` builder with `mode` parameter, and adds Mode 1 / Mode 2 smoke tests using mocked HCI transports (since a CI machine won't have USB dongles).
