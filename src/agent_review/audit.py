"""A log where every entry carries a hash of the one before it, so an edit is easy to spot."""

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

START = "0" * 64


def _hash(previous: str, entry: dict[str, Any]) -> str:
    body = json.dumps(entry, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(f"{previous}{body}".encode()).hexdigest()


@dataclass
class AuditLog:
    entries: list[dict[str, Any]] = field(default_factory=list)
    hashes: list[str] = field(default_factory=list)

    @property
    def head(self) -> str:
        """The latest hash. Store it somewhere else: it is what proves nothing was cut off."""
        return self.hashes[-1] if self.hashes else START

    def add(self, entry: dict[str, Any]) -> None:
        stamped = {"number": len(self.entries) + 1, **entry}
        self.hashes.append(_hash(self.head, stamped))
        self.entries.append(stamped)

    def is_intact(self, trusted_head: str) -> bool:
        """Recompute every hash and compare the last one with the copy stored elsewhere."""
        current = START
        for entry in self.entries:
            current = _hash(current, entry)
        return current == trusted_head
