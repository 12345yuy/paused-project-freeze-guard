"""Command-line entry point for paused-project-freeze-guard."""

import argparse
import json

from src.freeze_guard import evaluate_freeze


def build_parser():
    parser = argparse.ArgumentParser(
        prog="paused-project-freeze-guard",
        description="Check whether a paused project is actually frozen.",
    )
    parser.add_argument("--paused", action="store_true")
    parser.add_argument("--watcher-enabled", action="store_true")
    parser.add_argument("--watcher-next-run", default=None)
    parser.add_argument("--pending", action="append", default=[])
    parser.add_argument("--restart-order", action="store_true")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    result = evaluate_freeze(
        paused=args.paused,
        watcher_enabled=args.watcher_enabled,
        watcher_next_run_iso=args.watcher_next_run,
        pending_items=args.pending,
        restart_order_given=args.restart_order,
    )
    print(json.dumps(result))
    if result["status"] == "freeze_incomplete":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
