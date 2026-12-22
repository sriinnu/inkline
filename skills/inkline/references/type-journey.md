# Journey

**Best for:** one kind of user moving through a process, and where it goes well or badly: from sign-up to first value, from order to return. Suits customer experience, stage by stage, with sentiment.

**Not this type:**

- What staff and systems do behind it: `type-service-blueprint.md`.
- Features to build against the journey: `type-story-map.md`.
- Dates and milestones: `type-timeline.md`.

## Layout

`viewBox="0 0 1200 520"`. Up to six columns 200 wide with 24px gutters and a 64px left margin, so `column_left = 64 + i * 224`. Each column is headed `STAGE n` in 8px mono over its name at 12px semibold.

Below the heads is a sentiment band 160 tall with three `{rule}` hairlines 80 apart, labelled high, neutral and low. Each stage takes one of five levels, half a step apart. Join the points with straight `{muted}` segments at 1.5 and mark them with dots of radius 5. These segments are data, so they need not turn at right angles.

Under the band are up to three rows: actions (12px), touchpoints (9px `{muted}`), and an optional third.

## The trough

The lowest point is why the figure exists. Its dot and the segment leading into it take the accent. Add up to two pain markers under that stage: small boxes with a dashed `3,3` accent border at half strength and 8px text. The legend has three keys: sentiment line, trough, pain.

## Honesty

A curve looks like measurement. Say where the levels come from: interviews, survey, or the team's guess. No numbers on the axis unless they were collected, no emoji faces, no vertical text.

## Anti-patterns

- A blend of several personas in one line.
- A curve smoothed into shapes the data does not have.
- A pain marker on every stage.

## Examples

- `assets/example-journey.html`: minimal light, a bad knee over five stages
- `assets/example-journey-dark.html`: minimal dark
- `assets/example-journey-full.html`: full editorial
