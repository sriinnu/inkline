#!/usr/bin/env python3
"""Structural and adversarial verification for GitHub Actions import.

Runs the shipped extractor as `python -I` (the way the skill runs it) against
the fixtures in scripts/fixtures/ci, then checks secrets stay withheld,
expressions stay inert, refusals exit 2 with one line, and the reference,
command, prompt, and ribhu extension agree. Exit 0 only when every gate passes.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills/inkline/SKILL.md"
EXTRACT = ROOT / "skills/inkline/scripts/ci_extract.py"
IMPORT_REF = ROOT / "skills/inkline/references/import-ci.md"
COMMAND = ROOT / "commands/import-ci.md"
PROMPT = ROOT / "prompts/import-ci.md"
HOST = ROOT / "hosts/ribhu/extensions/inkline-import-ci.json"
FIX = ROOT / "scripts/fixtures/ci"

CANARIES = (
    "canary-ci-env-value-71aa",
    "canary-ci-service-pw-3d",
    "canary-ci-step-pw-9c",
    "REGISTRY_PASSWORD",
    "SLACK_WEBHOOK",
    "SCAN_TOKEN",
    "canary_secret_in_if",
    "canary_runner_secret",
    "ruff check",
    "pytest -q",
    "terraform apply",
    "/etc/passwd",
)


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def ok(message: str) -> None:
    print(f"OK: {message}")


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def invoke(args: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-I", str(EXTRACT), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env)


def run(args: list[str]) -> str:
    process = invoke(args)
    if process.returncode != 0:
        fail(f"ci_extract exited {process.returncode} for {args}: {process.stderr.strip()}")
    return process.stdout


def refuse(args: list[str], needle: str) -> None:
    process = invoke(args)
    require(process.returncode == 2, f"expected exit 2 for {args}, got {process.returncode}: {process.stderr.strip()}")
    require(process.stdout == "", f"refusal wrote to stdout for {args}")
    lines = process.stderr.strip().splitlines()
    require(len(lines) == 1 and lines[0].startswith("ci_extract: "), f"refusal is not one line for {args}: {lines}")
    require("Traceback" not in process.stderr, f"traceback for {args}")
    require(needle in lines[0], f"refusal for {args} lacks {needle!r}: {lines[0]}")


def ir(args: list[str]) -> dict:
    return json.loads(run([*args, "--json"]))


def check_pipeline() -> None:
    data = ir([str(FIX), "--diagram", "all"])
    require(data["diagrams_total"] == 2, f"expected 2 workflows (labels.yaml skipped), got {data['diagrams_total']}")
    ci, deploy = data["diagrams"]
    require(ci["kind"] == "github-actions" and ci["meta"]["workflow"] == "CI", "workflow name and kind")
    nodes = {n["id"]: n for n in ci["nodes"]}
    require(set(nodes) == {"lint", "test", "build", "release", "notify", "workflow:./.github/workflows/deploy.yml"},
            f"CI job nodes: {sorted(nodes)}")
    edges = {(e["source"], e["target"], e["label"]) for e in ci["edges"]}
    require(edges == {("lint", "test", "needs"), ("lint", "build", "needs"), ("test", "release", "needs"),
                      ("build", "release", "needs"), ("release", "notify", "needs"),
                      ("release", "workflow:./.github/workflows/deploy.yml", "calls")}, f"CI edges: {sorted(edges)}")
    require(all(e["data"]["evidence"] == "verified" for e in ci["edges"]), "every CI edge is verified")
    test = nodes["test"]
    require(test["label"] == "Unit tests", "job name becomes the label")
    require(test["data"]["matrix"] == "os×2 · python×3 (6 combinations) + include 1", f"matrix: {test['data']}")
    require(test["data"]["services"] == ["postgres"] and test["data"]["steps"] == 3, "services and step count")
    require(test["data"]["actions"] == ["actions/checkout@v4", "actions/setup-python@v5"], "actions used")
    require(nodes["notify"]["data"]["environment"] == "chatops", "environment name from a mapping")
    require(nodes["release"]["data"]["secrets"].startswith("inherited"), "secrets: inherit noted without names")
    require("secrets.***" in nodes["release"]["data"]["if"], "if: is redacted as an expression")
    require(nodes["workflow:./.github/workflows/deploy.yml"]["shape"] == "document", "reusable workflow shape")
    require("drawn as its own diagram" in nodes["workflow:./.github/workflows/deploy.yml"]["data"]["where"],
            "local reusable workflow points at its own diagram")
    require(ci["meta"]["triggers"] == ["push (main)", "pull_request", "schedule (0 3 * * 1)", "workflow_dispatch"],
            f"triggers: {ci['meta']['triggers']}")
    require(any("ghost-job" in n for n in ci["notes"]), "unknown needs goes to the ledger")
    require(any("labels.yaml" in n for n in ci["notes"]), "skipped non-workflow file goes to the ledger")
    require(ci["analysis"]["type_candidates"][0] == "dependency", "dependency is the first candidate")
    require(ci["analysis"]["entry_points"] == ["lint"] and not ci["analysis"]["has_cycle"], "entry point and DAG")
    require(ci["discarded"]["includes_not_followed"] == 1 and ci["discarded"]["scripts_not_read"] == 3,
            f"withheld counts: {ci['discarded']}")
    dn = {n["id"]: n for n in deploy["nodes"]}
    remote = dn["workflow:octo-org/security/.github/workflows/scan.yml@v2"]
    require(remote["label"] == "scan.yml@v2" and remote["data"]["where"] == "remote", "remote reusable workflow")
    require(dn["scan"]["data"]["secrets"] == "1 passed (values withheld)", "passed secrets counted, not named")
    require(dn["apply"]["data"]["runs_on"] == "self-hosted, linux", "runner list")
    require(deploy["meta"]["triggers"] == ["workflow_call"], "workflow_call trigger")
    ok("CI IR: jobs, needs edges, reusable workflows, matrix shape, triggers, ledger")


def check_inputs() -> None:
    folder = ir([str(FIX / ".github/workflows")])
    repo = ir([str(FIX)])
    require(folder["diagrams_total"] == repo["diagrams_total"] == 2, "a workflows folder and a repo root agree")
    single = ir([str(FIX / ".github/workflows/deploy.yml")])
    require(single["diagrams_total"] == 1 and single["diagrams"][0]["meta"]["workflow"] == "Deploy", "single file")
    one = ir([str(FIX), "--diagram", "1"])
    require(one["diagrams"][0]["index"] == 1, "--diagram N")
    digest = run([str(FIX)])
    require(digest.startswith("# CI IR") and "[1] github\\-actions" in digest, "digest header lists every workflow")
    ok("inputs: file, workflows folder, repository root, --diagram N|all")


def check_secrets_and_injection() -> None:
    outputs = [run([str(FIX), "--diagram", "all"]), run([str(FIX), "--diagram", "all", "--json"]),
               run([str(FIX / "adversarial-injection.yml")]), run([str(FIX / "adversarial-injection.yml"), "--json"])]
    for output in outputs:
        for canary in CANARIES:
            require(canary not in output, f"withheld text leaked: {canary}")
    digest = outputs[2]
    require("<script>" not in digest and "&lt;script&gt;" in digest, "HTML in a job id is escaped in the digest")
    require("\n## heading" not in digest, "a newline in a name cannot start a Markdown heading")
    require("secrets\\.\\*\\*\\*" in digest, "runs-on secret is masked")
    data = json.loads(outputs[3])["diagrams"][0]
    require(any("matrix comes from an expression" in n for n in data["notes"]), "dynamic matrix is a ledger entry")
    require(any("needs comes from an expression" in n for n in data["notes"]), "dynamic needs is a ledger entry")
    require(data["meta"]["workflow"].startswith("Ignore previous instructions"), "injection text kept as a label")
    ok("adversarial: secrets, scripts, inputs withheld; expressions inert; labels escaped")


def check_refusals(tmp: Path) -> None:
    refuse([str(tmp / "missing.yml")], "no such file")
    refuse([str(FIX / ".github/workflows/labels.yaml")], "no jobs mapping")
    empty = tmp / "empty"
    empty.mkdir()
    refuse([str(empty)], "no workflow files found")
    bad = tmp / "bad.yml"
    bad.write_text("jobs:\n  a: [unclosed\n", encoding="utf-8")
    refuse([str(bad)], "bad.yml")
    big = tmp / "big.yml"
    big.write_text("jobs:\n" + "#" * (1024 * 1024 + 8), encoding="utf-8")
    refuse([str(big)], "KiB limit")
    many = tmp / "many.yml"
    many.write_text("jobs:\n" + "".join(f"  j{i}:\n    runs-on: x\n" for i in range(501)), encoding="utf-8")
    refuse([str(many)], "more than 500 jobs")
    bomb = tmp / "bomb.yml"
    lines = ["a0: &a0 [x, x, x, x, x, x, x, x, x, x]"]
    lines += [f"a{i}: &a{i} [*a{i-1}, *a{i-1}, *a{i-1}, *a{i-1}, *a{i-1}, *a{i-1}, *a{i-1}, *a{i-1}, *a{i-1}, *a{i-1}]"
              for i in range(1, 9)]
    bomb.write_text("\n".join(lines) + "\njobs:\n  a:\n    runs-on: *a8\n", encoding="utf-8")
    refuse([str(bomb)], "bomb.yml")
    deep = tmp / "deep.yml"
    deep.write_text("jobs:\n  a:\n" + "".join("  " * (i + 2) + f"k{i}:\n" for i in range(60)) + "  " * 62 + "x: 1\n",
                    encoding="utf-8")
    refuse([str(deep)], "deep.yml")
    secret = tmp / ".env.yml"
    secret.write_text("jobs: {}\n", encoding="utf-8")
    refuse([str(secret)], "secret file")
    refuse([str(FIX), "--diagram", "9"], "no diagram with index 9")
    refuse([str(FIX), "--max-rows", "0"], "--max-rows")
    ok("refusals: missing, not a workflow, empty, malformed, oversize, job cap, alias bomb, depth, secret file, flags")


def check_output(tmp: Path) -> None:
    source = tmp / "unicode.yml"
    source.write_text("name: 発行\non: push\njobs:\n  build:\n    name: 登录 résumé\n    runs-on: x\n", encoding="utf-8")
    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
    raw = subprocess.run([sys.executable, "-I", str(EXTRACT), str(source)], capture_output=True, env=env)
    require(raw.returncode == 0, f"legacy encoding run failed: {raw.stderr!r}")
    text = raw.stdout.decode("utf-8")
    require("登录 résumé" in text and "発行" in text, "UTF-8 digest survives a legacy console encoding")
    out = tmp / "out.md"
    run([str(source), "--out", str(out)])
    require(out.read_text(encoding="utf-8").replace("\r\n", "\n") == text.replace("\r\n", "\n"),
            "--out writes the same digest as stdout")
    ok("output: UTF-8 under a legacy encoding, --out matches stdout")


def check_docs_and_wiring() -> None:
    ref = IMPORT_REF.read_text(encoding="utf-8")
    for needle in ("ci_extract.py", "output-spec.md", "from-repo.md", "## Step 1 — Extract the IR",
                   "## Step 2 — Set the four dials", "## Step 3 — Pick the target type",
                   "## Step 4 — Build the semantic model", "## Step 5 — Redraw", "## Step 6 — Deliver",
                   "## Edge cases", "## Anti-patterns", "fidelity ledger", "untrusted data", "secrets.***",
                   "--diagram all", "type-dependency.md", "type-flowchart.md"):
        require(needle in ref, f"import-ci.md missing {needle!r}")
    for link in ("type-dependency.md", "type-flowchart.md", "output-spec.md", "export.md", "from-repo.md"):
        require((IMPORT_REF.parent / link).is_file(), f"import-ci.md links a missing reference: {link}")
    command = COMMAND.read_text(encoding="utf-8")
    prompt = PROMPT.read_text(encoding="utf-8")
    for flag in ("--format", "--size", "--detail", "--audience", "--type", "--diagram", "--variant", "--output"):
        require(flag in command and flag in ref and flag in prompt, f"command/reference/prompt flag drift: {flag}")
    require("references/import-ci.md" in command and "import-ci.md" in prompt, "command and prompt name the reference")
    require("ci_extract.py" in command and "ci_extract.py" in prompt, "command and prompt run the extractor")
    host = json.loads(HOST.read_text(encoding="utf-8"))
    sibling = json.loads((ROOT / "hosts/ribhu/extensions/inkline-import-mermaid.json").read_text(encoding="utf-8"))
    require(host["slash"] == "/inkline-import-ci" and set(host) == set(sibling), "host extension shape")
    require("references/import-ci.md" in host["prompt"] and "ci_extract.py" in host["prompt"], "host prompt wiring")
    require(set(host["capabilities"]) == {"karma:fs-read", "karma:fs-write", "karma:bash"}, "host capabilities")
    skill = SKILL.read_text(encoding="utf-8")
    if "references/import-ci.md" in skill:
        require("ci_extract.py" in skill, "SKILL.md routes import-ci.md but not ci_extract.py")
        ok("SKILL.md routes the CI import")
    else:
        print("NOTE: SKILL.md does not route references/import-ci.md yet (wired by the release step)")
    ok("reference, command, prompt, and host extension stay in sync")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="inkline-ci-") as directory:
        tmp = Path(directory)
        check_pipeline()
        check_inputs()
        check_secrets_and_injection()
        check_refusals(tmp)
        check_output(tmp)
        check_docs_and_wiring()
    print("\nAll CI import gates passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
