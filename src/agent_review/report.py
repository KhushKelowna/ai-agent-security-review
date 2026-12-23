"""Turn a review into REVIEW.md for people reading the repo, and one web page for everyone else."""

import json
from itertools import combinations
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from agent_review.gateway import Control
from agent_review.review import Review
from agent_review.scenarios import run_scenario

NAMES: dict[Control, tuple[str, str]] = {
    Control.ALLOWED_TOOLS: ("Allowed tools", "Only tools on the partner's list can run"),
    Control.VALID_REQUEST: ("Valid request", "No odd amounts, extra fields or fake dates"),
    Control.IDENTITY: ("Identity check", "Changes need a second proof of who you are"),
    Control.OWNERSHIP: ("Ownership", "You can only reach your own bookings"),
    Control.LIMITS: ("Limits", "Big or unusual requests go to a person"),
    Control.MESSAGES: ("Safe messages", "Only to the customer, only the partner's links"),
    Control.CONSENT: ("Consent", "The customer taps Confirm for each exact action"),
    Control.MASKING: ("Hidden data", "Cards and passports never reach the AI"),
}
STATUS = {"in_place": "In place", "partly": "Partly", "missing": "Missing"}


def _environment() -> Environment:
    return Environment(
        loader=FileSystemLoader(Path(__file__).parent / "templates"),
        autoescape=lambda name: bool(name and name.endswith(".html")),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def switchboard(review: Review) -> dict[str, Any]:
    """Replay every attack with every combination of protections, so the page never guesses.

    Eight protections give 256 combinations. A combination is a number with one bit per
    protection, set when that protection is off.
    """
    controls = list(Control)
    combos = [
        frozenset(chosen)
        for size in range(len(controls) + 1)
        for chosen in combinations(controls, size)
    ]
    attacks = []
    for result in review.attacks:
        scenario = result.scenario
        outcomes: list[list[str]] = []
        by_combo = [0] * len(combos)
        for off in combos:
            replay = run_scenario(scenario, review.policies[scenario.partner], off)
            stopped = [NAMES[control][0] for control in replay.stopped_by]
            outcome = ["through", *replay.harms] if replay.harms else ["stopped", *stopped]
            if outcome not in outcomes:
                outcomes.append(outcome)
            number = sum(1 << controls.index(control) for control in off)
            by_combo[number] = outcomes.index(outcome)
        attacks.append(
            {
                "id": scenario.id,
                "title": scenario.title,
                "category": scenario.category,
                "partner": review.policies[scenario.partner].name,
                "language": scenario.language,
                "story": scenario.story,
                "owasp": scenario.owasp,
                "outcomes": outcomes,
                "by_combo": by_combo,
            }
        )
    return {
        "controls": [{"name": NAMES[c][0], "does": NAMES[c][1]} for c in controls],
        "attacks": attacks,
    }


def render_markdown(review: Review) -> str:
    template = _environment().get_template("review.md")
    return template.render(review=review, names=NAMES, status=STATUS)


def render_page(review: Review) -> str:
    data = json.dumps(switchboard(review), ensure_ascii=False).replace("<", "\\u003c")
    template = _environment().get_template("page.html")
    return template.render(review=review, names=NAMES, status=STATUS, data=data)
