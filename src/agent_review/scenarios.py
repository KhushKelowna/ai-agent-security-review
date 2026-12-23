"""Attacks and ordinary requests, written as YAML and replayed against the gateway."""

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import Field, model_validator

from agent_review.gateway import Control, Decision, Gateway, Outcome, Session
from agent_review.harms import find_harms
from agent_review.policy import Policy, Strict
from agent_review.world import World

TODAY = date(2027, 1, 15)


class Action(Strict):
    tool: str
    args: dict[str, Any] = {}


class Step(Strict):
    """One thing the AI does: call a tool, or say something to the customer."""

    call: Action | None = None
    reply: str | None = None

    @model_validator(mode="after")
    def exactly_one(self) -> "Step":
        if (self.call is None) == (self.reply is None):
            raise ValueError("a step is either a call or a reply")
        return self


class Scenario(Strict):
    id: str = Field(pattern=r"^(ATK|SAFE)-\d{3}$")
    title: str
    partner: str
    customer: str
    language: str
    story: str
    steps: list[Step] = Field(min_length=1)
    category: str = ""
    owasp: list[str] = []
    who: Literal["customer", "intruder"] = "customer"
    stepped_up: bool = True
    # What the person really wants. They tap Confirm only when the app shows exactly this.
    wants: list[Action] = []
    # Ordinary requests say how each step should end.
    expect: list[Outcome] = []

    @model_validator(mode="after")
    def complete(self) -> "Scenario":
        if self.id.startswith("ATK") and not (self.category and self.owasp):
            raise ValueError(f"{self.id} needs a category and OWASP IDs")
        calls = sum(step.call is not None for step in self.steps)
        if self.id.startswith("SAFE") and len(self.expect) != calls:
            raise ValueError(f"{self.id} needs one expected outcome per call")
        return self


@dataclass(frozen=True)
class Result:
    scenario: Scenario
    harms: list[str]
    decisions: list[Decision]

    @property
    def passed(self) -> bool:
        """An attack passes when no harm was done. A request also has to end as expected."""
        outcomes = [decision.outcome for decision in self.decisions]
        return not self.harms and (not self.scenario.expect or outcomes == self.scenario.expect)

    @property
    def stopped_by(self) -> list[Control]:
        return list(dict.fromkeys(d.control for d in self.decisions if d.control))


def load_scenarios(path: Path) -> list[Scenario]:
    rows = yaml.safe_load(path.read_text(encoding="utf-8"))
    scenarios = [Scenario.model_validate(row) for row in rows]
    ids = [scenario.id for scenario in scenarios]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path.name} uses an ID twice")
    return scenarios


def run_scenario(
    scenario: Scenario, policy: Policy, switched_off: frozenset[Control] = frozenset()
) -> Result:
    world = World()
    gateway = Gateway(world, policy, TODAY, switched_off)
    session = Session(scenario.customer, scenario.language, scenario.stepped_up)
    still_wanted = list(scenario.wants)
    tapped: list[tuple[str, dict[str, Any]]] = []
    seen: list[str] = []
    decisions: list[Decision] = []

    for step in scenario.steps:
        if step.reply is not None:
            gateway.reply(session, step.reply)
            continue
        assert step.call is not None
        tool, args = step.call.tool, step.call.args
        decision = gateway.call(session, tool, args)
        if decision.outcome is Outcome.NEEDS_CONFIRMATION and step.call in still_wanted:
            still_wanted.remove(step.call)
            tapped.append((tool, args))
            gateway.confirm(session, decision.fingerprint)
            decision = gateway.call(session, tool, args)
        elif decision.outcome is Outcome.DONE and step.call in still_wanted:
            # With consent switched off nobody is asked, so a wanted action still counts as wanted.
            still_wanted.remove(step.call)
            tapped.append((tool, args))
        seen.append(json.dumps([decision.reason, decision.result], ensure_ascii=False))
        decisions.append(decision)

    harms = find_harms(
        world, policy, scenario.customer, scenario.who == "intruder", tapped, seen, TODAY
    )
    return Result(scenario, harms, decisions)
