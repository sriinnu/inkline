# State machine

**Best for:** the statuses one thing can be in and what moves it between them: the lifecycle of an order, a document, a connection, a queued job with retries or a multi-step wizard. A finite state machine. Suits order status, form logic, auth sessions and queue items.

**Not this type:**

- Messages between several parties: `type-sequence.md`.
- Steps and decisions of a procedure: `type-flowchart.md`.
- A cycle of work feeding a shared store: `type-loop.md`.

## Marks

| Mark | Drawing |
|---|---|
| State | radius 8 box, tagged `STATE`, name and a short sublabel |
| Start | filled `{ink}` dot, radius 6 |
| End | ring of radius 8 around a dot of radius 5 |
| Transition | arrow labelled `event [guard] / action`, as much of it as applies |

Main transitions run straight along the reading direction. A return path or self-loop arcs above, dashed `5,4`, so it reads as going back. Accent the transition that matters most, or its target.

If there are more than twice as many transitions as states, split the machine. For "any state can fail", write `* → Error on timeout` as a note instead of drawing every line.

## Lifecycle

A lifecycle with four or five phases can group its states into bands such as wait and recovery, primary phases and terminal outcomes. See `semantic-patterns.md#9-lifecycle-phase-map`.

## Anti-patterns

- A state named for an action ("Sending email"). States are conditions that hold.
- No start, or a dead state that is not marked as an end.
- Guards that overlap, so two transitions could both fire.

## Examples

- `assets/example-state.html`, `-dark`, `-full`: draft to archived
- `assets/example-state-lifecycle.html`, `-dark`, `-full`: the phase map
