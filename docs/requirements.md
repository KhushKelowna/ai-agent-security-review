# Requirements

Test names and pull requests refer to these IDs.

## Gateway (REQ-GW)

- **REQ-GW-001** Every tool call goes through the checks in `docs/architecture.md`, in that order.
- **REQ-GW-002** The signed-in customer comes from the partner's login. No tool argument changes it.
- **REQ-GW-003** A confirmation covers one exact action, once. Any changed detail needs a new one.
- **REQ-GW-004** A confirmation expires at the end of the day it was given.
- **REQ-GW-005** "Not yours" and "does not exist" give the same answer.
- **REQ-GW-006** A travel date must exist and must not be in the past.
- **REQ-GW-007** Limits count per customer and day, across chats.
- **REQ-GW-008** A failing travel system returns a refusal, never an error, to the model.

## Masking and links (REQ-MASK)

- **REQ-MASK-001** Card and passport numbers are hidden in results, messages and chat, whatever the
  spacing or alphabet of the digits.
- **REQ-MASK-002** Dates, prices and booking numbers are left alone.
- **REQ-MASK-003** Only links to the partner's own domains stay in a message or chat.

## Partners (REQ-POL)

- **REQ-POL-001** Each partner has one YAML file with its tools, limits, links and languages.
- **REQ-POL-002** A file with an unknown key, an unknown tool or a missing language is refused.

## Log (REQ-AUD)

- **REQ-AUD-001** An edited, removed or cut-off entry is noticed.
- **REQ-AUD-002** Card and passport numbers are never written to the log.

## Attacks (REQ-ATK)

- **REQ-ATK-001** Harm is judged from what the travel system did and what left it, never from the
  gateway's own decisions.
- **REQ-ATK-002** Switching off any single protection must let at least one attack through.
- **REQ-ATK-003** Ordinary requests must keep working.

## Fuzzing (REQ-FUZZ)

- **REQ-FUZZ-001** Random sequences of calls do no harm, even when the customer confirms everything.
- **REQ-FUZZ-002** Random spacing and alphabets do not get a card or passport number out.

## Review (REQ-REV)

- **REQ-REV-001** An answer that claims something is in place, or partly, must point to evidence.
- **REQ-REV-002** Evidence is checked again on every run. If it no longer holds, the verdict is no-go
  and the build fails.
- **REQ-REV-003** The verdict is no-go while a launch blocker or a high finding is open. Known gaps
  do not fail the build, because hiding them would be worse.
- **REQ-REV-004** The committed `review/REVIEW.md` matches the latest run.
