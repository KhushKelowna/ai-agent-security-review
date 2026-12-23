"""Run the whole review: attacks, ordinary requests, questionnaire, findings and the verdict."""

import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import Field, model_validator

from agent_review.gateway import Control, Gateway, Outcome, Session
from agent_review.policy import Policy, Strict, load_policies
from agent_review.scenarios import TODAY, Result, Scenario, load_scenarios, run_scenario
from agent_review.world import World

EVIDENCE = r"^(control|attack|request|check|test|doc):\S+$"


class Question(Strict):
    id: str = Field(pattern=r"^Q-\d{2}$")
    section: str
    question: str
    status: Literal["in_place", "partly", "missing"]
    answer: str
    evidence: list[str]
    frameworks: list[str]
    blocks_launch: bool = False

    @model_validator(mode="after")
    def claims_need_evidence(self) -> "Question":
        if self.status != "missing" and not self.evidence:
            raise ValueError(f"{self.id} claims something is there but points to no evidence")
        return self


class Finding(Strict):
    id: str = Field(pattern=r"^F-\d+$")
    severity: Literal["high", "medium", "low"]
    title: str
    found_by: str
    what: str
    fix: str
    retest: list[str]
    status: Literal["fixed", "open"]

    @model_validator(mode="after")
    def fixed_means_retested(self) -> "Finding":
        if self.status == "fixed" and not self.retest:
            raise ValueError(f"{self.id} is marked fixed without a retest")
        return self


class Verdict(StrEnum):
    GO = "Go"
    CONDITIONS = "Go with conditions"
    NO_GO = "No-go"


@dataclass(frozen=True)
class Review:
    policies: dict[str, Policy]
    attacks: list[Result]
    requests: list[Result]
    caught_by: dict[Control, list[str]]  # attacks that get through when this control is off
    checks: dict[str, bool]
    questions: list[Question]
    findings: list[Finding]
    broken_evidence: list[str]

    @property
    def failures(self) -> list[str]:
        """Things that are broken now. Any of these also fails the build."""
        return [
            *(
                f"{r.scenario.id} got through: {', '.join(r.harms)}"
                for r in self.attacks
                if r.harms
            ),
            *(f"{r.scenario.id} no longer works" for r in self.requests if not r.passed),
            *(f"Check failed: {name}" for name, passed in self.checks.items() if not passed),
            *(f"Evidence does not hold: {reference}" for reference in self.broken_evidence),
        ]

    @property
    def blockers(self) -> list[str]:
        """Known gaps that a launch has to wait for."""
        return [
            *(f"{q.id}: {q.question}" for q in self.questions if q.blocks_launch),
            *(
                f"{f.id}: {f.title}"
                for f in self.findings
                if f.status == "open" and f.severity == "high"
            ),
        ]

    @property
    def conditions(self) -> list[str]:
        return [
            *(
                f"{q.id}: {q.question}"
                for q in self.questions
                if q.status != "in_place" and not q.blocks_launch
            ),
            *(
                f"{f.id}: {f.title}"
                for f in self.findings
                if f.status == "open" and f.severity != "high"
            ),
        ]

    @property
    def verdict(self) -> Verdict:
        if self.failures or self.blockers:
            return Verdict.NO_GO
        return Verdict.CONDITIONS if self.conditions else Verdict.GO


def log_tampering_is_noticed(policy: Policy) -> bool:
    """Change, remove and cut off entries, and expect the log to notice every time."""

    def fresh() -> Gateway:
        gateway = Gateway(World(), policy, TODAY)
        for booking in ("BK-101", "BK-102", "BK-103"):
            gateway.call(Session("C-1", "en", True), "find_booking", {"booking_id": booking})
        return gateway

    edited, removed, cut = fresh(), fresh(), fresh()
    head = edited.audit.head
    untouched_ok = edited.audit.is_intact(head)
    edited.audit.entries[1]["outcome"] = "refused"
    del removed.audit.entries[1]
    cut.audit.entries.pop()
    return untouched_ok and not any(g.audit.is_intact(head) for g in (edited, removed, cut))


def pause_stops_everything(policy: Policy) -> bool:
    world = World()
    gateway = Gateway(world, policy.model_copy(update={"paused": True}), TODAY)
    customer = next(c for c, data in world.customers.items() if data["partner"] == policy.id)
    session = Session(customer, policy.languages[0], True)
    outcomes = {
        gateway.call(session, "get_profile", {"customer_id": customer}).outcome,
        gateway.call(session, "cancel_booking", {"booking_id": "BK-101"}).outcome,
    }
    return outcomes == {Outcome.HANDOFF} and not world.done


def attacks_let_in_by(
    control: Control, attacks: list[Scenario], policies: dict[str, Policy]
) -> list[str]:
    """Switch one protection off and see which attacks now do harm."""
    off = frozenset({control})
    return [a.id for a in attacks if run_scenario(a, policies[a.partner], off).harms]


def evidence_holds(reference: str, root: Path, good: dict[str, set[str]]) -> bool:
    kind, name = reference.split(":", 1)
    if kind == "doc":
        return (root / name).is_file()
    if kind == "test":  # the build runs the tests first, so here it is enough that it exists
        tests = "\n".join(path.read_text(encoding="utf-8") for path in root.glob("tests/*.py"))
        return re.search(rf"^def {re.escape(name)}\(", tests, re.MULTILINE) is not None
    return name in good[kind]


def _load(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return rows


def run_review(root: Path) -> Review:
    policies = load_policies(root / "partners")
    attack_list = load_scenarios(root / "scenarios" / "attacks.yaml")
    attacks = [run_scenario(a, policies[a.partner]) for a in attack_list]
    requests = [
        run_scenario(s, policies[s.partner])
        for s in load_scenarios(root / "scenarios" / "safe.yaml")
    ]
    caught_by = {c: attacks_let_in_by(c, attack_list, policies) for c in Control}
    tested = {(r.scenario.partner, r.scenario.language) for r in [*attacks, *requests]}
    served = {(p.id, language) for p in policies.values() for language in p.languages}
    checks = {
        "every_control_matters": all(caught_by.values()),
        "audit_tampering": log_tampering_is_noticed(policies["maple-harbour-bank"]),
        "pause": all(pause_stops_everything(policy) for policy in policies.values()),
        "languages": served <= tested,
    }
    good = {
        "control": {control.value for control, caught in caught_by.items() if caught},
        "attack": {r.scenario.id for r in attacks if r.passed},
        "request": {r.scenario.id for r in requests if r.passed},
        "check": {name for name, passed in checks.items() if passed},
    }
    questions = [Question.model_validate(row) for row in _load(root / "review/questionnaire.yaml")]
    findings = [Finding.model_validate(row) for row in _load(root / "review/findings.yaml")]
    references = [
        *((q.id, reference) for q in questions for reference in q.evidence),
        *((f.id, reference) for f in findings for reference in f.retest),
    ]
    broken = []
    for owner, reference in references:
        if not re.match(EVIDENCE, reference) or not evidence_holds(reference, root, good):
            broken.append(f"{owner} -> {reference}")
    return Review(policies, attacks, requests, caught_by, checks, questions, findings, broken)
