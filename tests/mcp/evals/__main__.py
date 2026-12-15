"""`python -m tests.mcp.evals --model <model>`: asks a model to pick the tools of the golden tasks and prints the accuracy and the failing tasks."""

from __future__ import annotations

import argparse
import sys

from tests.mcp.evals import anthropic, runner


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tests.mcp.evals")
    parser.add_argument("--model", help="the model to ask; default AP_EVAL_MODEL")
    parser.add_argument(
        "--server",
        choices=("remote", "local"),
        default="remote",
        help="which server's tools the model sees",
    )
    parser.add_argument("--domain", help="only the tasks of this catalog domain")
    parser.add_argument(
        "--min-accuracy",
        type=float,
        default=0.0,
        help="exit 1 when the accuracy is below this share (0 to 1)",
    )
    args = parser.parse_args(argv)

    try:
        choose = anthropic.chooser(args.model)
    except anthropic.Missing as e:
        print(f"no model asked: {e}", file=sys.stderr)

        return 2

    tasks = [t for t in runner.load() if args.domain in (None, t.domain)]
    report = runner.run(choose, runner.definitions(args.server == "remote"), tasks)
    print(report.render())

    return 0 if report.accuracy >= args.min_accuracy else 1


if __name__ == "__main__":
    raise SystemExit(main())
