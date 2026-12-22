# Fishbone

**Best for:** sorting the possible causes of one observed effect into categories during a review: why latency rose, why a release slipped. Suits root-cause analysis and an incident post-mortem.

**Not this type:**

- One hazard with barriers before and after it: `type-bowtie.md`.
- Events in the order they happened: `type-timeline.md`.
- Loops where an effect feeds its own cause: `type-causal-loop.md`.

## Parts

- **Head.** A 200 by 96 box, radius 6, stating the effect as something observed, such as "Concert began 25 minutes late". Do not write the fix there.
- **Spine.** A 1.2px `{ink}` line into the head.
- **Bones.** 60 degree lines from the spine, alternating above and below. Each ends in a category tag, 120 by 28, radius 4, 12px semibold.
- **Sub-causes.** Short horizontal ticks, 32 long in `{soft}`, with an 11px label. Three per bone at most.

Accent goes on the bone and tag of the confirmed cause, and on the head. Say in the figure whether the cause is confirmed or suspected.

## Geometry

The examples use `viewBox="0 0 1320 600"`, with `HEAD = 1080` and the spine at `CY = 320`.

```
attach_x(k) = HEAD - 80 - k * 160          k = 1 is nearest the head
far end     = (attach_x - 96, CY -/+ 168)   above, then below
```

| Bone k | Attaches at x | Far end |
|---|---|---|
| 1 | 840 | (744, 152) |
| 2 | 680 | (584, 488) |
| 3 | 520 | (424, 152) |
| 4 | 360 | (264, 488) |
| 5 | 200 | (104, 152) |

Five bones fit. A sixth, the most allowed, needs `HEAD` and the viewBox width raised by 160 each.

A tick sits a fraction of the way along its bone: m/6, with m = 2 and 4 for two causes, or 1, 3 and 5 for three.

```
tick_x = attach_x - 16 * m        tick_y = CY -/+ 28 * m
label:  right aligned at tick_x - 38, y = tick_y + 3
```

Paint in this order: background, spine, bones, ticks, tags, head, legend. Bones and ticks are the only lines allowed off the right angle.

## Budget

6 bones, 3 sub-causes each, 18 in all.

## Anti-patterns

- Categories copied from a template with nothing under them.
- "Human error" as a cause. Say what made the error possible.
- Guesses drawn like findings.

## Examples

- `assets/example-fishbone.html`: minimal light, a concert that started late
- `assets/example-fishbone-dark.html`: minimal dark
- `assets/example-fishbone-full.html`: full editorial
