# ER (entity relationship)

**Best for:** a domain's data model: the entities it keeps, and the cardinality of each relationship between them. Suits a conceptual or logical data model and API resources.

**Not this type:**

- Column types, indexes and delete rules: `type-db-schema.md`.
- Behaviour and inheritance: `type-uml-class.md`.

## Entity

A box with an `ENTITY` tag (`JOIN` for a link table) and a name. Below, one field per line in 9px mono, `#` before a primary key and `→` before a foreign key. Keep the fields that identify and connect, and drop the rest.

## Relationships

A line between entities with a cardinality at each end: `1`, `N`, `0..1` or `1..*`, 10 to 12px from the box on a `{paper}` mask. A verb such as `WRITES` may sit at the middle. Turns are at right angles.

Accent the aggregate root, the entity the others hang from.

## Budget

8 entities.

## Anti-patterns

- A many-to-many with no join entity when the link has its own fields.
- Cardinality on one end only.
- Every column listed.

## Examples

- `assets/example-er.html`: minimal light, a choir's music, copies and loans
- `assets/example-er-dark.html`: minimal dark
- `assets/example-er-full.html`: full editorial
