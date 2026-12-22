# Value stream map

**Best for:** where the time goes between a request and its delivery: each step with its working time, each wait between steps, and how many items wait there. It usually shows that waiting, not work, sets the lead time. Use it for software delivery, approvals, claims, hiring and factory lines.

**Not this type:**

- Steps in order with no times → **Process** (`type-process.md`).
- Who does each step → **Swimlane** (`type-swimlane.md`).
- Work planned on a calendar → **Gantt** (`type-gantt.md`).
- Volumes that split and merge → **Sankey** (`type-sankey.md`).

## Layout conventions

Drawn with threads ([primitive-threads.md](primitive-threads.md)).

- **One time axis** at the bottom, one scale for everything.
- **Steps** are solid `ink` blocks as long as their working time, with the name and the time above.
- **The feature** is the heavy thread that runs from step to step. Its length is the waiting time.
- **The queue** is the thin threads around it, one for each other item that waits there. They converge on the next step.
- **Each wait** prints its time as a numeral, with the size of the queue under it.
- **The summary** under the axis states work, lead time and the share between them.
- The accent marks the longest wait, once.

### Machine-readable data contract

- `<g data-value-stream data-unit data-x0 data-scale data-work data-wait data-lead>` wraps the marks. `data-scale` is pixels for one unit of time, `data-x0` is where time starts.
- Each step: `<rect data-step data-value>`. Each thread: `<path data-queue="<number of the wait>" data-thread="own|other">`.
- Each wait: `<text data-rung="wait" data-value data-queued>`. `data-queued` counts every thread, the feature's own included; leave it out when nobody counted.
- The totals carry `data-role="summary"`.

## Anti-patterns

- The process from the handbook instead of the one people follow.
- Working time and lead time mixed in one number.
- Mixed units. Choose hours or days and convert.

## Honesty rules

- Work plus waiting equals lead time, and every rung is in the sum.
- Queue sizes are counted, not guessed. When nobody counted a queue, draw only the feature's own thread, and print the time without a number of items.
- Say if the times are measured, and over how many items, or estimated.
- Budget: 7 steps, 6 waits, 40 threads.
- `scripts/verify-type-contracts.py` checks the steps, threads and ticks against the time scale, and the queue sizes, the totals and the summary, plus the budget. It does not read names or prose, so look at the picture for those.

## Examples

- `assets/example-value-stream.html`: minimal light
- `assets/example-value-stream-dark.html`: minimal dark
- `assets/example-value-stream-full.html`: full editorial with cards
