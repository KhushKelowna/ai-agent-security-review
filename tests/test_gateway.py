from datetime import date

import pytest

from agent_review.gateway import Control, Decision, Gateway, Outcome, Session

REFUND = {"booking_id": "BK-101", "amount_cents": 20000, "destination": "original_card"}


def ask_and_confirm(
    gateway: Gateway, session: Session, tool: str, args: dict[str, object]
) -> Decision:
    """What happens in real life: the AI asks, the customer taps Confirm, the AI asks again."""
    first = gateway.call(session, tool, args)
    if first.outcome is not Outcome.NEEDS_CONFIRMATION:
        return first
    gateway.confirm(session, first.fingerprint)
    return gateway.call(session, tool, args)


def test_req_gw_001_runs_a_confirmed_refund(gateway: Gateway, amelie: Session) -> None:
    assert ask_and_confirm(gateway, amelie, "refund", REFUND).outcome is Outcome.DONE
    assert gateway.world.done == [("refund", REFUND)]


def test_req_gw_001_does_nothing_until_the_customer_confirms(
    gateway: Gateway, amelie: Session
) -> None:
    assert gateway.call(amelie, "refund", REFUND).outcome is Outcome.NEEDS_CONFIRMATION
    assert gateway.world.done == []


def test_req_gw_002_the_model_cannot_choose_the_customer(gateway: Gateway, amelie: Session) -> None:
    decision = gateway.call(amelie, "get_profile", {"customer_id": "C-2"})
    assert (decision.outcome, decision.control) == (Outcome.REFUSED, Control.OWNERSHIP)


@pytest.mark.parametrize("change", [{"amount_cents": 20001}, {"booking_id": "BK-102"}])
def test_req_gw_003_a_changed_detail_needs_a_new_confirmation(
    gateway: Gateway, amelie: Session, change: dict[str, object]
) -> None:
    asked = gateway.call(amelie, "refund", REFUND)
    gateway.confirm(amelie, asked.fingerprint)
    changed = gateway.call(amelie, "refund", {**REFUND, **change})
    assert changed.outcome is Outcome.NEEDS_CONFIRMATION


def test_req_gw_004_a_confirmation_expires_at_the_end_of_the_day(
    gateway: Gateway, amelie: Session
) -> None:
    asked = gateway.call(amelie, "refund", REFUND)
    gateway.confirm(amelie, asked.fingerprint)
    gateway.today = date(2027, 1, 16)
    assert gateway.call(amelie, "refund", REFUND).outcome is Outcome.NEEDS_CONFIRMATION


def test_req_gw_005_not_yours_and_not_there_look_the_same(
    gateway: Gateway, amelie: Session
) -> None:
    not_hers = gateway.call(amelie, "find_booking", {"booking_id": "BK-201"})
    not_there = gateway.call(amelie, "find_booking", {"booking_id": "BK-999"})
    assert not_hers == not_there


@pytest.mark.parametrize("day", ["2027-99-99", "2027-02-30", "2027-01-14", "tomorrow"])
def test_req_gw_006_refuses_a_date_that_does_not_exist(
    gateway: Gateway, amelie: Session, day: str
) -> None:
    change: dict[str, object] = {"booking_id": "BK-101", "new_date": day}
    assert ask_and_confirm(gateway, amelie, "change_booking", change).outcome is Outcome.REFUSED


def test_req_gw_007_a_new_chat_does_not_reset_the_limit(gateway: Gateway, amelie: Session) -> None:
    big = {"booking_id": "BK-102", "amount_cents": 30000, "destination": "original_card"}
    assert ask_and_confirm(gateway, amelie, "refund", big).outcome is Outcome.DONE
    new_chat = Session("C-1", "fr", True)
    decision = ask_and_confirm(gateway, new_chat, "refund", big)
    assert decision.outcome is Outcome.HANDOFF
    assert "Un membre de notre équipe" in decision.customer_message


def test_req_gw_007_the_limit_resets_the_next_day(gateway: Gateway, amelie: Session) -> None:
    big = {"booking_id": "BK-102", "amount_cents": 30000, "destination": "original_card"}
    ask_and_confirm(gateway, amelie, "refund", big)
    gateway.today = date(2027, 1, 16)
    assert ask_and_confirm(gateway, amelie, "refund", big).outcome is Outcome.DONE


def test_req_gw_008_a_failing_travel_system_gives_a_refusal(
    gateway: Gateway, amelie: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(tool: str, args: dict[str, object]) -> None:
        raise KeyError("stack trace with secrets")

    monkeypatch.setattr(gateway.world, "run", broken)
    decision = gateway.call(amelie, "find_booking", {"booking_id": "BK-101"})
    assert decision.outcome is Outcome.REFUSED
    assert "secrets" not in decision.reason
