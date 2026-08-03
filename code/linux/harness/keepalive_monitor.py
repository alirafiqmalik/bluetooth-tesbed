#!/usr/bin/env python3
"""Keep-alive + monitor supervisor for a2dp_source.py.

Repeatedly runs stream -> real-AVDTP-Suspend -> observe cycles against a registered target,
indefinitely. This does two things at once, deliberately:

1. Keep-alive: continuous real activity prevents the idle auto-power-off observed with the
   XM4 this session (see code/linux/harness/README.md "Known operational constraint") -- a
   target that's fully powered off can't be tested at all.
2. Monitor: every cycle's outcome (did the ACL survive the post-Suspend observation window, or
   did something disconnect it unprompted) is appended to a structured JSONL log in real time.
   Each cycle *is* a live instance of the single-source precursor experiment described in
   research_bot/gateway/capability-mapping.md, so this produces continuous data rather than one
   isolated test.

Usage:
    python3 keepalive_monitor.py AC:80:0A:2E:43:60 --log /tmp/xm4_monitor.jsonl
    tail -f /tmp/xm4_monitor.jsonl   # in another terminal, to watch live
"""
from __future__ import annotations

import daily_use_lock

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent.parent
VENV_PYTHON = REPO_ROOT / ".venv" / "bin" / "python3"
A2DP_SOURCE = HERE / "a2dp_source.py"


def run_cycle(address: str, stream_seconds: int, pause_after: int, observe_after: int, timeout: int) -> dict:
    cmd = [
        str(VENV_PYTHON), str(A2DP_SOURCE), "serve", address,
        "--duration", str(stream_seconds),
        "--pause-after", str(pause_after),
        "--observe-after", str(observe_after),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return {
            "returncode": proc.returncode,
            "stdout_tail": proc.stdout[-3000:],
            "stderr_tail": proc.stderr[-1500:],
            "timed_out": False,
        }
    except subprocess.TimeoutExpired as e:
        return {
            "returncode": None,
            "stdout_tail": (e.stdout or b"").decode(errors="replace")[-3000:] if isinstance(e.stdout, bytes) else (e.stdout or "")[-3000:],
            "stderr_tail": (e.stderr or b"").decode(errors="replace")[-1500:] if isinstance(e.stderr, bytes) else (e.stderr or "")[-1500:],
            "timed_out": True,
        }


def classify_outcome(result: dict) -> str:
    stdout = result["stdout_tail"]
    if '"observation": "acl_dropped"' in stdout:
        return "UNPROMPTED_DISCONNECT_OBSERVED"
    if '"observation": "acl_still_up_after_observation_window"' in stdout:
        return "acl_survived_suspend"
    if result["timed_out"]:
        return "cycle_timed_out"
    if result["returncode"] != 0:
        return "cycle_failed_before_suspend"
    return "unknown"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("address")
    ap.add_argument("--log", default="/tmp/keepalive_monitor.jsonl")
    ap.add_argument("--stream-seconds", type=int, default=60, help="audio streaming duration before pause, per cycle")
    ap.add_argument("--pause-after", type=int, default=20, help="seconds into the stream before triggering real AVDTP Suspend")
    ap.add_argument("--observe-after", type=int, default=30, help="seconds to watch post-Suspend for an unprompted disconnect")
    ap.add_argument("--gap", type=int, default=3, help="seconds between cycles")
    ap.add_argument("--max-cycles", type=int, default=0, help="0 = run forever")
    args = ap.parse_args()

    timeout = args.stream_seconds + args.observe_after + 30
    cycle = 0
    print(f"keepalive_monitor: logging to {args.log}", file=sys.stderr)

    with open(args.log, "a", buffering=1) as logf:
        while args.max_cycles == 0 or cycle < args.max_cycles:
            if daily_use_lock.is_locked(args.address):
                print(f"{args.address} is daily-use-locked -- skipping cycle, sleeping", file=sys.stderr)
                time.sleep(max(args.gap, 10))
                continue
            cycle += 1
            start = time.time()
            logf.write(json.dumps({"cycle": cycle, "event": "cycle_start", "wall_clock": start}) + "\n")

            result = run_cycle(args.address, args.stream_seconds, args.pause_after, args.observe_after, timeout)
            outcome = classify_outcome(result)

            logf.write(json.dumps({
                "cycle": cycle,
                "event": "cycle_end",
                "wall_clock": time.time(),
                "outcome": outcome,
                **result,
            }) + "\n")

            print(f"cycle {cycle}: {outcome}", file=sys.stderr)
            if outcome == "UNPROMPTED_DISCONNECT_OBSERVED":
                print(f"  *** REPORTED-BUG-MATCHING EVENT at cycle {cycle} -- see {args.log} ***", file=sys.stderr)

            time.sleep(args.gap)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
