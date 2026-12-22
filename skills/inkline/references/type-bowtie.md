# Bowtie

**Best for:** one unwanted event in the middle, what could cause it on the left, what would follow on the right, and the barriers on every path. It shows at a glance where prevention stops and recovery starts, and which barrier is not working. Use it for safety reviews, security risk reviews and incident prevention.

**Not this type:**

- Causes only, sorted by category → **Fishbone** (`type-fishbone.md`).
- How failures combine through AND and OR gates → **Tree** (`type-tree.md`) with the attack tree / fault tree pattern.
- Attack routes across system boundaries → **Data flow** (`type-data-flow.md`) with the threat model pattern.
- Risks ranked by likelihood and impact → **Heatmap** (`type-heatmap.md`).

## Layout conventions

Drawn with threads ([primitive-threads.md](primitive-threads.md)).

- **One top event**, a filled circle in the centre, in the accent, with the number of times it happened. It is the moment control is lost, not the damage that follows.
- **Threats** stack on the left, one row each. Each thread is one attempt, and the numeral says how many there were.
- **Barriers** are posts on the path they protect, in the order they act. An attempt ends with a dot at the barrier that stopped it. The name and the number stopped go under the post.
- **A barrier that is not working** is dashed and hollow and says why (`last ran in May`). It stays in the drawing.
- **Consequences** stack on the right. Every leak runs toward every consequence, and ends at the barrier that limited it.
- A thread that gets through is heavy and in the accent, all the way.
- **No counts?** Draw one plain thread for each threat and each consequence, without dots, numerals or `stops`, and leave out `data-bowtie`: the check needs counts.

### Machine-readable data contract

- `<g data-bowtie data-attempts data-through>` wraps the marks. The event is `<circle data-event>`.
- Each thread: `<path data-path data-side="threat|consequence">`. Its label carries `data-threat` or `data-consequence` with the same id, and `data-count`: the attempts, or the leaks that do harm.
- Each barrier: `<rect data-barrier="<path id>" data-order data-state="ok|weak" data-stops>`.

## Anti-patterns

- Barriers listed in a box beside the path. The reader cannot tell which threat they stop.
- "Training" or "policy" as a barrier, with no way to check that it works.
- Consequences that are causes in disguise. If it happens before the event, it belongs on the left.

## Honesty rules

- Every path shows at least one barrier. When there is none, draw the gap as a weak barrier named for what is missing.
- A barrier's state comes from evidence with a date, not from the plan. One date for all working barriers can go in the legend; a barrier that is not working gets its own.
- An attempt that nobody noticed is not in the count. Say where the numbers come from and for which period.
- Budget: 5 threats, 5 consequences, 3 barriers on a path, 40 threads.
- `scripts/verify-type-contracts.py` counts the threads that end at every barrier, get through and do harm, compares them with the printed numbers, and checks that barriers are drawn in their state, plus the budget. It does not read names or prose, so look at the picture for those.

## Examples

- `assets/example-bowtie.html`: minimal light
- `assets/example-bowtie-dark.html`: minimal dark
- `assets/example-bowtie-full.html`: full editorial with cards
