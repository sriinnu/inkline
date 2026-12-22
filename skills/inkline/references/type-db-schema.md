# Database schema

**Best for:** a real database schema: tables, column types, primary and foreign keys, constraints, indexes, and what a migration or a delete does to them. Suits a review of SQL DDL and the physical tables.

**Not this type:**

- Concepts and cardinality with no types: `type-er.md`.
- Classes and methods: `type-uml-class.md`.
- How data moves between stores: `type-data-flow.md`.

## Table box

The head shows `schema.table` at 12px semibold with a `TABLE` tag. Each column is a 24px row: name 12px from the left, type 9px `{muted}` 12px from the right, and chips `PK`, `FK`, `UQ`, `NN`. Alternate rows are tinted `{ink @ 0.02}`. Cut a long table with `+ N more columns`, keeping every key. An `INDEXES` compartment lists index names in 9px.

A schema is a dashed `4,4` group with an eyebrow label, such as `BILLING`.

## Foreign keys

A key runs from the middle of the referencing column's row to the middle of the referenced row, at right angles. Label it with the delete rule: `ON DELETE CASCADE`, `RESTRICT` or `SET NULL`, on a `{paper}` mask 6 to 10px from the line. These labels are SQL, so they may exceed 14 characters. Two keys reaching one row enter 8px above and below its middle. Where lines cross, one hops (`type-architecture.md § Crossing arrows`).

Accent only the most destructive cascade: that edge, its label and the head of the table it deletes into. If no key destroys data, use no accent.

Take rules and types from the actual migrations or catalogue. Do not guess a delete rule.

## Budget

5 tables, 8 rows shown per table, 6 foreign keys.

## Anti-patterns

- Keys drawn box to box, so the reader cannot tell which column.
- Sample data or connection strings in the figure.
- An index list longer than the column list.

## Examples

- `assets/example-db-schema.html`: minimal light, what goes when a swimming club member leaves
- `assets/example-db-schema-dark.html`: minimal dark
- `assets/example-db-schema-full.html`: full editorial
