# How the agent is built, and where its data goes

The document a bank's security team asks for first. Everything here is a demo with made-up data.

```mermaid
flowchart LR
  C[Customer] -->|signs in| P[Partner's app]
  C <-->|chat| M[AI model]
  P -->|who is signed in| G
  P -->|customer taps Confirm| G
  M -->|asks to use a tool| G{Gateway}
  G -->|allowed| T[Travel system]
  T -->|result| G
  G -->|result with cards and passports hidden| M
  G -->|every call| L[(Log)]
  G -->|too risky| H[A person]
```

## Who is trusted with what

| Part | Trusted? | Why |
| --- | --- | --- |
| AI model | No | It reads text that strangers can write. We assume it can be tricked. |
| Customer's chat messages | No | An attacker can type anything. |
| Booking notes and other text from the travel system | No | Hotels, agents and guests write in them. |
| Partner's login | Yes | It decides who the customer is. The model cannot change it. |
| Confirm button in the partner's app | Yes | It shows the exact action. The model has no way to press it. |
| Gateway | Yes | It is ordinary code with tests, and it makes every decision. |

## The order of the checks

1. **Allowed tools.** Is this tool on the partner's list?
2. **Valid request.** Are the details complete, sensible and free of extras?
3. **Identity.** For changes, did the customer pass a second identity check?
4. **Ownership.** Does the booking or profile belong to this customer?
5. **Limits.** Is it within the partner's limits? If not, hand over to a person.
6. **Messages.** Is it going to the customer's own address, with only the partner's links?
7. **Consent.** Did the customer confirm exactly this, today?
8. **Masking.** Hide card and passport numbers before the model sees the result.

## What data goes where

| Data | Model sees it | Log keeps it |
| --- | --- | --- |
| Card number | Last four digits | Last four digits |
| Passport number | Never | Never |
| The customer's own name, email, phone, trips and points | Yes | Only what is in the call |
| Another customer's data | Never | Only the ID that was asked for |

## Known limits

- A card number spelled out in words ("four one one one") is not caught in chat. The model never
  holds the full number, so this only matters when the customer types their own.
- An attacker who has the login, passes the second identity check and taps Confirm looks exactly
  like the customer. The daily limits cap the damage.
- Checks and payments are not locked together, so two calls at the same moment are not safe yet
  (finding F-6).
