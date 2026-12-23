from datetime import date
from pathlib import Path

import pytest

from agent_review.gateway import Gateway, Session
from agent_review.policy import Policy, load_policies
from agent_review.review import Review, run_review
from agent_review.world import World

ROOT = Path(__file__).parent.parent


@pytest.fixture(scope="session")
def review() -> Review:
    return run_review(ROOT)


@pytest.fixture
def bank() -> Policy:
    return load_policies(ROOT / "partners")["maple-harbour-bank"]


@pytest.fixture
def gateway(bank: Policy) -> Gateway:
    return Gateway(World(), bank, date(2027, 1, 15))


@pytest.fixture
def amelie() -> Session:
    return Session(customer_id="C-1", language="en", stepped_up=True)
