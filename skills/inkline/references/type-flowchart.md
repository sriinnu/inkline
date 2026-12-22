# Flowchart

**Best for:** a decision somebody has to make or a procedure that forks: should I do this, retry or fail, approve or reject, which queue a ticket goes to. Suits branching logic, an algorithm, support triage or an onboarding path.

**Not this type:**

- Who does each step → **Swimlane** (`type-swimlane.md`).
- States of one thing and what moves it between them → **State machine** (`type-state.md`).
- Messages that expect a reply → **Sequence** (`type-sequence.md`).

## Layout conventions

The shape says what a node is. Color does not.

| Node | Shape |
|---|---|
| Start or end | oval, `rx=20` |
| Step or action | rectangle, `rx=6` |
| Decision | diamond, three exits at most |
| Branches rejoin | filled `ink` dot, `r=4` |

- Run the main path from top to bottom. Send the other exit sideways, to the right first.
- Label every arrow that leaves a diamond, including the obvious one.
- Use the accent once: on the path most people should take, or on the one decision that matters.
- Where two arrows have to cross, give one a small arc jump.
- A legend under a hairline names each shape in use.

The example asks whether a loaf is ready to bake: two checks, a loop back to wait and look again, and one accented path that ends at the oven.

## Anti-patterns

- Fill color used to tell node types apart.
- A diamond with four or more exits. Split it into two decisions.
- A branch with no label.

## Counted flows

When each case was counted, draw one thread for each instead of one arrow for each branch. See [primitive-threads.md](primitive-threads.md).

## Examples

- `assets/example-flowchart.html`: minimal light
- `assets/example-flowchart-dark.html`: minimal dark
- `assets/example-flowchart-full.html`: full editorial
- `assets/example-flowchart-threads.html` (also `-dark`, `-full`): counted requests
