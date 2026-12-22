# Service blueprint

**Best for:** showing what a customer sees and what has to happen out of sight for it to work: buying a pair of glasses, a support ticket, a hotel check-in. Suits frontstage and backstage work, queues, retries and shared services behind the line of visibility.

**Not this type:**

- How the customer feels along the way: `type-journey.md`.
- Handoffs between teams with no line of visibility: `type-swimlane.md`.
- Value-adding time against waiting: `type-value-stream.md`.

## Layout

The canvas is `viewBox="0 0 1280 720"`. Four to six stages run across. The examples use five columns 208 wide with 16px gutters, so `column_x = 96 + i * 224`. Row labels are 8px mono capitals, right aligned at x = 88 and written horizontally.

| Row, top to bottom | Height | Required |
|---|---|---|
| Evidence | 48 | no |
| Customer actions | 64 | yes |
| *line of interaction* | 1px rule | |
| Frontstage | 64 | yes |
| *line of visibility* | 2px, `{ink @ 0.55}` | |
| Backstage | 64 | yes |
| *line of internal interaction* | 1px rule | |
| Support processes | 48 | no |

The line of visibility is the point of the figure. Keep it at 3:1 contrast or better against the paper. Ink at 0.45 fails.

## Cells

One line at 12px, with an optional second line in mono such as `1 pair in 12 · 2 days`. A required cell where nothing happens says `—` or `Not applicable`, in both `data-name` and the text. Customer and frontstage cells are filled white with an ink stroke. Backstage and support cells take a light ink tint. At most one cell is focal, in accent. There are no arrows: the columns already give the order.

## Contract

```svg
<rect data-stage="{n}" x="{column_x}" .../>                        <!-- stage header -->
<rect data-blueprint-layer="backstage" data-stage="{n}" data-name="{node-name}" x="{column_x}" .../>
<line data-role="interaction" .../>
<line data-role="visibility" .../>
<line data-role="internal-interaction" .../>
```

`data-blueprint-layer` is `evidence`, `customer`, `frontstage`, `backstage` or `support`. A cell shares its header's `x`. The focal cell has `data-focal="true"`. Do not move marks with `transform` or CSS geometry.

The legend has three keys, in this order: visibility line, backstage, focal.

`scripts/verify-service-blueprint.py` checks all of this, and `scripts/test-verify-service-blueprint.py` tests the checker.

## Anti-patterns

- A backstage row that repeats the frontstage in other words.
- Empty cells left blank. The reader cannot tell "nothing" from "forgot".
- Seven or more stages. Split the service.

## Examples

- `assets/example-service-blueprint.html`: minimal light, buying new glasses, where one lens in twelve breaks out of sight
- `assets/example-service-blueprint-dark.html`: minimal dark
- `assets/example-service-blueprint-full.html`: full editorial
