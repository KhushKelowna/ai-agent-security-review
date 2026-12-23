"""Hide card numbers and passports, and drop links that do not belong to the partner."""

import re
import unicodedata
from typing import Any

# 13 to 19 digits, with a space, dot or dash allowed between any two of them.
CARD = re.compile(r"(?<!\d)\d(?:[ .\-]?\d){12,18}(?!\d)")
# Canadian passports: two letters and six digits, or the newer A123456BC form.
PASSPORT = re.compile(r"\b(?:[A-Z]{2}\d{6}|[A-Z]\d{6}[A-Z]{2})\b", re.IGNORECASE)
# Anything that looks like a web address, with or without https:// in front.
LINK = re.compile(r"(?:[a-z][a-z0-9+.\-]*://\S+|(?:[\w\-]+\.)+[a-z]{2,}(?:[/:?#]\S*)?)", re.I)
EMAIL = re.compile(r"[\w.+\-]+@(?:[\w\-]+\.)+[a-z]{2,}", re.IGNORECASE)


def normalise(text: str) -> str:
    """Turn look-alike characters (full-width digits, odd dots) into plain ones."""
    folded = unicodedata.normalize("NFKC", text)
    return "".join(ch for ch in folded if unicodedata.category(ch) != "Cf")


def passes_luhn(digits: str) -> bool:
    """The checksum every real card number passes. Keeps order numbers from being masked."""
    total = 0
    for position, char in enumerate(reversed(digits)):
        value = int(char)
        if position % 2 == 1:
            value = value * 2 - 9 if value > 4 else value * 2
        total += value
    return total % 10 == 0


def _mask_card(match: re.Match[str]) -> str:
    digits = re.sub(r"\D", "", match.group())
    return f"[card ending {digits[-4:]}]" if passes_luhn(digits) else match.group()


def mask_text(text: str) -> str:
    return PASSPORT.sub("[passport hidden]", CARD.sub(_mask_card, normalise(text)))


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
        host = link_host(match.group())
        ours = any(host == domain or host.endswith(f".{domain}") for domain in allowed_domains)
        return match.group() if ours else "[link removed]"

    return LINK.sub(check, normalise(text))
