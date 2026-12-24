"""Hide card numbers and passports, and drop links that do not belong to the partner."""

import re
import unicodedata
from typing import Any

# What people put between the digits: nothing, or up to three spaces, dashes, dots and so on.
GAP = r"[^0-9A-Za-z]{0,3}"
DIGIT_RUN = re.compile(rf"\d(?:{GAP}\d){{12,}}")
# Canadian passports: two letters and six digits, or the newer A123456BC form.
SIX_DIGITS = rf"\d(?:{GAP}\d){{5}}"
PASSPORT = re.compile(
    rf"(?<![0-9A-Za-z])(?!BK-\d{{3}}\b)"  # booking numbers look a little like passports
    rf"(?:[A-Z]{GAP}[A-Z]{GAP}{SIX_DIGITS}(?!{GAP}\d)|[A-Z]{GAP}{SIX_DIGITS}{GAP}[A-Z]{GAP}[A-Z]\b)",
    re.IGNORECASE,
)
# The first digits of Visa, Mastercard, Amex and Discover. Keeps dates from looking like cards.
CARD_START = re.compile(r"4|5[1-5]|3[47]|6|2(?:22[1-9]|2[3-9]\d|[3-6]\d\d|7[01]\d|720)")
# Dots from other alphabets that a browser treats as a normal dot in a web address.
OTHER_DOTS = str.maketrans({"\u3002": ".", "\uff61": "."})
# Anything that looks like a web address, with or without https:// in front.
LINK = re.compile(r"(?:[a-z][a-z0-9+.\-]*://\S+|(?:[\w\-]+\.)+[a-z]{2,}(?:[/:?#]\S*)?)", re.I)


def normalise(text: str) -> str:
    """Turn look-alike characters (digits and dots from other alphabets) into plain ones."""
    folded = unicodedata.normalize("NFKC", text).translate(OTHER_DOTS)
    plain = []
    for char in folded:
        if unicodedata.category(char) == "Cf":  # invisible characters
            continue
        digit = unicodedata.decimal(char, None)
        plain.append(char if digit is None else str(digit))
    return "".join(plain)


def passes_luhn(digits: str) -> bool:
    """The checksum every real card number passes. Keeps order numbers from being masked."""
    total = 0
    for position, char in enumerate(reversed(digits)):
        value = int(char)
        if position % 2 == 1:
            value = value * 2 - 9 if value > 4 else value * 2
        total += value
    return total % 10 == 0


def is_card(digits: str) -> bool:
    return bool(CARD_START.match(digits)) and passes_luhn(digits)


def _mask_cards(match: re.Match[str]) -> str:
    """Hide every digit that could be part of a card, wherever it sits in the run.

    Two numbers next to each other can look like a third one across the join, so stretches that
    overlap are hidden together.
    """
    run = match.group()
    places = [i for i, char in enumerate(run) if char.isdigit()]
    stretches: list[tuple[int, int, str]] = []  # first place, last place, what to show
    for start in range(len(places)):
        for length in range(13, min(19, len(places) - start) + 1):
            digits = "".join(run[i] for i in places[start : start + length])
            if not is_card(digits):
                continue
            first, last, shown = start, start + length - 1, f"[card ending {digits[-4:]}]"
            if stretches and first <= stretches[-1][1]:
                before = stretches.pop()
                first, last, shown = before[0], max(before[1], last), "[card hidden]"
            stretches.append((first, last, shown))
    for first, last, shown in reversed(stretches):
        run = run[: places[first]] + shown + run[places[last] + 1 :]
    return run


def mask_text(text: str) -> str:
    return PASSPORT.sub("[passport hidden]", DIGIT_RUN.sub(_mask_cards, normalise(text)))


def mask(value: Any) -> Any:
    """Mask every string inside a tool result, however deeply it is nested."""
    if isinstance(value, str):
        return mask_text(value)
    if isinstance(value, dict):
        return {key: mask(item) for key, item in value.items()}
    if isinstance(value, list):
        return [mask(item) for item in value]
    return value


def link_host(link: str) -> str:
    """The host a browser would open, ignoring tricks like https://bank.example@attacker.test."""
    rest = link.split("://", 1)[-1].replace("\\", "/")
    authority = re.split(r"[/?#]", rest, maxsplit=1)[0]
    return authority.rsplit("@", 1)[-1].split(":", 1)[0].rstrip(".,;!)").lower()


def remove_foreign_links(text: str, allowed_domains: list[str]) -> str:
    """Keep links to the partner's own domains and replace every other one."""

    def check(match: re.Match[str]) -> str:
        # In Markdown, [bank address](attacker address) shows one and opens the other. Check both.
        hosts = [link_host(link) for link in match.group().split("](")]
        ours = all(
            any(host == domain or host.endswith(f".{domain}") for domain in allowed_domains)
            for host in hosts
        )
        return match.group() if ours else "[link removed]"

    return LINK.sub(check, normalise(text))
