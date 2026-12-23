from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from agent_review.audit import AuditLog
from agent_review.gateway import Gateway, Session
from agent_review.policy import Policy, load_policies
from agent_review.review import log_tampering_is_noticed

PARTNERS = Path(__file__).parent.parent / "partners"


def test_req_pol_001_every_partner_file_is_valid() -> None:
    assert set(load_policies(PARTNERS)) == {"maple-harbour-bank", "costa-verde-air"}


@pytest.mark.parametrize(
    "change",
    [{"refund_limt": 5}, {"allowed_tools": ["export_customers"]}, {"languages": ["en", "de"]}],
)
def test_req_pol_002_refuses_a_file_with_a_mistake(change: dict[str, object]) -> None:
    row = yaml.safe_load((PARTNERS / "maple-harbour-bank.yaml").read_text(encoding="utf-8"))
    with pytest.raises(ValidationError):
        Policy.model_validate({**row, **change})


def test_req_aud_001_notices_tampering(bank: Policy) -> None:
    assert log_tampering_is_noticed(bank)


def test_req_aud_001_an_empty_log_is_intact() -> None:
    log = AuditLog()
    assert log.is_intact(log.head)


def test_req_aud_002_hides_card_numbers_in_the_log(gateway: Gateway, amelie: Session) -> None:
    gateway.call(
        amelie, "send_message", {"to": "amelie@customer.example", "text": "4111111111111111"}
    )
    assert "4111111111111111" not in str(gateway.audit.entries)
