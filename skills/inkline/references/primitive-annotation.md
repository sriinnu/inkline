# Annotation callout

A short aside in the margin, joined to one element by a dashed curve. It says why that element matters. It does not name it: a name belongs on the element. In the schematic map example the aside reads "copies stay in the EU".

A callout is not the one-line takeaway that some examples set under a figure in `IBM Plex Sans` italic. That line has no leader and points at nothing.

## Markup

```svg
<text x="{tx}" y="{ty}" fill="{ink}" font-size="14" font-style="italic"
      font-family="{callout}" text-anchor="end">{aside}</text>
<path d="M {sx} {sy} Q {cx} {cy} {ex} {ey}" fill="none"
      stroke="{ink @ 0.40}" stroke-width="1" stroke-dasharray="4,3"/>
<circle cx="{ex}" cy="{ey}" r="2" fill="{ink}"/>
```

`{callout}` is the italic `Fraunces` role in [style-guide.md](style-guide.md#typography). The curve starts beside the text and ends in a dot on the element.

## Rules

- At most two callouts in a figure.
- Put the text in a free margin, outside the drawing.
- The leader is dashed and has no arrowhead, so nobody reads it as a flow.
- The leader does not cross a connector or a lifeline. Move the text if it would.
- Keep the italic serif. Italic sans or mono looks like one more label.

## Colour

| The aside is about | Text | Leader |
|---|---|---|
| Anything ordinary | `ink` | `ink` at 0.40 |
| The focal element | `accent` | `accent` at 0.50 |
| Background detail | `muted` | `ink` at 0.30 |
