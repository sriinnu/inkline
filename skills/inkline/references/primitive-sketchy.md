# Sketchy filter

A small SVG filter that makes lines waver, as if drawn by hand. It changes how shapes look and nothing about where they are. Use it when a figure should read as a working sketch or sits inside an essay. Leave it off for reference documentation, dense figures and tight alignments, where the wobble reads as noise. Check dark variants by eye before you ship them.

## Markup

The section blueprint variant (`assets/example-section-blueprint.html`) uses it on its structure layer:

```svg
<defs>
  <filter id="{slug}-sketchy" x="-2%" y="-2%" width="104%" height="104%">
    <feTurbulence type="fractalNoise" baseFrequency="0.02" numOctaves="2" seed="4"/>
    <feDisplacementMap in="SourceGraphic" scale="1.5"/>
  </filter>
</defs>
<g data-role="structure" filter="url(#{slug}-sketchy)">
  <!-- shapes only -->
</g>
<g>
  <!-- every <text> element -->
</g>
```

Text never goes inside the filtered group: displaced letters are hard to read. Prefix the id with the diagram slug so two figures on one page do not collide.

## Settings

| Attribute | Default | Range | Higher value gives |
|---|---|---|---|
| `scale` | 1.5 | 1 to 6 | A larger wobble; 4 and above looks like a cartoon |
| `baseFrequency` | 0.02 | 0.01 to 0.04 | A shorter, more jittery wave |
| `numOctaves` | 2 | 1 to 3 | Finer noise on top of the wave |
| `seed` | 4 | any integer | A different pattern, not a stronger one |
