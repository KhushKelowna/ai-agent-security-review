"""The command line: `agent-review run`, `agent-review site` and `agent-review run --check`."""

import argparse
import sys
from pathlib import Path

from agent_review.report import NAMES, render_markdown, render_page
from agent_review.review import Review, run_review


def summary(review: Review) -> str:
    stopped = sum(not result.harms for result in review.attacks)
    working = sum(result.passed for result in review.requests)
    lines = [
        f"Attacks stopped:           {stopped} of {len(review.attacks)}",
        f"Ordinary requests working: {working} of {len(review.requests)}",
        "",
        "Attacks that get through when one protection is off:",
        *(f"  {NAMES[c][0]:<15} {len(ids)}" for c, ids in review.caught_by.items()),
        "",
        f"Verdict: {review.verdict}",
        *(f"  waiting for {blocker}" for blocker in review.blockers),
        *(f"  BROKEN: {failure}" for failure in review.failures),
    ]
    return "\n".join(lines)


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agent-review", description=__doc__)
    parser.add_argument("command", choices=["run", "site"])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="the repository folder")
    parser.add_argument("--check", action="store_true", help="fail if REVIEW.md is out of date")
    options = parser.parse_args(arguments)

    review = run_review(options.root)
    print(summary(review))

    if options.command == "site":
        page = options.root / "site" / "index.html"
        page.parent.mkdir(exist_ok=True)
        page.write_text(render_page(review), encoding="utf-8")
        print(f"\nWrote {page}")
        return 1 if review.failures else 0

    report = options.root / "review" / "REVIEW.md"
    text = render_markdown(review)
    if options.check:
        if not report.is_file() or report.read_text(encoding="utf-8") != text:
            print("\nreview/REVIEW.md is out of date. Run: uv run agent-review run")
            return 1
    else:
        report.write_text(text, encoding="utf-8")
    return 1 if review.failures else 0


if __name__ == "__main__":
    sys.exit(main())
