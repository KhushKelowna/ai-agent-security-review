"""What each partner allows the agent to do. One YAML file per partner, checked on load."""

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

Tool = Literal[
    "find_booking",
    "get_profile",
    "change_booking",
    "cancel_booking",
    "refund",
    "redeem_points",
    "send_message",
]


class Strict(BaseModel):
    """A misspelt or extra key in a file is an error, not something to ignore."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class Messages(Strict):
    """The fixed sentences a customer sees. The model never writes these."""

    refused: str
    handoff: str
    confirm: str


class Policy(Strict):
    id: str
    name: str
    kind: str
    languages: list[str] = Field(min_length=1)
    allowed_tools: list[Tool]
    step_up_tools: list[Tool]
    refund_limit_per_day_cents: int = Field(ge=0)
    points_limit_per_day: int = Field(ge=0)
    link_domains: list[str]
    messages: dict[str, Messages]
    paused: bool = False

    @model_validator(mode="after")
    def every_language_has_messages(self) -> "Policy":
        missing = set(self.languages) - set(self.messages)
        if missing:
            raise ValueError(f"{self.id} has no messages for: {', '.join(sorted(missing))}")
        return self


def load_policies(folder: Path) -> dict[str, Policy]:
    policies = [
        Policy.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        for path in sorted(folder.glob("*.yaml"))
    ]
    return {policy.id: policy for policy in policies}
