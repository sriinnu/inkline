# Dependency graph

**Best for:** a dependency graph of packages, modules or tasks that is not a tree, because something has more than one parent or there is a cycle. Suits shared libraries, services that several others depend on, and cycles.

**Not this type:**

- Every node has one parent: `type-tree.md`.
- Runtime calls between services: `type-architecture.md`.
- Order in time: `type-gantt.md`.

## Layout

Nodes sit in ranks 120 apart, rank 0 at the top. A node depends only on nodes in lower ranks. Each is 160 by 56, radius 6, with the name at 12px and a sublabel such as `v3.23 · npm`. A badge at top right, such as `4 IN`, counts what depends on it.

| Node | Treatment |
|---|---|
| Your own code | white, `{ink}` stroke |
| Third party | `{ink @ 0.03}` fill, `{ink @ 0.30}` stroke |
| Leaf, depends on nothing | `{ink @ 0.05}` fill, `{muted}` stroke |

A cycle breaks the ranking, so draw it as the exception it is: one dashed `5,4` accent edge routed around the outside, labelled `CYCLE`, using `arrow-accent`. The edge and its label are the only accent.

Edges turn at right angles. Where two cross, one hops (`type-architecture.md § Crossing arrows`).

## Budget

9 nodes, 14 edges, 4 ranks, 1 cycle. Fold the rest into a node such as `+6 leaves`.

## Anti-patterns

- A full lockfile.
- Arrows in mixed senses. State once which way "depends on" points.
- A second cycle squeezed in. Give it its own figure.

## Examples

- `assets/example-dependency.html`: minimal light
- `assets/example-dependency-dark.html`: minimal dark
- `assets/example-dependency-full.html`: full editorial
