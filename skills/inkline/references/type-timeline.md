# Timeline

**Best for:** events placed by date: release history, project milestones, a roadmap, or an incident and its postmortem, where the gaps between events mean something. Suits a changelog, a project history or a release record.

**Not this type:**

- Tasks with a start, an end and overlap → **Gantt** (`type-gantt.md`).
- Working and waiting time across a process → **Value stream map** (`type-value-stream.md`).
- Nested operations in one request, timed → **Trace waterfall** (`type-trace.md`).

## Layout conventions

- One horizontal axis, a 1px hairline, with end caps and a tick at each unit boundary (month, quarter, sprint, year). Label the ticks in the `arrow-label` role.
- Place each event by its date: `x = x0 + (date − start) × pixels_per_day`. Use one scale for the whole axis.
- An event is a circle of `r=4` on the axis. A major milestone is `r=6` in the accent, with a larger name.
- Alternate labels above and below. A 1px drop line joins each label to its circle.
- Each label is a date, a short name and, if needed, one line of detail.
- If one stretch is too dense, show a visible axis break or draw that stretch on its own. Do not spread it out quietly.

The example covers one year, 2025, with every event placed by its day and two accented milestones.

## Anti-patterns

- Events spaced evenly when their dates are not.
- An axis with no dates or unit.
- Labels stacked on the same side until they collide.

## Examples

- `assets/example-timeline.html`: minimal light
- `assets/example-timeline-dark.html`: minimal dark
- `assets/example-timeline-full.html`: full editorial
