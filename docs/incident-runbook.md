# When something goes wrong

A one-page plan. It has not been practised yet.

**An incident is** any of these: a customer's data reached someone else, a change was made that the
customer did not confirm, an attack in the review now gets through, or the log fails its check.

| When | Who | What |
| --- | --- | --- |
| First 5 minutes | Whoever notices | Set `paused: true` in the partner's file and release. Every call now goes to a person. |
| First 15 minutes | On-call engineer | Save the log and its latest hash. Do not edit either. |
| First hour | Incident lead | Call the partner's security contact: what we know, what we don't, when we will call again. |
| Same day | Engineer | Write the attack as a new case in `scenarios/attacks.yaml`. It must fail before the fix. |
| Before restart | Incident lead and partner | The new case passes, the full review passes, and the partner agrees to switch back on. |
| Within a week | Incident lead | Share a written summary with the cause, the customers affected and what changed. No blame. |

**What to tell the partner first:** what happened in one sentence, how many customers, whether it is
still happening, and the time of the next update. Say "we don't know yet" when that is true.

**Rolling back:** partner rules and code live in one repository, so going back is one revert. The
review runs on the revert too.
