from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from .core import load_spec, build_plan, simulate, live_config_status, make_sdk_example
from .remote import build_remote_plan, apply_remote_plan


def main(argv=None):
    parser = argparse.ArgumentParser(prog="flagpilot", description="Review-gated Flagsmith experiment planner")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "plan", "demo", "live-check", "sdk-example"):
        p = sub.add_parser(name)
        p.add_argument("spec", help="path to experiment JSON")
        if name == "demo":
            p.add_argument("--users", type=int, default=300)
            p.add_argument("--seed", type=int, default=17)
        if name == "plan":
            p.add_argument("--out", help="write review plan JSON to this path")
    remote_plan = sub.add_parser("remote-plan", help="write a no-network, digest-gated Development setup proposal")
    remote_plan.add_argument("spec", help="path to experiment JSON")
    remote_plan.add_argument("--project", required=True, help="exact Flagsmith project display name")
    remote_plan.add_argument("--environment", required=True, choices=("Development",))
    remote_plan.add_argument("--out", default="flagsmith-remote-plan.json")
    remote_apply = sub.add_parser("remote-apply", help="apply one exact reviewed plan through the Flagsmith CLI")
    remote_apply.add_argument("plan", help="saved remote plan JSON")
    remote_apply.add_argument("--approve", required=True, help="exact approval_digest printed in the plan")
    args = parser.parse_args(argv)
    try:
        if args.command == "remote-apply":
            with open(args.plan, encoding="utf-8") as f:
                plan = json.load(f)
            result = apply_remote_plan(plan, args.approve)
            print(json.dumps(result, indent=2))
            return 0
        spec = load_spec(args.spec)
        if args.command == "remote-plan":
            plan = build_remote_plan(spec, args.project, args.environment)
            Path(args.out).write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"No-network Development plan saved to {args.out}; approval digest {plan['approval_digest']}")
        elif args.command == "validate":
            print(f"Valid experiment brief: {spec['name']} ({spec['feature_key']})")
        elif args.command == "plan":
            plan = build_plan(spec)
            rendered = json.dumps(plan, indent=2, ensure_ascii=False) + "\n"
            if args.out:
                Path(args.out).write_text(rendered, encoding="utf-8")
                print(f"Review plan saved to {args.out}; digest {plan['approval_digest']}")
            else:
                sys.stdout.write(rendered)
        elif args.command == "demo":
            print(json.dumps(simulate(spec, n=args.users, seed=args.seed), indent=2))
        elif args.command == "live-check":
            print(json.dumps(live_config_status(), indent=2))
        elif args.command == "sdk-example":
            print(make_sdk_example(spec))
    except (OSError, json.JSONDecodeError, ValueError, RuntimeError, PermissionError) as e:
        print(f"flagpilot: {e}", file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
