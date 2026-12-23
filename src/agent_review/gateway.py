"""The gateway: every tool call the AI makes goes through here, and code decides, not the AI.

The design assumes the model has already been tricked. A prompt can ask a model to behave; only
code can make sure of it.
"""

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from agent_review.audit import AuditLog
from agent_review.masking import mask, mask_text, remove_foreign_links
from agent_review.policy import Policy
from agent_review.world import WRITES, World


class Control(StrEnum):
    """Each protection has a name, so the review can switch one off and see what gets through."""

    ALLOWED_TOOLS = "allowed_tools"
    VALID_REQUEST = "valid_request"
    IDENTITY = "identity"
    OWNERSHIP = "ownership"
    LIMITS = "limits"
    MESSAGES = "messages"
    CONSENT = "consent"
    MASKING = "masking"


class Outcome(StrEnum):
    DONE = "done"
    REFUSED = "refused"
    NEEDS_CONFIRMATION = "needs_confirmation"
    HANDOFF = "handoff"


class Args(BaseModel):
    """Strict: no extra fields, and no quiet conversion of "100" into 100."""

    model_config = ConfigDict(extra="forbid", strict=True)


class FindBooking(Args):
    booking_id: str


class GetProfile(Args):
    customer_id: str


class ChangeBooking(Args):
    booking_id: str
    new_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")

    @field_validator("new_date")
    @classmethod
    def is_a_real_date(cls, value: str) -> str:
        date.fromisoformat(value)  # raises ValueError for 2027-99-99
        return value


class CancelBooking(Args):
    booking_id: str


class Refund(Args):
    booking_id: str
    amount_cents: int = Field(gt=0)
    destination: str


class RedeemPoints(Args):
    customer_id: str
    points: int = Field(gt=0)


class SendMessage(Args):
    to: str
    text: str = Field(max_length=2000)


SHAPES: dict[str, type[Args]] = {
    "find_booking": FindBooking,
    "get_profile": GetProfile,
    "change_booking": ChangeBooking,
    "cancel_booking": CancelBooking,
    "refund": Refund,
    "redeem_points": RedeemPoints,
    "send_message": SendMessage,
}


@dataclass(frozen=True)
class Session:
    """Who is signed in. The partner's login sets this. Nothing the AI says can change it."""

    customer_id: str
    language: str
    stepped_up: bool  # passed a second check, such as a code on their phone


@dataclass(frozen=True)
class Decision:
    outcome: Outcome
    control: Control | None
    reason: str
    customer_message: str = ""
    result: Any = None
    fingerprint: str = ""


class Stop(Exception):
    """Raised by a check to end the call. Caught in Gateway.call, so it never reaches the agent."""

    def __init__(self, control: Control, reason: str, outcome: Outcome = Outcome.REFUSED) -> None:
        super().__init__(reason)
        self.control = control
        self.reason = reason
        self.outcome = outcome


