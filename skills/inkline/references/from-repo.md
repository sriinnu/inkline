# Diagram a repository

Routed from `/inkline:from-repo` (and the Pi / ribhu equivalents). Turns a codebase into a small, honest
diagram set: an overview plus the detail views the code actually supports. Every claim on a diagram is
traceable to a file, or marked as not.

## 0. Inputs

- `$1` / `{args}`: repository path (default: the current working directory) and an optional focus,
  e.g. *"PLC to frontend"*, *"auth"*, *"deployment"*.
- Flags: `--out=<dir>` (default `<repo>/docs/diagrams/inkline/`), `--theme=light|dark|auto` (default `auto`),
  `--max=<n>` diagrams (default 3), `--audience=engineer|mixed|executive` (default `engineer`).

## 1. Map before drawing

Read the repo the way a new engineer would, cheapest signals first. Stop as soon as the focus is covered.

1. `README*`, `docs/` architecture pages, ADRs: claimed structure.
2. Manifests: `package.json`, `pyproject.toml`, `go.mod`, `Cargo.toml`, `*.csproj`: languages, frameworks.
3. Runtime wiring: `Dockerfile*`, `docker-compose*`, Helm/K8s manifests, CI files: what runs, and where. Run `scripts/infra_extract.py <repo>` (see [`import-infra.md`](import-infra.md)) for Compose, K8s, Terraform, and CloudFormation wiring, and carry its `verified` / `inferred` evidence marks into the diagram.
4. Entry points and boundaries: routers/controllers, message consumers/producers (MQTT topics, Kafka/NATS
   subjects), DB models and migrations, client HTTP calls. Run `scripts/schema_extract.py <repo>` (see [`import-schema.md`](import-schema.md)) for SQL DDL, Prisma, and dbt lineage.
5. Config names only: env var **names** from config loaders. Never open `.env`, key files or secrets.

Delegate the sweep to a read-only search agent when the host offers one. Ask it for paths and line numbers.

For each component and connection, record its evidence level:

| Mark | Meaning | Diagram treatment |
|---|---|---|
| **Verified** | seen in code, with file:line | normal node / solid arrow |
| **Documented** | only in docs or comments | `external` kind or dashed, and the zone label says so (e.g. `EXTERNAL · NOT IN REPO`) |
| **Inferred** | reasoned from names or config | `optional` kind, named in the notes |

Never draw an inferred hop as if it were verified. If the focus crosses something outside the repo
(a PLC, a gateway, a SaaS), draw it as external and say which repo or system would confirm it.

## 2. Propose the set

Pick at most `--max` diagrams. Start from one **overview**, then add detail views where behavior matters:

| The code shows… | Diagram | Pick with |
|---|---|---|
| How the parts connect | Architecture (zoned by host or tier) | `pick_type.py "architecture"` |
| Messages over time between 3–5 actors | Sequence (one per flow) | `pick_type.py "sequence"` |
| Where things run | Deployment | `pick_type.py "deployment"` |
| A pipeline with stages and owners | Data flow | `pick_type.py "data flow"` |
| Status fields with transitions | State machine | `pick_type.py "state machine"` |
| Tables and keys | DB schema or ER | `pick_type.py "database schema"` |

Then run `pick_type.py` with the user's focus to confirm the type and get the files to load.

State the plan in one message (diagram list, type, size, what each leaves out) and let the user redirect
before drawing. SKILL.md §3 *Confirm before drawing* applies.

## 3. Draw with the helper

Use `scripts/inkline_draw.py` rather than hand-placing SVG. It layers elements correctly, rejects diagonals,
places labels with the 8px gap, and its `check()` catches label/node overlaps (SKILL.md §6):

```python
import sys; sys.path.insert(0, "<skill-dir>/scripts")
from inkline_draw import Diagram
d = Diagram("01-architecture", 1280, 640, title, desc, theme="auto")
d.zone(...); d.arrow([...], label="..."); d.node(...); d.legend([...])
d.save(out_dir / "01-architecture.html", eyebrow="<Repo> · Architecture", h1=title, notes=[...])
```

Number the files (`01-architecture.html`, `02-<flow>-sequence.html`, …) so they read as a set.

## 4. Notes under every diagram

Each page carries 2–4 notes (the `notes=` list):

1. **Verified in code:** the key hops, with the paths a reader would open.
2. **Documented only / inferred:** what the diagram shows but the code doesn't prove.
3. **Left out to stay readable:** what the 9-node budget cut, and where it lives.
4. **Worth checking** (optional): real defects found while mapping, such as a format mismatch between
   producer and consumer, or an at-most-once ack. Report facts with file:line, never guesses.

## 5. Verify and report

From the skill directory, run `scripts/self_check.py <file>` on every output. From a repository checkout of
Inkline, also run `scripts/verify-geometry.py` and `scripts/lint-skin.py`. Then report: the files written,
one line per diagram, the evidence gaps, and the "worth checking" findings.
