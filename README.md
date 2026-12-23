# ai-agent-security-review

**Would a bank let this AI agent go live?** An AI travel agent for a made-up bank can change trips,
refund cards and spend points. This project takes it through the kind of security review a bank runs
before launch, and gives an honest answer: **no-go**, with the list of what is missing.

[See the review and switch the protections off yourself](https://khushkelowna.github.io/ai-agent-security-review/)
· [Full report](review/REVIEW.md) · [Architecture and data flow](docs/architecture.md) ·
[Incident plan](docs/incident-runbook.md)

Written in Python with Claude Code.

## The idea

A prompt can ask a model to behave. Only code can make sure of it. So this review assumes the model
has **already been tricked**, and tests the code around it:

```mermaid
flowchart LR
  M[AI model, assumed tricked] -->|tool call| G{Gateway: 8 checks}
  G -->|allowed| T[Travel system]
  G -->|too risky| H[A person]
  C[Customer taps Confirm] --> G
  T --> G -->|cards and passports hidden| M
```

| What is checked | Result |
| --- | --- |
| Attacks stopped (injection, account takeover, fraud, leaks, phishing) in English, French and Spanish | 32 of 32 |
| Ordinary requests that still work | 12 of 12 |
| Protections that matter: switching off any one lets an attack through | 8 of 8 |
| Problems found in this project while building it | 6, of which 5 are fixed |
| Verdict | No-go: 6 things a bank would insist on are not done |

## How it stays honest

- **The gateway cannot mark its own homework.** Harm is judged from what the travel system did and
  what left it ([`harms.py`](src/agent_review/harms.py)), never from the gateway's decisions.
- **The tests are tested.** Each protection is switched off in turn. If no attack gets through, the
  review fails. This is how the first finding turned up: a phishing test that could not fail.
- **Random attacks.** Hypothesis invents thousands of call sequences and ways to write a card number.
- **Answers need evidence.** The [questionnaire](review/questionnaire.yaml) can only say "in place"
  if it points to a test. The evidence is checked on every run, and a broken claim fails the build.

## Two partners, two sets of rules

Each partner has one file in [`partners/`](partners). The bank allows refunds up to $500 a day in
English and French. The airline sends every refund to a person, and works in Spanish and English.

## Run it

```bash
uv sync
uv run pytest               # unit tests, property tests and the review's own tests
uv run agent-review run     # run the review and write review/REVIEW.md
uv run agent-review site    # build the web page into site/
```

## What this does not show

- The bank, the airline, the customers and the cards are made up. No real bank has reviewed this.
- No live AI model was attacked here. The attacks replay the calls a tricked model would make.
  Attacks on live models are in [qa-agent-redteam](https://github.com/KhushKelowna/qa-agent-redteam).
- The French and Spanish cases show that the checks do not depend on language. They do not show how
  well a model behaves in those languages.
- 32 attacks and thousands of random tries are evidence, not a guarantee.
- Links to OWASP, NIST AI RMF, PCI DSS and OSFI are the author's reading, not a certification.

Based on: [OSFI's July 2026 bulletin on generative and agentic AI](https://www.osfi-bsif.gc.ca/en/risks/technology-cyber-risk-management/technology-risk-bulletin/generative-agentic-artificial-intelligence-implications-technology-cyber-security-operational)
(sound practices, not a guideline).
