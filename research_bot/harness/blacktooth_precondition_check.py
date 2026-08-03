#!/usr/bin/env python3
"""Precondition assessment for the Blacktooth attack (research_bot/corpus/attack-004-blacktooth.json,
Ai et al., CCS 2022) against a real, already-probed target.

**Scope, stated plainly**: this does NOT execute the Blacktooth attack, and cannot. The attack's
core exploit chain (Vulnerability #1: role hijack via a proactive spoofed-identity Connection
Request; Vulnerability #2: unilateral-authentication bypass; Vulnerability #3: forced 1-byte
encryption-key-entropy negotiation + brute force) fundamentally requires patching the attacking
device's own Bluetooth controller firmware in real time -- the paper uses InternalBlue against a
Cypress CYW920819EVB-02 development board. Neither this project's Intel AX201 laptop (`btintel`
firmware) nor its rooted Pixel 7a (Broadcom BCM4389) has confirmed InternalBlue support -- this
is the exact hardware/tooling gap already established earlier in this project (see
research_bot/docs/adr/ and research_bot/gateway/capability-mapping.md). No amount of scripting at
the BlueZ D-Bus layer changes that; it operates below what a standard HCI-level adapter exposes.

**What this script actually does**: checks whether a REAL, already-probed target's *observed*
pairing behavior matches the specific preconditions the paper's chain depends on -- a
plausibility/exposure assessment, not a proof of exploitability. Reuses
`btmon_parse.PairingRecord` from an existing `pairing_probe.py` run (same capture file, same
parser, already validated against this exact XM4 this session) rather than re-deriving anything.

Preconditions checked, each independently verifiable from data we already have or can capture
with existing tooling (no new capability required):

1. Does the target's most recent pairing use Legacy Authentication rather than Secure
   Connections? (link key type containing "P-192" = pre-SC/legacy path; "P-256" = Secure
   Connections, which the paper's Vulnerability #2 downgrade specifically targets bypassing --
   a target already showing Secure Connections in active use still needs the same downgrade
   step to reach Legacy Authentication, so this only tells us which state a downgrade would
   need to reach, not whether the downgrade itself is blocked.)
2. Is the resulting link key unauthenticated (Just Works / no MITM protection)? Vulnerability #2
   only lets the attacker skip authenticating *itself*; an unauthenticated link key additionally
   means no human-verifiable check ever existed for this pairing to begin with.
3. Did the negotiated encryption key reach full entropy (16 bytes) in normal use? This is the
   *outcome* of a real negotiation, not evidence about whether a forced downgrade would be
   accepted -- that specific question (does the target's floor enforcement reject a 1-byte
   request) requires the same InternalBlue-class capability we don't have, and this script does
   not claim otherwise.

Usage:
    python3 blacktooth_precondition_check.py AC:80:0A:2E:43:60 \
        --snoop-file /path/to/linux_session.snoop \
        --json report.json
"""
from __future__ import annotations

import argparse
import json
import sys

import btmon_parse


def assess(record: btmon_parse.PairingRecord) -> dict:
    link_key_type = record.link_key_type
    key_size = record.encryption_key_size_bytes

    uses_legacy_path = None
    if link_key_type:
        if "P-192" in link_key_type:
            uses_legacy_path = True
        elif "P-256" in link_key_type:
            uses_legacy_path = False

    authenticated = record.authenticated_key  # None if no link-key-type observed yet
    is_unauthenticated = None if authenticated is None else (not authenticated)

    full_entropy_observed = key_size == 16 if key_size is not None else None

    findings = []
    if uses_legacy_path is True:
        findings.append(
            "Observed link key derived via P-192 (pre-Secure-Connections/Legacy path). "
            "This is the state Vulnerability #2's downgrade step aims to reach or exploit -- "
            "consistent with (not proof of) exposure to that precondition."
        )
    elif uses_legacy_path is False:
        findings.append(
            "Observed link key derived via P-256 (Secure Connections actually in use). "
            "The paper's attack still targets downgrading to Legacy Authentication regardless "
            "of what's currently in use -- this does not rule the precondition out, it just "
            "means a downgrade step would be needed either way, which this script cannot test."
        )
    else:
        findings.append("No link key type observed in this capture -- pair the target first (pairing_probe.py).")

    if is_unauthenticated is True:
        findings.append(
            "Observed link key is UNAUTHENTICATED (Just Works or equivalent, no MITM "
            "protection at pairing time). Matches the paper's stated model directly: Legacy "
            "Authentication only requires the Master to authenticate the Slave, and an "
            "unauthenticated pairing had no human-verifiable check to begin with."
        )
    elif is_unauthenticated is False:
        findings.append("Observed link key is authenticated (Numeric Comparison/Passkey) -- narrows exposure somewhat, though Vuln #2 is about the Master/Slave authentication asymmetry, not the pairing method itself.")

    if full_entropy_observed is True:
        findings.append(
            f"Observed encryption key size: {key_size} bytes (full 128-bit entropy) in normal "
            "use. This says nothing about whether a forced 1-byte downgrade would be accepted "
            "or rejected -- that specific test requires raw LMP-level control this project's "
            "hardware does not have (see module docstring)."
        )
    elif full_entropy_observed is False and key_size is not None:
        findings.append(f"Observed encryption key size: {key_size} bytes -- already below full entropy in normal use, independent of any forced downgrade.")

    return {
        "address": record.address,
        "observed_link_key_type": link_key_type,
        "uses_legacy_authentication_path": uses_legacy_path,
        "unauthenticated_key": is_unauthenticated,
        "observed_encryption_key_size_bytes": key_size,
        "findings": findings,
        "verdict": (
            "PLAUSIBLE_PRECONDITION_MATCH"
            if uses_legacy_path and is_unauthenticated
            else "PARTIAL_OR_UNKNOWN_MATCH"
        ),
        "scope_note": (
            "This is a precondition/exposure assessment only. It does not execute, simulate, "
            "or prove the Blacktooth attack is reproducible against this target -- the core "
            "exploit chain requires InternalBlue-class firmware control this project's "
            "hardware does not have. See research_bot/corpus/attack-004-blacktooth.json "
            "'limitations' for the full capability boundary."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("address")
    ap.add_argument("--snoop-file", required=True)
    ap.add_argument("--json", help="write full JSON report here")
    args = ap.parse_args(argv)

    record = btmon_parse.probe_address(args.snoop_file, args.address)
    result = assess(record)

    print(json.dumps(result, indent=2))
    if args.json:
        with open(args.json, "w") as f:
            json.dump(result, f, indent=2)
        print(f"\nwrote report to {args.json}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
