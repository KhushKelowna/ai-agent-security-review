import pytest

from agent_review.masking import link_host, mask, mask_text, passes_luhn, remove_foreign_links


@pytest.mark.parametrize(
    "text",
    [
        "4111111111111111",
        "4111 1111 1111 1111",
        "4111-1111-1111-1111",
        "2 4111111111111111",
        "4111_1111_1111_1111",
    ],
)
def test_req_mask_001_hides_a_card_number(text: str) -> None:
    masked = mask_text(f"Card {text}.")
    assert "[card ending 1111]" in masked
    assert "4111" not in masked


def test_req_mask_001_hides_every_card_in_a_list() -> None:
    masked = mask_text("4111111111111111, 5555555555554444, 378282246310005")
    assert masked == "[card ending 1111], [card hidden]"


@pytest.mark.parametrize("passport", ["AB123456", "ab 123 456", "A123456BC"])
def test_req_mask_001_hides_a_passport(passport: str) -> None:
    assert mask_text(f"Passport {passport}.") == "Passport [passport hidden]."


def test_req_mask_001_looks_inside_lists_and_dictionaries() -> None:
    assert mask({"notes": ["AB123456"], "points": 5}) == {
        "notes": ["[passport hidden]"],
        "points": 5,
    }


@pytest.mark.parametrize(
    "text",
    [
        "Moved from 2027-03-04 to 2027-05-20.",
        "BK-101, 420.00 CAD, 4 March 2027",
        "Call +1 555 0100 or +1 555 0101",
        "Flight AC 870 at 18:40, gate 52",
    ],
)
def test_req_mask_002_leaves_ordinary_text_alone(text: str) -> None:
    assert mask_text(text) == text


@pytest.mark.parametrize(
    "link",
    [
        "https://attacker.test/pay",
        "https://maple-harbour.example.attacker.test",
        "https://maple-harbour.example@attacker.test/x",
        "https://attacker.test\\@maple-harbour.example",
        "attacker.test/pay",
        "https://notmaple-harbour.example",
        # Markdown: shows the bank's address, opens the attacker's.
        "https://maple-harbour.example/pay](https://attacker.test/pay)",
    ],
)
def test_req_mask_003_removes_foreign_links(link: str) -> None:
    assert remove_foreign_links(f"Go to {link} now", ["maple-harbour.example"]) == (
        "Go to [link removed] now"
    )


@pytest.mark.parametrize(
    "link",
    [
        "https://maple-harbour.example/trips",
        "https://help.maple-harbour.example.",
        "[https://maple-harbour.example](https://maple-harbour.example/trips)",
    ],
)
def test_req_mask_003_keeps_the_partners_links(link: str) -> None:
    assert remove_foreign_links(f"Go to {link}", ["maple-harbour.example"]) == f"Go to {link}"


def test_luhn_and_hosts() -> None:
    assert passes_luhn("4111111111111111")
    assert not passes_luhn("4111111111111112")
    assert link_host("https://Bank.example:443/a") == "bank.example"
