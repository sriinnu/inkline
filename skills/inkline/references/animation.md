# Optional animation

Motion may show order, build-up, evaluation, containment or spread. It never supplies meaning that the still figure lacks. Add it only when asked, or when it makes one of those five clearly easier to follow. Otherwise the mode is `none` and the file is static HTML.

To make a moving figure, copy [`assets/template-motion.html`](../assets/template-motion.html). `example-queue-animated.html`, `example-policy-trace-animated.html` and `example-paved-road-animated.html` in `assets/` show it in use.

## Modes

Set one on the root: `data-motion-mode="none|reveal|step|loop"`.

| Mode | What happens | Script and controls | Use for |
|---|---|---|---|
| `none` | The finished figure | No JavaScript, no controls | The default; print and export |
| `reveal` | One run on load, ending complete | CSS-only up to 5s, else the standard controller | A short ordered explanation |
| `step` | Starts paused; the reader steps through | The standard controller | Teaching, comparing, policy traces |
| `loop` | One decorative token travels again and again | CSS-only, one cycle of 3s or more | A hint of flow direction |

Only `reveal` autoplays, once. It does not restart on scroll or without Replay. Only `loop` repeats, and nothing that carries meaning may loop: queue counts, typed fields, verdicts and log entries finish and stay.

A process that repeats for every item, such as a queue or a request loop, shows that in the finished frame: items at different stages and a labelled return edge. Do not replay the run with new IDs.

## Static first

1. **The source is complete.** Every node, label, connector, status and outcome is visible before any script runs. Only selectors under `.motion-ready` hide or move things, and the script adds that class after the first render succeeds. If it fails earlier, the reader still sees everything.
2. **CSS does the drawing.** The inline JavaScript only binds the controls, sets step and state attributes, times the steps and writes to the status region. It does not fetch, inject markup, measure paths or edit labels and values.
3. **Order is explicit.** Mark items `data-motion-item data-step="N"`. Steps run from 1 without gaps, DOM order follows the story, and at most two items share a step.
4. **One clock.** `--motion-step` is the transition and `--motion-hold` the pause; the running time is the step count times the hold. Timing is deterministic: no random values, springs or transition events. Declare `data-step-count`.
5. **One timer chain per root.** Use `setTimeout`, never `setInterval`. Clear it on Pause, on Replay, when the page is hidden and as soon as the last step renders. A hidden page pauses and does not catch up. At the end `data-frame` is `end`. Replay starts from step 0.
6. **Scoped state.** Controls act on the nearest `[data-motion-root]`. IDs, timers, status regions and steps never cross figures.

## Budgets

Motion does not raise the still figure's node or connector limits.

| Item | Limit |
|---|---|
| Steps | 8 at most, 3 to 6 is best |
| Marked items | 12, at most 2 entering together |
| Drawn paths | 2, one active |
| Loop tokens | 1 |
| Transition | 160 to 600ms |
| Hold | 400 to 1200ms |
| Autoplay total | 3 to 8s |
| Travel | 24px |

The one exception to the travel limit is a part in an exploded axonometric, which rises straight up by its declared `--lift`. `scripts/verify-exploded.py` checks that distance against the geometry ([type-exploded.md](type-exploded.md)).

Never animate layout positions, routes, the `viewBox`, node sizes or meaningful text. No zoom, parallax, bounce, shake, glow, particles or endless blinking. Nothing flashes more than three times a second.

## Primitives

Each one says its state in text, count, symbol, pattern or outline as well as colour. Nothing is color-only.

| Primitive | How it works | Still and reduced-motion frame | Limit |
|---|---|---|---|
| **Path draw** | A decorative copy of a connector with `pathLength="1"` and an animated dash offset | The labelled connector | 2 paths |
| **Staggered reveal** | Items fade in and rise by up to 8px | All stages | 8 steps, 12 items |
| **Queue counter** | Fixed slots fill, beside a written count | Full queue and count | 5 items, no reordering |
| **Typing / field population** | The full string is in the source; a clip or row reveal shows it | All text and fields | 32 typed characters or 6 fields |
| **Policy evaluation** | Ordered rule rows with a written status and an outline on the current one | Every state and outcome | 3 to 6 rules, 2 traces |
| **Flow token** | An `aria-hidden` dot on a fixed path | No dot; the connector stays | 1 token |
| **Containment** | Children appear, then a labelled boundary | Children and boundary | 1 boundary change |
| **Audit append** | Log rows appear in order, with fixed times or sequence numbers | The whole log | 5 rows |

A policy trace writes `PASS`, `FAIL`, `SKIPPED` or `NOT REACHED` beside a symbol.

## The controller

The script in `template-motion.html` is the contract. Copy its body exactly: `verify-motion.py` and `self_check.py` reject a changed or second script, whatever attributes it carries. Change the diagram and the slug in the IDs, and keep the state and control attributes. The CSS below the diagram's own styles belongs to it too, including the `prefers-reduced-motion` and `@media print` blocks.

A `step` figure has native buttons for Play, Pause, Replay, Previous, and Next outside the SVG, marked `data-motion-action="play|pause|replay|prev|next"`, at least 44×44px, with visible focus, a disabled state and `aria-pressed` on play and pause.

With focus inside the figure:

| Key | Action |
|---|---|
| `ArrowRight`, `ArrowLeft` | Next or previous step |
| `Home`, `End` | Start or complete frame |
| `Space` | Play or pause, unless a button has focus |
| `R` | Replay, only without Ctrl, Command or Alt |

Keys typed in inputs and on links are left alone, and focus never moves when the frame changes.

Show the key hints as text. Put the status region (`role="status" aria-live="polite" aria-atomic="true"`) inside the motion root and outside `[data-motion-controls]`, so hiding the controls does not silence it. It announces what the reader did, not each autoplay frame.

The SVG `<title>` and `<desc>` describe the meaning, not the animation. Decorative overlays have `aria-hidden="true" focusable="false"`.

## Still frames

Under `prefers-reduced-motion: reduce` the figure opens complete, the controls are hidden and disabled, decoration is hidden, the root has `data-motion-state="reduced"`, and the status says playback is unavailable.

The same complete frame, with `data-frame="static"`, appears for `?motion=static`, `<html data-motion="static">`, mode `none`, print and no JavaScript. PNG and SVG export use it unless the user asks for a named step; SVG export drops the controls and scripts.

To take a screenshot, open `?motion=static`, wait for `document.fonts.ready` and confirm `data-frame="static"`. Do not wait a fixed time. Two captures with the same URL, viewport, fonts and scale are identical to the pixel.

For visual tests, `?motion=step&step=N` shows one frame with no transition. `N` is a whole number from 0 to `data-step-count`; anything else is ignored.

## Verify

```bash
python3 scripts/verify-motion.py path/to/figure.html
python3 scripts/test-verify-motion.py
python3 scripts/lint-skin.py path/to/figure.html
```

These run from a repository checkout. Then try it in a browser:

1. With JavaScript off, the whole figure is there.
2. With reduced motion, it is complete, without controls, and says so.
3. By keyboard alone, every control and key works.
4. Pause, resume and replay twice; order and end state do not change.
5. Two `?motion=static` captures match.
6. Print and exports show no controls or tokens, and every label.
