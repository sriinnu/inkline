# P&ID

**Best for:** the pipes, vessels, pumps, valves and instruments of a process plant, with tags, so a reader can follow both the product and the control loop. It is a readable summary of a piping and instrumentation diagram, for reviews, training and operating documents.

**Not this type:**

- Steps with no equipment → **Process** (`type-process.md`).
- Control system levels, from sensors to business systems → **Layer stack** (`type-layers.md`) with the Purdue variant.
- Electrical supply → **Electrical single-line** (`type-single-line.md`).
- Software moving data → **Data flow** (`type-data-flow.md`).

## Layout conventions

- **Product runs left to right** in 2px solid pipes with a flow arrow at the end.
- **Signals are dashed** and thinner. They never look like pipes.
- **Instruments are circles** with the function letters above and the loop number below. A line across the middle means it is in the control room; no line means it is in the field.
- **Tags follow ISA-5.1 letters:** `LT` level transmitter, `LIC` level indicating controller, `LV` level valve, `PSV` pressure safety valve.
- **Valves** are two triangles tip to tip; a dome on top is an actuator. Print what a valve does when power or air fails.
- The accent marks one control loop.

### Machine-readable data contract

- `<g data-pid>` wraps the marks. Every item carries a unique `data-tag`; instruments also `data-mount="field|panel"`.
- Pipes, and the short connection from a vessel or pipe to its instrument: `<path data-pipe data-from data-to>`, solid. Signals: `<path data-signal data-from data-to>` with a dash pattern.

## Anti-patterns

- Dropping the relief valve to save space. If the vessel has one, it is in the figure.
- Pictures of equipment instead of symbols.
- Using this figure to build or operate a plant. It is a summary; the controlled drawing is the authority.

## Honesty rules

- Each controller reads a transmitter and moves a valve with the same loop number.
- State in the caption that the figure is simplified, and name the drawing it summarises when there is one.
- Budget: 16 tagged items, 3 control loops.
- `scripts/verify-type-contracts.py` checks the tags, what each pipe and signal connects, and each control loop. It cannot tell that an item is missing, plus the budget. It does not read names or prose, so look at the picture for those.

## Examples

- `assets/example-pid.html`: minimal light
- `assets/example-pid-dark.html`: minimal dark
- `assets/example-pid-full.html`: full editorial with cards
