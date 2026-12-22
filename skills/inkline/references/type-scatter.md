# Scatter plot

**Best for:** the relationship between two measured variables, one mark per item: correlation or the lack of it, clusters, outliers. Two variants: **bubble** adds a third quantity as area, **beeswarm** shows one variable with every item as its own dot. Suits a distribution of items on two continuous axes, and its outliers.

**Not this type:**

- One variable over time → **Line** (`type-line.md`).
- Categories with one value each → **Bar** (`type-bar.md`).
- Judged positions on two unmeasured axes → **Quadrant** (`type-quadrant.md`).
- A binned distribution → **Distribution** (`type-distribution.md`).

## Layout

- `viewBox="0 0 1000 524"`. Plot x 80 to 960, y 40 to 420. Y rule at x=80, X rule at y=420.
- 5 to 30 points. Below 5, write a sentence; above 30, use a beeswarm or a density contour.
- 4 to 6 ticks and gridlines per axis at equal steps, `arrow-label` 8px. Name both axes.
- Include zero when absolute position matters. For a narrow range far from zero, use tight bounds and state them.
- Name the focal point and at most two outliers, never all.
- Optional: a dashed trend line (`ink @ 0.18`, `4,3`), only when the trend is plain to see, or dashed median lines with a `muted` label on each quadrant.

Every circle sits on a `paper` circle of the same radius, so gridlines do not show through. Points are `r=5`; the focal point is `r=6` in `accent`.

```svg
<circle cx="168" cy="103" r="5" fill="{paper}"/>
<circle cx="168" cy="103" r="5" fill="{muted @ 0.20}" stroke="{muted}" stroke-width="1"/>
<circle cx="872" cy="372" r="6" fill="{paper}"/>
<circle cx="872" cy="372" r="6" fill="{accent @ 0.15}" stroke="{accent}" stroke-width="1.2"/>
```

A plain scatter has one size. For a third value use the bubble variant.

## Rules shared by bubble and beeswarm

- Each mark declares its value in `data-*` and the verifier recomputes the scale from the marks themselves. Never move a mark to relieve crowding.
- One accent mark, the one the story is about. Every other mark uses `ink` or `muted`, never a hue per item or group. Label text stays `ink` or `muted`.
- Bind every label to its mark with `data-name` (unique, not empty) and every tick with `data-tick` and `data-value`. Put small-caps labels on a paper mask.
- Position marks, labels and ticks with their own attributes only. No `transform`, `translate`, `rotate`, `scale`, CSS geometry (`cx`, `cy`, `r`, `x`, `y`) or motion path, inline, in `<style>` or on an ancestor. A rotated axis caption is fine.
- State the bounds in the source line, say when a scale is log, and count anything left out.

## Bubble

**Best for:** three quantities per item where the combination is the story, such as latency, error rate and request volume by service. Not for a third value that is a category, or one spanning orders of magnitude.

- 5 to 15 bubbles. The parent plot frame and ticks.
- **Area carries the value:** `r = K·√value` with one K for the figure (the example uses 4.2). State the area scale. Zero or negative values cannot be drawn.
- Paint the largest first, so a small bubble is never buried.
- Fills are `ink` from 0.14 on the largest to 0.35 on the smallest, to even out visual weight. Tone is not a variable: the legend says "faintest fill is the largest bubble" (never "darkest", which is wrong in dark mode). Every bubble has a `muted` stroke, which carries its edge.
- Label the focal bubble and 2 or 3 others.

```svg
<circle cx="537.6" cy="154" r="38.6" fill="{paper}"/>
<circle data-name="Payments" data-x="260" data-y="2.8" data-size="760" cx="537.6" cy="154" r="38.6" fill="{accent @ 0.15}" stroke="{accent}" stroke-width="1.2"/>
<text data-name="Payments" data-role="label" x="538" y="108" text-anchor="middle">PAYMENTS</text>
<text data-tick="x" data-value="300" x="608" y="440" text-anchor="middle">300</text>
```

Gate: `scripts/verify-bubble.py`, tested by `scripts/test-verify-bubble.py`. It does not check that an axis starts at zero.

## Beeswarm

**Best for:** a whole distribution where each item deserves a mark and the shape and tail matter, such as per-request latency. Not for two variables, comparing many groups (use a ridgeline) or fewer than 20 values.

- 20 to 300 dots, all `r=4` or one other shared radius, the focal dot included.
- One horizontal value axis at y=420 with vertical gridlines only. The scale is linear.
- Dots dodge above and below a midline (y=230 in the example) at a pitch of `2r+2`. The dodge is packing and carries no value: say so in the source line. Do not sort it by a second variable.
- No two dots overlap, equal values share an x position, nothing is binned, jittered or dropped.
- Every non-focal dot has the same fill (`ink @ 0.55`) and a `muted` stroke.
- At most 6 labelled dots, each on a hairline leader, alternating above and below.
- Tick the value axis only; `data-tick="y"` is a failure.

```svg
<circle data-value="90" cx="260" cy="250" r="4" fill="{ink @ 0.55}" stroke="{muted}" stroke-width="0.75"/>
<circle data-value="431" data-name="req-4c1f" cx="942" cy="230" r="4" fill="{accent @ 0.55}" stroke="{accent}" stroke-width="1.2"/>
<text data-name="req-4c1f" data-role="label" x="942" y="120" text-anchor="middle">REQ-4C1F</text>
<text data-tick="x" data-value="200" x="480" y="440" text-anchor="middle">200</text>
```

Gate: `scripts/verify-beeswarm.py`, tested by `scripts/test-verify-beeswarm.py`.

## Examples

- `assets/example-scatter.html`: minimal light
- `assets/example-scatter-dark.html`: minimal dark
- `assets/example-scatter-full.html`: full editorial
- `assets/example-bubble.html`: bubble, minimal light
- `assets/example-bubble-dark.html`: bubble, minimal dark
- `assets/example-bubble-full.html`: bubble, full editorial
- `assets/example-beeswarm.html`: beeswarm, minimal light
- `assets/example-beeswarm-dark.html`: beeswarm, minimal dark
- `assets/example-beeswarm-full.html`: beeswarm, full editorial
