# Gantt

**Best for:** a project plan or roadmap on a calendar: tasks and milestones with start dates and durations over weeks or months, and what overlaps. Suits parallel tracks, phases and sequencing.

**Not this type:**

- Points in time with no duration: `type-timeline.md`.
- What depends on what: `type-dependency.md`.
- Spans inside one request: `type-trace.md`.

## Layout

Task names sit in a column from x = 20 to 200. Time runs from x = 200 to 960.

```
pitch = timeline_width / total_weeks
x     = 200 + start_week * pitch
width = duration_weeks * pitch
```

Rows are 40 apart and bars are 24 tall, radius 4. Month names are 8px mono over a hairline at y = 64, with faint week lines below. Phases are faint background zones with an eyebrow label. A dashed `{muted}` line may mark today.

Ordinary bars are `{muted @ 0.15}` with a `{muted}` stroke. One bar is focal, such as the review everything waits on, in accent. Draw no dependency arrows. If they matter, use the dependency type beside this one.

## Budget

12 tasks, and 5 running in parallel within a phase. Group the rest into one bar per phase.

## Anti-patterns

- Bars whose length does not match the dates.
- A today line on a chart that will be read next month, with no date beside it.
- Fifty tasks exported from a tracker.

## Examples

- `assets/example-gantt.html`: minimal light, a library move in twelve weeks
- `assets/example-gantt-dark.html`: minimal dark
- `assets/example-gantt-full.html`: full editorial
