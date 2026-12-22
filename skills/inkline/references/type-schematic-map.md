# Schematic map

**Best for:** places and the routes between them when the region matters and the distance does not. Regions are simple straight-sided shapes, sites are dots and routes are thick lines at 0, 45 or 90 degrees, like a metro map. Use it for data residency, cloud regions, supply routes and network backbones.

**Not this type:**

- Which service runs on which machine → **Deployment** (`type-deployment.md`).
- Rooms or buildings in their real positions → **Axonometric plan** (`type-axonometric-plan.md`).
- Boundaries inside boundaries with no routes → **Nested** (`type-nested.md`).
- Values by country, coloured on a real map. Use a mapping tool; Inkline has no geodata.

## Layout conventions

- **Regions** keep their rough compass order (west on the left). Their size carries no meaning.
- **Sites** are open circles inside their region with the name beside them.
- **Routes** use 0, 45 and 90 degrees only and end on sites. Parallel routes stay 12px or more apart. This is the one type where 45 degree lines are allowed.
- **Line style says what the route carries;** the legend names each one.
- Print `positions are schematic, distances are not to scale` on the figure.
- The accent marks one route or one region rule.

### Machine-readable data contract

- `<g data-schematic-map>` wraps the marks. Regions carry `data-region data-points`.
- Sites: `<circle data-site data-in="<region>">`.
- Routes: `<path data-route data-carries data-ends="a b" data-points>`. Use `data-carries="personal"` for data that may not leave its region.

## Anti-patterns

- Traced country outlines. They add borders to argue about and no information.
- Curved arcs over a world map. They show distance, which this figure does not claim.
- A route that stops at a region instead of a site.

## Honesty rules

- A route for data that must stay in a region never leaves the shape.
- A region is a legal or operational area. Name which one (`European Union`, not `Europe`) when the rule depends on it.
- Budget: 6 regions, 12 sites, 8 routes.
- `scripts/verify-type-contracts.py` checks that sites sit in their regions, routes end on sites at allowed angles, and personal data stays inside, plus the budget. It does not read names or prose, so look at the picture for those.

## Examples

- `assets/example-schematic-map.html`: minimal light
- `assets/example-schematic-map-dark.html`: minimal dark
- `assets/example-schematic-map-full.html`: full editorial with cards
