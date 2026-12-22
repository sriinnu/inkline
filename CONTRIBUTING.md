# Contributing

Thanks for helping. Bug reports, new examples and fixes to existing types are all welcome. For a new diagram type, open an issue first: a type is admitted only when it brings a layout grammar no existing type provides ([ADR 0002](docs/adr/0002-semantic-patterns-do-not-expand-the-taxonomy.md), [ADR 0007](docs/adr/0007-new-layout-grammars.md)).

## Checks

One command runs every check. CI runs the same command on every pull request and every push to `main`.

```bash
python scripts/run-all.py            # every verify, test and lint script
python scripts/run-all.py -k sankey  # only checks whose name contains "sankey"
python scripts/run-all.py --list     # what would run, with arguments
claude plugin validate .
```

Checks that need Playwright are skipped, and reported as skipped, when it is not installed. A new check script that needs arguments must be added to `ARGS` in `run-all.py`, or the runner fails it.

Routing accuracy is measured on frozen request sets in `scripts/fixtures/`. `pick-type-blind2.json` and `pick-type-blind3.json` are the honest scores: never tune keywords on them.

## Rules

- **Edit the catalog, then rebuild.** Change keywords in `skills/inkline/references/catalog.json`, then run `python scripts/build-catalog.py`. The generated `catalog.md` must stay in sync.
- **SKILL.md stays under 40,000 bytes.** It is a router; move detail into `references/`. Never cut the frontmatter description, because it decides when the skill loads ([ADR 0004](docs/adr/0004-skill-md-byte-cap-and-trigger-rich-description.md)).
- **Motion goes through one controller.** A diagram may carry only the script in `skills/inkline/assets/template-motion.html`, copied verbatim ([ADR 0001](docs/adr/0001-static-by-default-single-pinned-controller.md)).
- **A new visual type ships the full set** from SKILL.md §10: a `type-<name>.md` reference, light, dark and full examples, a catalog entry, a line in `GROUPS` of `scripts/build-gallery.py`, and its verifier with tests. Copy an existing type as a starting point.
- **Versions are bumped on main after merge,** never in the pull request ([ADR 0009](docs/adr/0009-versions-are-bumped-on-main-after-merge.md)). Add your change under `## [Unreleased]` in `CHANGELOG.md`.

## Pull requests

Work on a branch and open a pull request against `main`. `main` requires signed commits and blocks force pushes. Keep a pull request to one change, and say in the description which checks you ran.

Security problems go through [SECURITY.md](SECURITY.md), not a public issue. Everyone taking part follows the [code of conduct](CODE_OF_CONDUCT.md).
