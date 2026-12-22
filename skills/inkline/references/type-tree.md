# Tree

**Best for:** a hierarchy where every node has one parent: a taxonomy, a folder layout, a breakdown of a goal. Suits a file tree, a decomposition or a decision hierarchy.

**Not this type:**

- People and ownership: `type-org-chart.md`.
- More than one parent, or cycles: `type-dependency.md`.
- Containment as area: `type-nested.md`. Sizes by quantity: `type-treemap.md`.

## Layout

The root goes at the top or the left. Nodes are radius 6, 120 to 180 wide and 40 to 52 tall (160 by 48 in the example), with a 12px name and an optional 9px sublabel. A parent joins its children with a drop, a shared bar and a drop to each, as 1px `{muted}` paths drawn before the nodes. Round the corners as the connector rules ask. Centre each parent over its children.

Accent one node: the root or the leaf that matters.

## Budget

Depth 4, 5 children per node, 9 nodes. Collapse the rest into `+ N more`.

## Mind map requests

Draw it as a tree: root at the left, one branch per topic, children to the right. No radial layout or curved branches. Say in one line that you drew it as a tree.

For a breakdown whose leaves must trace back to requirements, see `semantic-patterns.md § Traceable block decomposition`.

## Anti-patterns

- The same node under two parents.
- Levels that mix kinds of thing, such as teams beside tasks.
- A tree with one child at every level. That is a list.

## Examples

- `assets/example-tree.html`: minimal light
- `assets/example-tree-dark.html`: minimal dark
- `assets/example-tree-full.html`: full editorial
