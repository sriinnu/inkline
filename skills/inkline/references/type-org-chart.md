# Org chart

**Best for:** who owns what and who to ask: a team, or a set of agents with their handles, queues and approval rules. Suits team structure, roles, escalation and ownership.

**Not this type:**

- Files, categories or any other hierarchy: `type-tree.md`.
- Steps that pass between roles: `type-swimlane.md`.
- Services that call each other: `type-architecture.md`.

## Layout

The root sits top centre and tiers run down. Lines are a vertical drop, a horizontal bus and a drop to each report, all at right angles. With more than eight specialists, group them into pods.

Each node has three lines: the name, how to reach it (handle or queue), and a scope of two to four words. Dashed lines and borders mean planned, vacant or not yet live. Put approval rules in a callout or footer, not on every line.

| Node | Treatment |
|---|---|
| Front door, where requests enter | `{accent-tint}` fill, accent stroke |
| Pod | white, `{ink}` stroke |
| Agent | store or external treatment from `style-guide.md` |
| Gap | dashed |
| Approval gate | security treatment |

## Budget

12 nodes, depth 4, 5 direct reports, 1 accent element, 2 side callouts.

## Anti-patterns

- Names with no scope. The reader still cannot route a request.
- Dotted lines for "works closely with". Leave them out.
- Seniority shown by box size.

## Examples

- `assets/example-org-chart.html`: minimal light, a lifeboat station with one front door
- `assets/example-org-chart-dark.html`: minimal dark
- `assets/example-org-chart-full.html`: full editorial
