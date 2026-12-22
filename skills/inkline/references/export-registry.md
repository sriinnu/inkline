# Block registry export (`--registry`)

A Traceable block decomposition drawing ([`semantic-patterns.md` § 8](semantic-patterns.md)) keeps each block's record in `data-block-*` attributes. This writes those records to JSON. It runs only when the user asks: `/inkline:export-diagram <html-file> --registry`, or a request for the block list, IDs or traceability data as data. It combines freely with `--svg-only`, `--png-only` and `--output`; `--scale` does not affect it. Picture export is separate ([`export.md`](export.md)).

## Output

`<basename>.registry.json` next to the source, or the path given with `--output`.

```json
{
  "source": "example-tree-block-decomposition.html",
  "blocks": [
    {"id": "GDN-001", "name": "Plant Waterer",
     "output": "damp soil, all week",
     "constraint": "Never pours for more than 90 seconds a day",
     "impl": "firmware/"},
    {"id": "GDN-001-01", "parent": "GDN-001", "name": "Soil Probe",
     "input": "wet or dry soil",
     "output": "moisture, %",
     "constraint": "One reading every ten minutes",
     "assumption": "One probe speaks for the whole tray",
     "impl": "firmware/probe/"}
  ]
}
```

| Key | Attribute | Present |
|---|---|---|
| `source` | the file's basename | always |
| `id` | `data-block-id` | always |
| `name` | `data-block-name` | always |
| `parent` | `data-block-parent` | only on non-root blocks |
| `input`, `output`, `constraint`, `assumption`, `impl` | `data-block-` plus the key | only when set |

Leave an absent key out. Never write `null` or `""`. Add no other keys and no timestamp, so the same source always gives the same file and diffs stay clean.

## Rules

- Read every element with `data-block-id`, in **document order**. Do not sort by parent. Skip other nodes.
- Copy values as written; trim only surrounding whitespace.
- The JSON holds only what the attributes say. Never fill gaps from labels, position or judgement.
- Do not validate. Duplicate IDs, missing parents and parent cycles are exported as they are; `scripts/verify-block-registry.py` catches them as a separate step.
- No `data-block-id` anywhere: refuse and say the diagram does not use the pattern. Do not write an empty list.
- `assets/index.html`: refuse and ask which diagram.
- Never change the source HTML.
