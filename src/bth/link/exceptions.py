"""Link-layer exception types."""
from __future__ import annotations


class ThreatModelViolation(RuntimeError):
    """Raised when an active primitive is invoked against a frame whose
    cryptographic protection forbids it under the network-only threat model."""
