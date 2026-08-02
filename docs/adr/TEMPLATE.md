# ADR-NNNN: <Short decision title, stated as the choice itself>

**Status:** Proposed | Accepted | Superseded by ADR-NNNN
**Date:** YYYY-MM-DD
**Chapter:** <e.g., docker-gpu>

## Context

<What situation forced this decision. Constraints stated in production terms:
hardware, versions, storage, latency budgets, security requirements, team/time
limits. 3–6 sentences. A reader who knows nothing about the project should
understand why doing nothing was not an option.>

## Options considered

<2–4 real options. One or two lines each, with the honest downside of every
option — including the one that wins. If an option has no listed downside,
it wasn't analyzed.>

1. **<Option A>** — <what it is>. Downside: <cost/risk>.
2. **<Option B>** — <what it is>. Downside: <cost/risk>.
3. **<Option C>** — <what it is>. Downside: <cost/risk>.

## Decision

<One or two sentences. What is being done. Active voice: "We use X" /
"I adopt Y", not "it was considered that...">

## Consequences

**Gains:**

- <concrete benefit, with a number where possible>

**Costs / risks accepted:**

- <what this choice makes harder, what must now be tracked manually,
  what future change would force revisiting this ADR>

**Revisit when:**

- <the trigger that would reopen this decision — e.g., "host BSP moves to
  a new L4T major", "model no longer fits the memory budget">
