# UML class

**Best for:** the static structure of a few classes or interfaces: what inherits from what, what owns what, and which methods matter. Suits an object model: inheritance, composition, cardinality and typed operations.

**Not this type:**

- Tables, keys and indexes: `type-db-schema.md`.
- Entities and cardinality without behaviour: `type-er.md`.
- Calls between objects over time: `type-sequence.md`.
- The life of one object: `type-state.md`.
- Running services: `type-architecture.md`. Where they run: `type-deployment.md`.
- Activities and decisions: `type-flowchart.md` or `type-swimlane.md`.

## Class box

Radius 6, up to three compartments:

1. Name, 12px semibold, centred. An interface has `«interface»` in 8px above it. An abstract name is italic.
2. Attributes, 9px mono, left aligned.
3. Operations, same style.

Mark visibility with `+`, `-` and `#`. Leave out an empty compartment. Show only the members the reader needs, five at most per compartment, then a `…` line.

## Relationships

| Relationship | Line | End |
|---|---|---|
| Inheritance | solid | hollow triangle at the parent |
| Realisation | dashed `5,4` | hollow triangle at the interface |
| Composition | solid | filled diamond at the owner |
| Aggregation | solid | hollow diamond at the owner |
| Association | solid | open arrow if one way. Multiplicity at both ends |
| Dependency | dashed `4,3` | open arrow |

The triangle is `{paper}` filled with an ink stroke. Markers: `uml-triangle`, `uml-diamond-filled`, `uml-diamond-hollow`, `uml-open`. Multiplicity is 8px mono, 10 to 12px off the line. The legend shows all six line styles, so readers need not know UML.

Accent one focal class. Its `{accent-tint}` box and the inheritance or realisation lines coming into it count as one of the two accent elements.

## Budget

7 classes (4 or 5 reads best), 8 relationships, 5 members per compartment.

## Anti-patterns

- Every field and getter copied from the source.
- Composition used where the part outlives the whole.
- Inheritance lines that cross. Reorder the children.

## Examples

- `assets/example-uml-class.html`: minimal light
- `assets/example-uml-class-dark.html`: minimal dark
- `assets/example-uml-class-full.html`: full editorial
