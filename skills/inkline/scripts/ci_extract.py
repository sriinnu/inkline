#!/usr/bin/env python3
"""Extract a normalized intermediate representation (IR) from GitHub Actions workflows.

Trust boundary: this program parses bounded text. It never runs a workflow,
never evaluates a `${{ }}` expression, and never fetches a reusable workflow or
an action. Expressions are kept as inert text; every `secrets.*` reference in
them is redacted. Step scripts, `with:` inputs, and `env:` values are never
read out. Every name and label is untrusted data, emitted only as inert text.

Input: one workflow file, a `.github/workflows` folder, or a repository root
(its `.github/workflows/*.y*ml` are read). One diagram per workflow, so
`--diagram N|all` picks among them.

Each job is a node; each `needs` entry is a verified edge from the prerequisite
job to the job that waits for it. A job that calls a reusable workflow gets a
`calls` edge to a document node for that workflow (never followed). Triggers,
the matrix shape, the runner, the environment, and the actions used are kept as
fields.

Usage:
    python3 ci_extract.py <file-or-dir> [--diagram N|all] [--json] [--max-rows N] [--out PATH]

Exit codes: 0 success, 2 unreadable, unsupported, malformed, or over limits.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import import_ir as ir  # noqa: E402  (sibling module; -I drops the script dir)

SUPPORTED = "GitHub Actions workflows (.github/workflows/*.yml)"
MAX_JOBS = 500
EXPRESSION = re.compile(r"\$\{\{.*?\}\}", re.S)
SECRET_REF = re.compile(r"secrets\s*(?:\.\s*[A-Za-z0-9_\-]+|\[\s*['\"][^'\"]*['\"]\s*\])", re.I)
METHOD_EVENTS = ("push", "pull_request", "pull_request_target")


def _redact(diagram: ir.Diagram, value: Any, limit: int = ir.ix.MAX_LABEL, expression: bool = False) -> str:
    """Inert single-line text with every secrets.* reference inside an expression masked.

    `expression=True` is for `if:`, which GitHub reads as an expression even without `${{ }}`.
    """
    text = value if isinstance(value, str) else ir.clean(value)

    def mask(match: re.Match[str]) -> str:
        inner, count = SECRET_REF.subn("secrets.***", match.group(0))
        diagram.discarded["secret_values_withheld"] += count
        return inner

    if expression:
        return ir.clean(mask(re.match(r".*", text, re.S)), limit)
    return ir.clean(EXPRESSION.sub(mask, text), limit)


def _triggers(on: Any) -> list[str]:
    if isinstance(on, str):
        return [ir.clean(on, 40)]
    if isinstance(on, list):
        return [ir.clean(item, 40) for item in on if isinstance(item, str)][:20]
    triggers: list[str] = []
    for event, spec in list(ir.d(on).items())[:20]:
        name = ir.clean(event, 40)
        detail = ""
        if event == "schedule":
            crons = [ir.clean(ir.d(entry).get("cron"), 40) for entry in ir.l(spec)]
            detail = ", ".join(c for c in crons if c)
        elif event in METHOD_EVENTS:
            branches = ir.l(ir.d(spec).get("branches")) or ir.l(ir.d(spec).get("tags"))
            detail = ", ".join(ir.clean(b, 40) for b in branches[:4] if isinstance(b, str))
        elif isinstance(spec, dict) and isinstance(spec.get("types"), list):
            detail = ", ".join(ir.clean(t, 30) for t in spec["types"][:4])
        triggers.append(f"{name} ({detail})" if detail else name)
    return triggers


def _matrix(diagram: ir.Diagram, strategy: Any, job_label: str) -> str:
    matrix = ir.d(strategy).get("matrix")
    if isinstance(matrix, str):
        diagram.notes.append(f"job {job_label}: matrix comes from an expression, not expanded")
        return "dynamic"
    if not isinstance(matrix, dict):
        return ""
    parts: list[str] = []
    combos = 1
    for key, values in matrix.items():
        if key in ("include", "exclude"):
            continue
        if isinstance(values, list):
            parts.append(f"{ir.clean(key, 30)}×{len(values)}")
            combos *= max(len(values), 1)
        else:
            parts.append(f"{ir.clean(key, 30)}×?")
            diagram.notes.append(f"job {job_label}: matrix axis {ir.clean(key, 30)} comes from an expression")
    extra = [f"{key} {len(ir.l(matrix.get(key)))}" for key in ("include", "exclude") if ir.l(matrix.get(key))]
    shape = " · ".join(parts)
    if parts:
        shape += f" ({combos} combinations)"
    if extra:
        shape += " + " + ", ".join(extra)
    return shape.strip(" +")


def _workflow_node(uses: str) -> tuple[str, str]:
    path, _, ref = uses.partition("@")
    label = path.rsplit("/", 1)[-1] or path
    return f"workflow:{uses}", f"{label}@{ref}" if ref else label


def build(doc: dict, rel: str, index: int, local: set[str]) -> ir.Diagram:
    diagram = ir.Diagram(index=index, kind="github-actions", direction="LR")
    diagram.discarded = {"secret_values_withheld": 0, "includes_not_followed": 0, "scripts_not_read": 0}
    jobs = doc.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        ir.fail(f"{rel}: no jobs mapping (not a GitHub Actions workflow)")
    if len(jobs) > MAX_JOBS:
        ir.fail(f"{rel}: more than {MAX_JOBS} jobs")
    diagram.meta["workflow"] = _redact(diagram, doc.get("name") or Path(rel).stem)
    diagram.meta["file"] = ir.clean(rel, 200)
    diagram.meta["triggers"] = [_redact(diagram, t) for t in _triggers(doc.get("on", doc.get(True)))]
    diagram.meta["edge_direction"] = "prerequisite → dependent (needs)"
    for scope in (doc.get("env"),):
        diagram.discarded["secret_values_withheld"] += len(ir.d(scope))

    ids = {str(key): ir.clean(key, 80) for key in jobs}
    for key, job in jobs.items():
        job_id = ids[str(key)]
        job = ir.d(job)
        label = _redact(diagram, job.get("name") or job_id)
        data: dict[str, Any] = {"evidence": "verified"}
        if job.get("runs-on") is not None:
            runner = job["runs-on"]
            if isinstance(runner, list):
                runner = ", ".join(str(r) for r in runner if isinstance(r, (str, int)))
            elif isinstance(runner, dict):
                runner = ", ".join(f"{k}={v}" for k, v in runner.items() if isinstance(v, (str, int)))
            data["runs_on"] = _redact(diagram, runner, 80)
        if job.get("if") is not None:
            data["if"] = _redact(diagram, job["if"], 100, expression=True)
        environment = job.get("environment")
        if isinstance(environment, dict):
            environment = environment.get("name")
        if environment:
            data["environment"] = _redact(diagram, environment, 60)
        matrix = _matrix(diagram, job.get("strategy"), job_id)
        if matrix:
            data["matrix"] = matrix
        services = list(ir.d(job.get("services")))
        if services:
            data["services"] = [ir.clean(s, 40) for s in services[:8]]
        steps = ir.l(job.get("steps"))
        if steps:
            data["steps"] = len(steps)
            actions: list[str] = []
            for step in steps:
                step = ir.d(step)
                if isinstance(step.get("uses"), str):
                    action = _redact(diagram, step["uses"], 80)
                    if action not in actions:
                        actions.append(action)
                if "run" in step:
                    diagram.discarded["scripts_not_read"] += 1
                diagram.discarded["secret_values_withheld"] += len(ir.d(step.get("env")))
            if actions:
                data["actions"] = actions[:8] + ([f"+{len(actions) - 8} more"] if len(actions) > 8 else [])
        diagram.discarded["secret_values_withheld"] += len(ir.d(job.get("env")))
        if job.get("secrets") == "inherit":
            data["secrets"] = "inherited (names not listed)"
        elif isinstance(job.get("secrets"), dict):
            data["secrets"] = f"{len(job['secrets'])} passed (values withheld)"
            diagram.discarded["secret_values_withheld"] += len(job["secrets"])
        diagram.add_node(job_id, label, "rect", None, False, data)

        uses = job.get("uses")
        if isinstance(uses, str):
            uses_text = _redact(diagram, uses, 160)
            node_id, node_label = _workflow_node(uses_text)
            local_path = uses_text[2:] if uses_text.startswith("./") else ""
            where = "in this repository" if local_path else "remote"
            if local_path and local_path in local:
                where += ", drawn as its own diagram"
            diagram.add_node(node_id, node_label, "document", None, False,
                             {"evidence": "verified", "reusable_workflow": uses_text, "where": where})
            diagram.link(job_id, node_id, "calls")
            diagram.discarded["includes_not_followed"] += 1
            if job.get("with"):
                diagram.notes.append(f"job {job_id}: {len(ir.d(job['with']))} reusable-workflow input(s) not shown")

    for key, job in jobs.items():
        job_id = ids[str(key)]
        needs = ir.d(job).get("needs")
        if needs is None:
            continue
        if isinstance(needs, str):
            needs = [needs]
        if not isinstance(needs, list):
            diagram.notes.append(f"job {job_id}: needs is not a job id or list")
            continue
        for need in needs:
            if not isinstance(need, str):
                continue
            if "${{" in need:
                diagram.notes.append(f"job {job_id}: needs comes from an expression, not evaluated")
                continue
            target = ids.get(need)
            if target is None:
                diagram.notes.append(f"job {job_id}: needs unknown job {ir.clean(need, 60)}")
                continue
            diagram.link(target, job_id, "needs")

    diagram.meta["type_candidates"] = ["dependency", "flowchart"]
    if any(n.shape == "document" for n in diagram.nodes):
        diagram.notes.append("reusable workflows are drawn as one node each; their jobs are not followed")
    ir.finalize(diagram)
    return diagram


def _is_yaml(path: Path) -> bool:
    return path.suffix.lower() in (".yml", ".yaml")


def _in_workflows_dir(path: Path) -> bool:
    return _is_yaml(path) and path.parent.name == "workflows" and path.parent.parent.name == ".github"


def collect(path: Path) -> list[ir.Diagram]:
    if not path.exists():
        ir.fail(f"{path}: no such file or directory")
    if path.is_file():
        files, direct = [path], True
        root = path.parent
    else:
        root = path
        files, _ = ir.walk(path, _in_workflows_dir)
        if not files:
            # A folder of workflows that is not under .github/ (a copy, or the folder itself).
            files = sorted(p for p in path.iterdir() if p.is_file() and not p.is_symlink() and _is_yaml(p))
            files = files[: ir.MAX_FILES + 1]
            if len(files) > ir.MAX_FILES:
                ir.fail(f"more than {ir.MAX_FILES} candidate files")
        direct = False
    if not files:
        ir.fail(f"no workflow files found (supported: {SUPPORTED})")
    total = 0
    parsed: list[tuple[str, dict]] = []
    skipped: list[str] = []
    for file in files:
        rel = file.name if direct else file.relative_to(root).as_posix()
        if ir.SECRET_FILE.search(file.name):
            ir.fail(f"{rel}: refusing to read a secret file")
        text = ir.read_bounded(file, rel)
        total += len(text)
        if total > ir.MAX_TOTAL_BYTES:
            ir.fail(f"input exceeds {ir.MAX_TOTAL_BYTES // (1024 * 1024)} MiB in total")
        try:
            docs = ir.parse_yaml_documents(text, rel)
        except ir.ExtractError:
            if direct:
                raise
            skipped.append(f"{rel} (not parseable)")
            continue
        doc = docs[0] if docs else None
        if not isinstance(doc, dict) or not isinstance(doc.get("jobs"), dict):
            if direct:
                ir.fail(f"{rel}: no jobs mapping (not a GitHub Actions workflow; supported: {SUPPORTED})")
            skipped.append(f"{rel} (no jobs)")
            continue
        parsed.append((rel, doc))
    if not parsed:
        ir.fail(f"no workflow files found (supported: {SUPPORTED}); skipped: {'; '.join(skipped[:6])}")
    local = {f".github/workflows/{Path(rel).name}" for rel, _ in parsed}
    diagrams = [build(doc, rel, i, local) for i, (rel, doc) in enumerate(parsed)]
    for diagram in diagrams:
        diagram.notes.extend(f"skipped {s}" for s in skipped[:6])
    return diagrams


def _run(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("path", help="a workflow file, a .github/workflows folder, or a repository root")
    parser.add_argument("--diagram", help="diagram index or 'all' (default: first workflow)")
    parser.add_argument("--json", action="store_true", help="emit the full IR as JSON")
    parser.add_argument("--max-rows", type=int, default=40, help="rows per table in the digest (default 40)")
    parser.add_argument("--out", help="write to this path instead of stdout")
    args = parser.parse_args(argv)
    if args.max_rows < 1:
        ir.fail("--max-rows must be at least 1")
    path = Path(args.path)
    diagrams = collect(path)
    selected = ir.select_diagrams(diagrams, args.diagram)
    output = (ir.to_json(path, diagrams, selected) if args.json
              else ir.digest("CI IR", path, diagrams, selected, args.max_rows))
    ir.emit(output, args.out)
    return 0


def main(argv: list[str] | None = None) -> int:
    return ir.guarded("ci_extract", lambda: _run(argv))


if __name__ == "__main__":
    ir.configure_stdout_utf8()
    raise SystemExit(main())
