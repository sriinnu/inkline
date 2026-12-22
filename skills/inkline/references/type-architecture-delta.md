# Architecture delta

**Best for:** reviewing a change to a system: a migration, a split service, a proposed design against the current one. Three panels read left to right, Before, Changes, After. Suits a redesign, a service extraction or a change of topology.

**Not this type:**

- One state of a system: `type-architecture.md`.
- Changes to tables and columns: `type-db-schema.md`.
- Work planned over time: `type-gantt.md`.

## Method

1. Give every component and relationship a stable ID. The same thing keeps its ID on both sides.
2. Keep a survivor in the same grid position. Move it only if the move is part of the change.
3. Give each object a status and a signature.
4. List every change in the ledger between the panels.

`skills/inkline/scripts/diagram_diff.py` compares two diagrams and names `architecture-delta` as a candidate when it fits.

## Statuses

| Status | Applies to | Rule |
|---|---|---|
| `unchanged` | both | in both snapshots, same signature, position and ends |
| `added` | both | only in After |
| `removed` | both | only in Before |
| `changed` | both | signature differs. A size change needs it |
| `moved` | component | position differs |
| `rewired` | relationship | `data-from` or `data-to` differs |

`added`, `removed` and `unchanged` stand alone. `changed moved` and `changed rewired` may combine. Show each status with a glyph or word as well as line style, so it survives greyscale. The examples mark `=`, `~`, `+`, `−`, `↔` and `⇢` in badges.

## Contract

```svg
<svg data-diagram="architecture-delta" viewBox="0 0 1200 680">
  <g data-snapshot="before" data-grid="336 480 4" transform="translate({x} {y})">
    <path data-kind="relationship" data-object-id="orders-db" data-status="rewired"
          data-signature="sql" data-from="orders" data-to="ledger" d="M 112,64 H 160"/>
    <g data-kind="component" data-object-id="orders" data-status="unchanged" data-signature="service">
      <rect data-role="bounds" x="16" y="40" width="96" height="48"/>
    </g>
  </g>
  <g data-snapshot="after" data-grid="336 480 4" transform="translate({x} {y})">...</g>
  <text data-change="REWIRED" data-target="orders-db">REWIRED orders to ledger v2</text>
</svg>
```

- The two snapshots are direct children of the `svg`, side by side on one baseline, with the same `data-grid` (`width height pitch`, each size a multiple of the pitch).
- IDs match `[A-Za-z][A-Za-z0-9_.:-]*`.
- A component has one direct `rect data-role="bounds"`, on the grid and inside it.
- A relationship path starts with one absolute `M`, then uses only `L H V Q C`. Both ends lie within 2px of the named components' edges.
- A ledger entry sits outside the snapshots. `data-change` is `ADDED`, `REMOVED`, `CHANGED`, `MOVED` or `REWIRED`, and its text starts with that word.
- The ledger matches the statuses exactly: nothing missing, nothing extra.
- The only `transform` allowed is each snapshot's `translate`. No nested `svg`, `use`, `foreignObject` or animation, and no CSS that moves or resizes marks.
- No object or ledger entry is hidden or sits inside `defs`, `marker` or another container that does not render.

On narrow screens the figure scrolls sideways and says so.

## Budget

8 components, 10 relationships and 8 ledger entries. At least one component in each snapshot, one relationship and one ledger entry.

## Verify

```bash
python3 scripts/verify-architecture-delta.py --all
python3 scripts/test-verify-architecture-delta.py
```

## Anti-patterns

- Rearranging the After panel to look tidier. Every move reads as a change.
- A ledger that says "refactored". Name the object and what happened to it.
- Showing only After with new things highlighted. Removals vanish.

## Examples

- `assets/example-architecture-delta.html`: minimal light
- `assets/example-architecture-delta-dark.html`: minimal dark
- `assets/example-architecture-delta-full.html`: full editorial
