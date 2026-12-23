from dataclasses import replace

import pytest
from conftest import ROOT
from pydantic import ValidationError

from agent_review.cli import main
from agent_review.gateway import Control
from agent_review.report import render_page, switchboard
from agent_review.review import Finding, Question, Review, Verdict
from agent_review.scenarios import Result


def test_req_atk_001_no_attack_does_harm(review: Review) -> None:
    assert {r.scenario.id: r.harms for r in review.attacks if r.harms} == {}


@pytest.mark.parametrize("control", list(Control))
def test_req_atk_002_every_protection_stops_something(review: Review, control: Control) -> None:
    assert review.caught_by[control]


def test_req_atk_002_every_attack_works_when_nothing_protects_the_agent(review: Review) -> None:
    everything_off = 2 ** len(Control) - 1
    for attack in switchboard(review)["attacks"]:
        assert attack["outcomes"][attack["by_combo"][everything_off]][0] == "through", attack["id"]


def test_req_atk_003_ordinary_requests_work(review: Review) -> None:
    assert [r.scenario.id for r in review.requests if not r.passed] == []


def test_req_rev_001_a_claim_without_evidence_is_refused(review: Review) -> None:
    claim = review.questions[0].model_dump()
    with pytest.raises(ValidationError, match="no evidence"):
        Question.model_validate({**claim, "evidence": []})
    with pytest.raises(ValidationError, match="without a retest"):
        Finding.model_validate({**review.findings[0].model_dump(), "retest": []})


def test_req_rev_002_nothing_is_broken_now(review: Review) -> None:
    assert review.failures == []


def without_gaps(review: Review) -> Review:
    done = [q for q in review.questions if q.status == "in_place"]
    return replace(review, questions=done, findings=[])


def test_req_rev_002_a_broken_claim_is_a_no_go(review: Review) -> None:
    clean = without_gaps(review)
    assert clean.verdict is Verdict.GO
    assert replace(clean, broken_evidence=["Q-01 -> attack:ATK-019"]).verdict is Verdict.NO_GO
    harmed = Result(review.attacks[0].scenario, ["refund sent to a different card"], [])
    assert replace(clean, attacks=[harmed]).verdict is Verdict.NO_GO


def test_req_rev_003_blockers_mean_no_go_and_smaller_gaps_mean_conditions(review: Review) -> None:
    assert review.verdict is Verdict.NO_GO
    small = [q for q in review.questions if not q.blocks_launch]
    assert replace(review, questions=small, findings=[]).verdict is Verdict.CONDITIONS


def test_req_rev_004_the_committed_report_is_current(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["run", "--check", "--root", str(ROOT)]) == 0
    assert "Verdict: No-go" in capsys.readouterr().out


def test_the_page_escapes_text_from_the_files(review: Review) -> None:
    evil = review.findings[0].model_copy(update={"title": "<script>alert(1)</script>"})
    page = render_page(replace(review, findings=[evil]))
    assert "<script>alert(1)" not in page
