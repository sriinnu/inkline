# Kanban

**Best for:** a snapshot of work in flight: what is queued, what is stuck, and where a limit is broken. Suits a work board: progress, limits and what is blocked.

**Not this type:**

- Work planned against dates: `type-gantt.md`.
- Scope sliced into releases: `type-story-map.md`.
- How work flows and waits, with times: `type-value-stream.md`.

## Columns

Up to five, 240 wide with 32px gutters, on an `{ink @ 0.02}` ground with no border. Each has a name at 12px semibold, a rule under it, and a count chip: `count/limit` in 8px mono, or the bare count where there is no limit, as on the entry queue and Done. A column over its limit gets an accent chip.

## Cards

208 by 56, radius 6, 12px apart. A title at 12px semibold over `AVA-214 · nadia` at 9px.

| State | Treatment |
|---|---|
| Normal | white, `{ink}` stroke |
| Blocked | `{accent @ 0.05}` fill, dashed `4,4` accent border, 4px accent bar at left |
| Waiting on someone else | `{ink @ 0.02}` fill, dashed `4,3` `{ink @ 0.20}` border |
| Done | `{ink @ 0.05}` fill, `{muted}` text |

Show four cards per column and twelve on the board. Beyond that, end the column with a `+14 more` card. Two accent elements, normally the broken limit and the blocked card. There are no connectors.

## Anti-patterns

- The whole backlog on the board.
- A limit that is shown and then ignored by the accent rules.
- Priority encoded in card colour.

## Examples

- `assets/example-kanban.html`: minimal light, a repair café
- `assets/example-kanban-dark.html`: minimal dark
- `assets/example-kanban-full.html`: full editorial
