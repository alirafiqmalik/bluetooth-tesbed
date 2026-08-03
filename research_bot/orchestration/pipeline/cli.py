#!/usr/bin/env python3
"""Operator CLI for the campaign pipeline.

Usage:
    python3 -m research_bot.orchestration.pipeline.cli status <campaign_id>
    python3 -m research_bot.orchestration.pipeline.cli step   <campaign_id>
    python3 -m research_bot.orchestration.pipeline.cli run    <campaign_id> [--to STATE]
    python3 -m research_bot.orchestration.pipeline.cli gate   <campaign_id> <gate1|gate2> approve --approver NAME [--note NOTE]
    python3 -m research_bot.orchestration.pipeline.cli gate   <campaign_id> <gate1|gate2> revoke
"""
from __future__ import annotations

import argparse
import sys

from .campaign import Campaign
from .runner import STATE_SEQUENCE, PipelineRunner, pending_stage_name


def cmd_status(args: argparse.Namespace) -> int:
    campaign = Campaign.load(args.campaign_id)
    print(f"{campaign.campaign_id}: {campaign.state}")
    for gate in ("gate1", "gate2"):
        g = campaign.manifest.get("gates", {}).get(gate, {})
        print(f"  {gate}: approved={g.get('approved', False)}")
    return 0


def cmd_step(args: argparse.Namespace) -> int:
    campaign = Campaign.load(args.campaign_id)
    ran = pending_stage_name(campaign.state)
    result = PipelineRunner().step(campaign)
    print(f"[{ran}] {result.note} -- now pending: {campaign.state}")
    return 0 if result.ok else 1


def cmd_run(args: argparse.Namespace) -> int:
    campaign = Campaign.load(args.campaign_id)
    target = args.to or "FEEDBACK"
    if target not in STATE_SEQUENCE:
        print(f"unknown target state {target!r}, must be one of {STATE_SEQUENCE}", file=sys.stderr)
        return 2
    result = PipelineRunner().run_to(campaign, target)
    print(f"{result.note} -- now pending: {campaign.state}")
    return 0 if result.ok else 1


def cmd_gate(args: argparse.Namespace) -> int:
    campaign = Campaign.load(args.campaign_id)
    gates = campaign.manifest.setdefault("gates", {})
    entry = gates.setdefault(args.gate, {})
    if args.action == "approve":
        entry["approved"] = True
        entry["approver"] = args.approver
        entry["note"] = args.note or ""
    else:
        entry["approved"] = False
        entry["note"] = args.note or "revoked"
    campaign.save()
    print(f"{args.gate}: approved={entry['approved']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("status")
    p.add_argument("campaign_id")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("step")
    p.add_argument("campaign_id")
    p.set_defaults(func=cmd_step)

    p = sub.add_parser("run")
    p.add_argument("campaign_id")
    p.add_argument("--to", default=None, help="target state, default FEEDBACK (one full cycle)")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("gate")
    p.add_argument("campaign_id")
    p.add_argument("gate", choices=["gate1", "gate2"])
    p.add_argument("action", choices=["approve", "revoke"])
    p.add_argument("--approver", default="user (single-operator mode)")
    p.add_argument("--note", default=None)
    p.set_defaults(func=cmd_gate)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
