# Event model

**Best for:** how a system behaves over time as one strip read left to right: the screen a person sees, the command it sends, the event that is stored, and the read model built from it. Each event is a fact in the past tense. Use it to design or explain event-sourced and message-driven systems, and to write up an event storming session.

**Not this type:**

- Messages between services, with returns and waiting → **Sequence** (`type-sequence.md`).
- The states one object can be in → **State machine** (`type-state.md`).
- Who does which step in a process → **Swimlane** (`type-swimlane.md`). Lanes here are kinds of thing, not people.
- How a customer feels along the way → **User journey** (`type-journey.md`).

## Layout conventions

- **Three lanes, in this order:** screens on top, commands and read models in the middle, events at the bottom.
- **Columns are time.** One element for each lane and column; nothing sits between columns.
- **Links follow the pattern:** screen → command → event → read model → screen. A read model may also feed a command, for automation.
- **Events** are named in the past tense (`Table requested`), commands as orders (`Request table`), read models as nouns (`Open requests`).
- **Links never point left.** Time does not run backwards; repeat the element later instead.
- The accent goes to the one event the story turns on.

### Machine-readable data contract

- `<g data-event-model data-x0 data-step>` wraps the marks.
- Each element: `<rect data-element data-kind="screen|command|read|event" data-col>`.
- Each link: `<path data-from data-to>` naming two elements.

## Anti-patterns

- Database tables or services in the event lane. Events are facts, not places.
- A screen that writes an event directly. The command is where a request can be refused.
- One giant strip for the whole product. Draw one workflow for each figure.

## Honesty rules

- Every event comes from a command and every read model comes from an event. A box fed by nothing is a missing fact.
- Show the refused case in words when a command can fail.
- Budget: 14 elements, 7 columns, 3 lanes.
- `scripts/verify-type-contracts.py` checks columns, lanes, the allowed links and where each link starts and ends, plus the budget. It does not read names or prose, so look at the picture for those.

## Examples

- `assets/example-event-model.html`: minimal light
- `assets/example-event-model-dark.html`: minimal dark
- `assets/example-event-model-full.html`: full editorial with cards
