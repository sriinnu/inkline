# Deployment

**Best for:** where each built artifact runs in one environment: zones, hosts, replicas, ports and versions. Suits pods, virtual machines, hosts and network placement.

**Not this type:**

- Logical parts regardless of where they run: `type-architecture.md`.
- Physical network or place layout: `type-schematic-map.md`.
- Electrical supply: `type-single-line.md`.
- Containment only: `type-nested.md`.

## Parts

- **Zone.** A dashed `4,4` rectangle, radius 8, `{ink @ 0.02}` fill, `{ink @ 0.20}` stroke, with an eyebrow label at top left such as `PROD / EU-WEST-1`.
- **Node.** A radius 6 box tagged `POD`, `VM`, `MANAGED` or `CDN`. A replica badge such as `x3` sits at top right.
- **Artifact.** A 24 tall chip inside a node, `{ink @ 0.05}`, name at left in 12px and version at right in 9px. Stack them 8px apart.
- **Path.** A right-angle connector labelled `protocol:port`.

| Path | Style |
|---|---|
| Crosses a zone | `{link}` |
| Stays in a zone | `{muted}` |
| Replication | dashed `5,4` |

Accent the single point of failure or the new thing. The example marks the database and its `WAL STREAM`.

Paint zones, then arrows, then labels, then nodes. Draw one figure per environment.

## Budget

3 zones, 6 nodes, 8 paths, 9 artifacts.

## Anti-patterns

- Staging and production in one picture.
- Versions left off, or filled in from memory.
- Secrets, internal hostnames or addresses copied from config into a figure that will be shared.

## Examples

- `assets/example-deployment.html`: minimal light
- `assets/example-deployment-dark.html`: minimal dark
- `assets/example-deployment-full.html`: full editorial
