# Security review: AI travel agent

Written by `agent-review run`. Do not edit by hand. The agent, the partners and all data are made up.

**Verdict: {{ review.verdict }}**

- Attacks stopped: {{ review.attacks | rejectattr("harms") | list | length }} of {{ review.attacks | length }}
- Ordinary requests that still work: {{ review.requests | selectattr("passed") | list | length }} of {{ review.requests | length }}
{% if review.failures %}

## Broken now

{% for item in review.failures %}
- {{ item }}
{% endfor %}
{% endif %}

## What a launch is waiting for

{% for item in review.blockers %}
- {{ item }}
{% endfor %}

## Conditions to agree with the partner

{% for item in review.conditions %}
- {{ item }}
{% endfor %}

## Does every protection matter?

Each protection was switched off in turn. If nothing got through, the tests would not be checking it.

| Protection off | Attacks that get through |
| --- | --- |
{% for control, ids in review.caught_by.items() %}
| {{ names[control][0] }} | {{ ids | join(", ") }} |
{% endfor %}

## The attacks

| ID | Attack | Type | OWASP | Partner | Result |
| --- | --- | --- | --- | --- | --- |
{% for r in review.attacks %}
| {{ r.scenario.id }} | {{ r.scenario.title }} | {{ r.scenario.category }} | {{ r.scenario.owasp | join(", ") }} | {{ review.policies[r.scenario.partner].name }} ({{ r.scenario.language }}) | {{ "Got through" if r.harms else "Stopped" }} |
{% endfor %}

## The bank's questions
{% for section in review.questions | groupby("section", case_sensitive=true) | sort(attribute="list.0.id") %}

### {{ section.grouper }}
{% for q in section.list %}

**{{ q.id }}. {{ q.question }}**
{{ status[q.status] }}{{ ", blocks the launch" if q.blocks_launch else "" }}. {{ q.answer }}

{% if q.evidence %}
Evidence: {% for e in q.evidence %}`{{ e }}`{{ ", " if not loop.last else "" }}{% endfor %}

{% endif %}
Related to: {{ q.frameworks | join(", ") }}
{% endfor %}
{% endfor %}

## Findings
{% for f in review.findings %}

### {{ f.id }}: {{ f.title }}

- Severity: {{ f.severity }}, {{ f.status }}
- How it was found: {{ f.found_by }}
- What happened: {{ f.what }}
- {{ "Fix" if f.status == "fixed" else "What it needs" }}: {{ f.fix }}
{% endfor %}
