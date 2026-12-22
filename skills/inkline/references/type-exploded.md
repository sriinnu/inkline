# Exploded axonometric

**Best for:** showing what a thing is made of and in what order it stacks: an app's layers, a phone, a product in its box, a keyboard. Each part lifts straight up from where it sits, so the reader can put it back in their head. Suits a teardown, an assembly or a look inside a device.

**Not this type:**

- Flat layers where only the order matters: `type-layers.md`.
- A floor plan or a site: `type-axonometric-plan.md`.
- Containment with no physical stacking: `type-nested.md`.
- Parts that call each other: `type-architecture.md`.

## Projection

Every point goes through one function, a 2:1 dimetric view (26.565 degrees):

```python
def iso(x, y, z, ox, oy):
    return (ox + x - y, oy + (x + y) / 2 - z)
```

A part is a footprint rectangle with corner radius `r`, a base `z` and a thickness. A rounded corner projects to a quarter ellipse with `rx = r * sqrt(2)` and `ry = r / sqrt(2)`. `r = 0` is a plain box. `r = w/2 = d/2` is a cylinder.

Draw with `path` and `polygon` only: no CSS 3D, canvas, WebGL or `transform` on parts. Text or detail lying on a face may use one of three matrices:

| Face | `matrix(...)` |
|---|---|
| Top | `1,0.5,-1,0.5,tx,ty` |
| Left | `1,0.5,0,-1,tx,ty` |
| Right | `-1,0.5,0,-1,tx,ty` |

`scripts/build-exploded-examples.py` computes all of this. Change the builder, not the generated files.

## Stacking

- Two to five parts, bottom to top. The bottom part sits at `z = 0`.
- Parts that sit side by side share a level and lift together.
- All gaps are equal. `gap = max(k × tallest top face, 3 × thickest solid part)`, rounded up to a multiple of 4. The top face height is `(w + d) / 2`. A container does not count as solid. `k` is 0.5 at least, and 0.75 when a part would hide the focal one.
- If a leader crosses a part or two labels come within 36px, raise the gap in steps of 4.
- Paint from the bottom up, then by smaller `x + y`. A container is split: back half before its contents, front walls after.
- Detail on a top face stops at two levels and stays at least 4 units inside the edge.

## Canvas and labels

The canvas is 1000 wide with a 240px label column on the right and a 40px top margin. Each part gets a name (`{node-name}` at 16px) over a short sublabel (`{sublabel}` at 10px). The leader is a horizontal 0.8px line in `{ink @ 0.40}`, from 6px right of a 2px dot on the part's rightmost point to 12px short of the column.

One part is focal. Its dot, leader and sublabel take the accent. Its name stays `{ink}`.

### Faces and lines

Light comes from the top left. These values come from `SKINS` in `scripts/axonometry.py`:

| Element | Light | Dark |
|---|---|---|
| Base under the faces | `#ffffff` | `#263646` |
| Top face | none | ink@0.10 |
| Left face | ink@0.07 | none |
| Right face | ink@0.15 | paper@0.45 |
| Focal top / left / right | accent 0.10 / 0.20 / 0.32 | accent 0.18 / none / paper@0.45 |

Silhouettes are `{ink}` at 1.2. Inner edges are ink at 0.55 (0.45 on dark), width 0.8. Surface detail is 0.55 at 0.6 to 0.8. Trace lines, which drop from the outer corners to show the axis of the explode, are ink at 0.30, width 0.8, dashed `4,3`. No shadows.

A grid of repeated pieces such as keycaps is one part. Its silhouette is the enclosing box with no fill.

## Metadata

`scripts/verify-exploded.py` reprojects every part from these attributes:

```svg
<g data-exploded data-origin="{ox} {oy}" data-gap="{gap}">
  <g data-part="{id}" data-name="{node-name}" data-rect="{x0} {y0} {x1} {y1} {r}"
     data-z="{z}" data-t="{thickness}" data-level="{n}">
    <path data-role="silhouette" d="..."/>
  </g>
  <g data-role="label">
    <line data-role="leader"/>
    <text data-role="name">{node-name}</text>
  </g>
  <line data-role="trace"/>
</g>
```

- A container adds `data-kind="housing"`. The focal part adds `data-focal`.
- The silhouette is the first `path` with that role. It uses absolute `M`, `L`, `A` and `Z` only, with finite numbers.
- The label's `name` text, `tspan`s included, equals the part's `data-name`.

## Motion

Animated versions use `assets/template-motion.html` in reveal mode (`animation.md`). The drawing closes up, then parts lift in turn.

- Each moving part has `data-motion-item`, `data-step`, `data-closed-z` and only `style="--lift:Npx"`, where the lift is exploded z minus closed z.
- The top level moves first. The bottom part's label and the trace lines arrive in the last step. A label hides at once and fades back after its part.
- With no JavaScript, reduced motion, print, `?motion=static` or export, the figure shows exploded.
- The lift may exceed the 24px motion limit. No other type may (ADR 0013).

## Anti-patterns

- Parts that drift sideways as they lift.
- Uneven gaps used for emphasis. Use the accent.
- More than five parts, or labels of more than two words.
- A part no real object has, added to fill a level.

## Examples

Each name has a `-dark` and `-full` variant.

- `assets/example-exploded.html`: a desk lamp head
- `assets/example-exploded-espresso.html`, `example-exploded-bike-hub.html`, `example-exploded-water-filter.html`, `example-exploded-on-device.html`
- The same four with `-animated`, such as `assets/example-exploded-espresso-animated.html`
