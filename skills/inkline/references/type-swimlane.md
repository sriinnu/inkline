# Swimlane

**Best for:** a cross-functional process where the handoffs matter: which team or vendor owns each step, and where work passes from one to another, as in a publishing or shipping pipeline. Suits a multi-team workflow and approval flows.

**Not this type:**

- What the customer sees against what happens backstage → **Service blueprint** (`type-service-blueprint.md`).
- Each step also needs its input, output and tool → **Process** (`type-process.md`).
- A grid of roles and permissions or R/A/C/I letters → **DP security matrix** (`type-dp-security-matrix.md`).

## Layout conventions

- One horizontal lane for each actor, five at most. Name the lane in a left column with an `eyebrow`-role label.
- Separate lanes with 1px hairlines. Draw the outer two and the label-column rule a little stronger.
- A step is a rectangle inside its owner's lane. Time runs left to right.
- An arrow that crosses a lane is a handoff. Put the accent on the one that costs the most in coupling or delay.
- A loop back for rework is dashed.
- Lanes can hold different numbers of steps. One is fine.

The example mends a street light through four lanes of 88px. The accent marks the handoff that costs a second trip.

## Anti-patterns

- A lane with no name.
- A step that sits across two lanes. Choose one owner.
- Arrows that zigzag. Reorder the steps until most of the flow runs one way.

## Examples

- `assets/example-swimlane.html`: minimal light
- `assets/example-swimlane-dark.html`: minimal dark
- `assets/example-swimlane-full.html`: full editorial
