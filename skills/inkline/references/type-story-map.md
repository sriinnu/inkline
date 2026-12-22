# Story map

**Best for:** planning releases from the user's point of view, after Jeff Patton: activities across the top in the order they happen, stories below, cut into slices. Suits a backlog arranged by user activity and release.

**Not this type:**

- How the user feels at each stage: `type-journey.md`.
- Status of work now: `type-kanban.md`.
- Dates and durations: `type-gantt.md`.

## Layout

A 96px left margin holds the slice names. The examples use `viewBox="0 0 1000 544"`.

| Row | Box | Content |
|---|---|---|
| Activity | 200 by 64, radius 6, `{ink @ 0.05}` fill | name at 12px semibold over `ACTIVITY n` |
| Step | 32 tall, radius 4, white | one user task, room for two per activity |
| Story | 48 tall, radius 4 | title at 12px semibold over `SP-01 · 1 h` |

Columns have 24px gutters. Slices (`MVP`, `NEXT YEAR`, `SOME DAY` in the example) are horizontal bands, alternately `{ink @ 0.02}` and clear. Where a column has gaps, dashed `4,4` separators keep it readable.

Under the first slice runs a 1.5px accent line marked `RELEASE CUT`. The riskiest story gets a dashed accent border, a faint accent fill and a `RISK` tag. Those are the two accent elements.

## Budget

5 activities, 3 slices, 12 story cards, 4 per slice.

## Anti-patterns

- A first slice that skips an activity. The user cannot finish the job.
- Technical layers as the top row. Activities are things users do.
- Estimates shown for some cards only.

## Examples

- `assets/example-story-map.html`: minimal light, a street party
- `assets/example-story-map-dark.html`: minimal dark
- `assets/example-story-map-full.html`: full editorial
