# Primitive: threads

**What it is:** a way to draw a flow without boxes. Each line is one real item, such as a ticket, a request, an attempt or a task. The reader can count the lines, see how many go each way, and follow one from start to end.

**Use it when** the items were counted and the split is the message: a queue, a decision, a set of barriers, work shared between agents.

**Do not use it when:**

- Nobody counted anything. A bundle claims an amount. Draw one plain connector.
- The notation is a standard: P&ID, electrical single-line, sequence, ER / database, quantum circuit. Its readers expect the standard symbols.
- The amounts are money, energy or percentages. Use **Sankey** (`type-sankey.md`).

## Marks

| Mark | Drawing | Meaning |
|---|---|---|
| Thread | 1.15px line, `muted` | one item |
| Heavy thread | 2.4px line, `ink` or `accent` | the item or path that the figure is about |
| Post | upright bar, 10px wide, `rx=5`, 2px `ink` stroke, `paper` fill | a question, a barrier, an agent or a place the item passes through |
| Source post | the same, filled `ink` | gives out the items |
| Weak post | the same, no fill, dashed `4,3` in `accent` | a barrier that is not working |
| Dot | `r=2.8` | the thread starts or stops here |
| Numeral | `{title}` font at 28 | how many lines there are |

Names are `{node-name}` at 14, and the caption below is the same family, regular, at 12. The accent still marks at most two things. A bundle of one colour is one thing.

## Layout

- **Pitch:** 7px between threads, 10 or 11px when there are 12 or fewer. Never under 5px.
- **Turns** are right angles with concentric corners: the thread on the inside of the turn gets the smaller radius, so the spacing never changes. The smallest radius is 5px.
- **Order** is kept from start to end. Threads that leave together sit next to each other, so bundles split without crossing.
- **A post covers exactly the threads that pass through it,** with about 8px to spare on each side. A thread that ends at a barrier ends 4px or more before it, with a dot.
- **Decisions** print `yes` and `no` beside the branches, as in any flowchart.
- **Length may carry time.** When it does, draw an axis and use one scale for the whole figure.
- **At most 40 threads.** Above that, one thread stands for ten or a hundred items, and the legend says so.

## Exceptions to the connector rules

These hold only for the threads of one bundle:

- Rule 1: corner radii differ from 8px, because they are concentric. A queue whose length is time may join its step with a curve.
- Rule 3: threads run closer than 12px to each other, but never on top of each other.
- Rule 4: threads share the side of a post at their own pitch.

A connector that is not part of a bundle follows every rule as usual.

## Drawing it

`scripts/inkline_draw.py` draws the marks:

```python
d.bundle([(168, 224), (440, 224), (440, 400), (800, 400)], 19)   # 19 threads, concentric corners
d.dots(800, 400, 19)
d.post(312, 176, 240, "Known answer?")
d.numeral(860, 408, 19, "answered in a minute")
```

`bundle()` refuses a diagonal, a corner that is too tight, and more than 40 threads.

### Machine-readable data contract

- `<g data-threads data-total>` wraps the marks. Each item: `<path data-thread="<id>" data-tags="in open manager">`. The tags name the groups it belongs to.
- Each post: `<rect data-gate data-tags="<tag>">`, where every thread with that tag passes through it and no other thread does.
- Each printed count: `<text data-tally data-count data-set="<tag>" data-of="<split>">`. The counts of one split add up to the total.
- A line that sends an item back: `<path data-returns="<thread id>">`, starting where that thread ends.
- **Value stream** and **Bowtie** carry their own contract (`type-value-stream.md`, `type-bowtie.md`).

`scripts/verify-type-contracts.py` counts the lines and compares them with the printed numbers.

## Anti-patterns

- Threads as texture. If the number of lines is not a number in the data, it is decoration.
- A bundle with no numeral. The reader should not have to count to learn the amount.
- Boxes and threads in one flow. Choose one.

## Examples

- `assets/example-flowchart-threads.html`, `-dark`, `-full`: 32 requests through two questions
- `assets/example-value-stream.html`: queues, with length as time
- `assets/example-bowtie.html`: attempts that end at the barrier that stops them
- `assets/example-pattern-multi-agent.html`: six tasks, one of them sent back
