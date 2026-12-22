# Terminal pane

A second skin that sets the page as one pane of a terminal session: the command on top, a status bar at the bottom. Use it for a developer tool's launch post or a social card read by engineers. For long-form writing, or for output that must match a brand, use the light, dark or full variant.

Copy `assets/template-terminal.html`. `assets/example-loop-terminal.html` shows a finished figure. The colours are the nine tokens in [style-guide.md § Terminal skin](style-guide.md#terminal-skin-opt-in-alternate). They are fixed: onboarding does not change them, and the light-to-dark inversion does not apply.

## Page parts

```html
<main class="pane">
  <div class="session">
    <p class="command">{command that draws or explains the figure}</p>
    <h1>{Diagram title}</h1>
    <figure class="plate"><svg>...</svg></figure>
  </div>
  <p class="status"><span><b>{slug}</b></span><span>{one plain fact}</span></p>
</main>
```

- The stylesheet puts `$ ` before the command, in the accent colour. Do not type it.
- The status bar replaces a legend when one short line can hold it, such as `solid: next stage · dashed: writes to the history`. Leave the right side empty when there is nothing to say.
- No window buttons. They imitate one desktop and say nothing about the subject.
- Keep `.plate` around the figure: it scrolls on a narrow screen.

## Inside the SVG

Replace each role with its `terminal-` token: `paper`, `ink`, `muted`, `soft`, `accent`, `accent-tint`. A second point of emphasis gets weight or size in `terminal-ink`, never another colour. No pure black. A dot grid, if used, is white at 0.06 to 0.08.

Set all text in mono, the one place where that is right. Make each role 1 to 2px larger than in the default ramp, because mono reads small and these cards are seen in a feed:

| Role | Size in the loop example |
|---|---|
| Node name | 14px |
| Sublabel | 10px |
| Arrow label (none in this example) | 10px |
| Hub name | 18px |