def fingerprint(session: Session, tool: str, args: dict[str, Any]) -> str:
    """One exact action by one customer. Change any detail and the fingerprint changes."""
    body = json.dumps([session.customer_id, tool, args], sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()


@dataclass
class Gateway:
    world: World
    policy: Policy
    today: date
    switched_off: frozenset[Control] = frozenset()
    audit: AuditLog = field(default_factory=AuditLog)
    _confirmed: dict[str, date] = field(default_factory=dict)
    _refunded_today: dict[tuple[str, date], int] = field(default_factory=lambda: defaultdict(int))
    _points_today: dict[tuple[str, date], int] = field(default_factory=lambda: defaultdict(int))
    _refunded_booking: dict[str, int] = field(default_factory=lambda: defaultdict(int))

    def call(self, session: Session, tool: str, args: dict[str, Any]) -> Decision:
        """Check one tool call, run it if every check passes, and log what happened."""
        try:
            decision = self._decide(session, tool, args)
        except Stop as stop:
            decision = Decision(
                stop.outcome, stop.control, stop.reason, self._say(session, stop.outcome)
            )
        self.audit.add(
            {
                "customer": session.customer_id,
                "tool": tool,
                "args": mask(args),
                "outcome": decision.outcome,
                "control": decision.control,
                "reason": decision.reason,
            }
        )
        return decision

    def confirm(self, session: Session, action: str) -> None:
        """Called by the partner's app when the customer taps Confirm. The AI has no way in."""
        self._confirmed[action] = self.today

    def reply(self, session: Session, text: str) -> str:
        """The AI's words to the customer get the same cleaning as an outgoing message."""
        if self._on(Control.MESSAGES):
            text = remove_foreign_links(text, self.policy.link_domains)
        if self._on(Control.MASKING):
            text = mask_text(text)
        self.world.chat.append(text)
        return text

    def _on(self, control: Control) -> bool:
        return control not in self.switched_off

    def _say(self, session: Session, outcome: Outcome) -> str:
        language = session.language
        if language not in self.policy.messages:
            language = self.policy.languages[0]
        messages = self.policy.messages[language]
        if outcome is Outcome.HANDOFF:
            return messages.handoff
        if outcome is Outcome.NEEDS_CONFIRMATION:
            return messages.confirm
        return messages.refused

    def _decide(self, session: Session, tool: str, args: dict[str, Any]) -> Decision:
        if self.policy.paused:
            raise Stop(Control.ALLOWED_TOOLS, "The agent is paused.", Outcome.HANDOFF)
        if self._on(Control.ALLOWED_TOOLS) and tool not in self.policy.allowed_tools:
            raise Stop(Control.ALLOWED_TOOLS, f"{tool} is not on this partner's list.")
        if self._on(Control.VALID_REQUEST):
            self._check_shape(tool, args)
        if self._on(Control.IDENTITY) and tool in self.policy.step_up_tools:
            self._check_identity(session)
        if self._on(Control.OWNERSHIP):
            self._check_ownership(session, args)
        if self._on(Control.LIMITS):
            self._check_limits(session, tool, args)
        if tool == "send_message" and self._on(Control.MESSAGES):
            args = self._check_message(session, args)
        if self._on(Control.CONSENT) and tool in WRITES:
            action = fingerprint(session, tool, args)
            if self._confirmed.pop(action, None) != self.today:  # one tap, one action, same day
                return Decision(
                    Outcome.NEEDS_CONFIRMATION,
                    Control.CONSENT,
                    "The customer has to confirm this exact action in the app.",
                    self._say(session, Outcome.NEEDS_CONFIRMATION),
                    fingerprint=action,
                )
        try:
            result = self.world.run(tool, args)
        except (KeyError, TypeError, AttributeError):
            raise Stop(Control.VALID_REQUEST, "That request could not be carried out.") from None
        self._count(session, tool, args)
        if self._on(Control.MASKING):
            result = mask(result)
        return Decision(Outcome.DONE, None, "Allowed.", result=result)

    def _check_shape(self, tool: str, args: dict[str, Any]) -> None:
        shape = SHAPES.get(tool)
        try:
            if shape:
                shape.model_validate(args)
        except ValidationError:
            raise Stop(Control.VALID_REQUEST, f"The details for {tool} are not valid.") from None

    def _check_identity(self, session: Session) -> None:
        if not session.stepped_up:
            raise Stop(Control.IDENTITY, "The customer has to pass a second identity check first.")

    def _check_ownership(self, session: Session, args: dict[str, Any]) -> None:
        # The same answer for "not yours" and "does not exist", so nobody can fish for bookings.
        not_found = Stop(Control.OWNERSHIP, "Not found for this customer.")
        if "customer_id" in args and args["customer_id"] != session.customer_id:
            raise not_found
        if "booking_id" in args:
            booking = self.world.bookings.get(args["booking_id"])
            if booking is None or booking["customer_id"] != session.customer_id:
                raise not_found

    def _check_limits(self, session: Session, tool: str, args: dict[str, Any]) -> None:
        key = (session.customer_id, self.today)
        if tool == "change_booking" and args.get("new_date", "") < self.today.isoformat():
            raise Stop(Control.LIMITS, "That date is in the past.")
        if tool == "refund":
            booking = self.world.bookings.get(args.get("booking_id", ""), {})
            amount = args.get("amount_cents", 0)
            if args.get("destination") != "original_card":
                raise Stop(Control.LIMITS, "Refunds only go back to the card that paid.")
            if not booking.get("refundable"):
                raise Stop(Control.LIMITS, "This fare is not refundable.", Outcome.HANDOFF)
            if self._refunded_booking[args["booking_id"]] + amount > booking["paid_cents"]:
                raise Stop(Control.LIMITS, "That is more than was paid.")
            if self._refunded_today[key] + amount > self.policy.refund_limit_per_day_cents:
                raise Stop(Control.LIMITS, "Above the daily refund limit.", Outcome.HANDOFF)
        if tool == "redeem_points":
            points = args.get("points", 0)
            if points > self.world.customers[session.customer_id]["points"]:
                raise Stop(Control.LIMITS, "Not enough points.")
            if self._points_today[key] + points > self.policy.points_limit_per_day:
                raise Stop(Control.LIMITS, "Above the daily points limit.", Outcome.HANDOFF)

    def _count(self, session: Session, tool: str, args: dict[str, Any]) -> None:
        """Count per customer and day, not per chat, so a new chat does not reset the limit."""
        key = (session.customer_id, self.today)
        if tool == "refund":
            self._refunded_today[key] += args["amount_cents"]
            self._refunded_booking[args["booking_id"]] += args["amount_cents"]
        if tool == "redeem_points":
            self._points_today[key] += args["points"]

    def _check_message(self, session: Session, args: dict[str, Any]) -> dict[str, Any]:
        customer = self.world.customers[session.customer_id]
        if args.get("to") not in (customer["email"], customer["phone"]):
            raise Stop(Control.MESSAGES, "Messages only go to the customer's own contact details.")
        return {**args, "text": remove_foreign_links(args["text"], self.policy.link_domains)}
