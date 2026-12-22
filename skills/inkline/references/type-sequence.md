# Sequence

**Best for:** the messages two or more parties exchange, in order over time: a protocol handshake, a login and token refresh, an API request and its response, a cache miss, a retry. Time runs down the page. Suits an auth flow, an API call trace or an incident reconstruction.

**Not this type:**

- One request with real durations on a time axis: `type-trace.md`.
- Commands, events and read models on lanes: `type-event-model.md`.
- Steps and decisions with no distinct actors: `type-flowchart.md`.
- What one object may do over its life: `type-state.md`.

## Parts

- **Actors.** Boxes of equal size in one top row, left to right in the order they first speak.
- **Lifelines.** A dashed vertical line under each actor: `stroke="{ink @ 0.20}"`, `stroke-dasharray="3,3"`.
- **Activation bar.** 8 wide on the lifeline while that actor is working: fill `{ink @ 0.06}`, stroke `{muted}` 0.8.
- **Messages.** Horizontal lines, at least 24px apart (the examples use 48). Each has a label of 14 characters or fewer on a `{paper}` mask. A long real request line may run longer if it clears both lifelines.

## Message styles

| Message | Line | Head |
|---|---|---|
| Call to another service | solid `{link}` 1.2 | filled, `arrow-link` |
| Reply | `{muted}`, dashed `5,4` | filled, `arrow` |
| The result the reader came for | solid `{accent}` 1.4, at most two | filled, `arrow-accent` |
| Async, no reply awaited | `{muted}`, dashed `5,4` | open, `arrow-open` |

### Open arrowhead (async)

The open head is what says "nobody waits". Define it once next to the other markers:

```svg
<marker id="arrow-open" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
  <polyline points="0 0, 8 3, 0 6" fill="none" stroke="{muted}" stroke-width="1.2"/>
</marker>
```

## Combined fragments

A frame around some messages says they are conditional or repeated. Three kinds are supported.

| Tag | Meaning | Regions |
|---|---|---|
| `ALT` | exactly one branch runs | two, split by a divider |
| `OPT` | runs only if the guard holds | one |
| `LOOP` | repeats while the guard holds | one |

```svg
<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{ink @ 0.02}" stroke="{ink @ 0.22}"/>
<rect x="{x}" y="{y}" width="40" height="16" rx="2" fill="{paper}" stroke="{ink @ 0.22}"/>
<text x="{x+20}" y="{y+12}" text-anchor="middle" font-size="8" letter-spacing="0.12em">ALT</text>
<text x="{x+12}" y="{y+36}" font-size="8">[token valid]</text>
<line x1="{x+8}" y1="{split}" x2="{x+w-8}" y2="{split}" stroke="{ink @ 0.20}" stroke-dasharray="4,3"/>
<text x="{x+12}" y="{split+24}" font-size="8">[else · 401]</text>
```

- Dark skins use `{ink @ 0.04}` for the frame fill.
- The frame covers every lifeline its messages touch, with at least 12px inside each edge.
- Every region has a guard in square brackets, within about 20px of the region's top. The first message sits at least 24px below it.
- A divider has 16px or more of clear space above and below.

`par`, `critical`, `break`, `ref`, create and destroy marks, found and lost messages and timing bars are not drawn. If the story needs them, split it or choose another type.

## Complexity budget

- 5 lifelines.
- 12 messages.
- 1 fragment. Two only if both are single-region `OPT` or `LOOP`.
- An `ALT` has 2 regions. Fragments do not nest.

## Anti-patterns

- Arrows that slope. Time belongs to the vertical axis, and a slope claims a delay you did not measure.
- A reply drawn solid. The reader takes it for a new call.
- A fragment with no guard.
- Accent on every successful reply.
- A lifeline for something that never sends or receives.

## Examples

- `assets/example-sequence.html`, `-dark`, `-full`: borrowing a book at a kiosk, with a receipt sent without waiting
- `assets/example-sequence-oauth.html`, `-dark`, `-full`: a podcast app whose token may have expired, with an `ALT` refresh branch
