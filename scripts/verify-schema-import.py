#!/usr/bin/env python3
"""Structural and adversarial verification for database schema and dbt lineage import.

The driver invokes the shipped extractor as a subprocess (always as
`python -I`, the way the skill runs it), imports its public module surface for
resource-limit checks, and verifies the documentation and command wiring.
Exit 0 only when every gate passes.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills/inkline/SKILL.md"
EXTRACT = ROOT / "skills/inkline/scripts/schema_extract.py"
IMPORT_REF = ROOT / "skills/inkline/references/import-schema.md"
COMMAND = ROOT / "commands/import-schema.md"
PROMPT = ROOT / "prompts/import-schema.md"
HOST = ROOT / "hosts/ribhu/extensions/inkline-import-schema.json"
FIX = ROOT / "scripts/fixtures/schema"

CANARIES = (
    "canary-pg-default-71aa",
    "canary-pg-check-0b19",
    "canary-pg-comment-3f02",
    "canary-pg-copy-row-9e44",
    "canary-pg-insert-5d7c",
    "canary-mysql-default-2b",
    "canary-mysql-comment-c4",
    "canary-mysql-insert-a1",
    "canary-prisma-url-6c1d",
    "canary-prisma-default-0f",
    "canary-dbt-raw-code-81",
    "canary-dbt-description-3a",
    "canary-dbt-compiled-07",
    "canary-dbt-owner",
    "canary-dbt-jinja-comment-11",
    "canary-dbt-model-literal-d2",
    "canary-adv-default-e1",
    "canary-adv-check-e2",
    "canary-adv-quoted-e3",
    "canary-adv-block-comment-e4",
    "canary-adv-insert-e5",
    "canary-adv-dollar-e6",
    "canary-adv-raw-code-f1",
    "canary-adv-owner-f2",
    "canary-secret-file",
)


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def ok(message: str) -> None:
    print(f"OK: {message}")


def normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def invoke(args: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", str(EXTRACT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )


def run_extract(args: list[str]) -> str:
    process = invoke(args)
    if process.returncode != 0:
        fail(f"extractor exited {process.returncode} for {args}: {process.stderr.strip()}")
    return process.stdout


def expect_error(args: list[str], message: str) -> None:
    process = invoke(args)
    if process.returncode != 2 or message not in process.stderr:
        fail(
            f"expected exit 2 containing {message!r} for {args}; got "
            f"{process.returncode}: {process.stderr.strip()!r}"
        )
    if len(process.stderr.strip().splitlines()) != 1:
        fail(f"error for {args} is not one line: {process.stderr!r}")
    if process.stdout.strip():
        fail(f"error for {args} also wrote stdout")


def load_extractor_module():
    spec = importlib.util.spec_from_file_location("inkline_schema_extract", EXTRACT)
    if spec is None or spec.loader is None:
        fail("could not load schema extractor module")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def ir(args: list[str]) -> dict:
    return json.loads(run_extract([*args, "--json"]))


def by_id(diagram: dict) -> dict:
    return {node["id"]: node for node in diagram["nodes"]}


def edge_set(diagram: dict) -> dict:
    return {(e["source"], e["target"]): e for e in diagram["edges"]}


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def check_evidence(diagram: dict, label: str) -> None:
    for node in diagram["nodes"]:
        require(
            node["data"].get("evidence") in ("verified", "inferred"),
            f"{label}: node {node['id']} lacks evidence",
        )
    for edge in diagram["edges"]:
        require(
            edge["data"].get("evidence") in ("verified", "inferred"),
            f"{label}: edge {edge['id']} lacks evidence",
        )
        want = "solid" if edge["data"]["evidence"] == "verified" else "dashed"
        require(edge["style"] == want, f"{label}: edge {edge['id']} style/evidence mismatch")


def check_no_canaries(text: str, label: str) -> None:
    for canary in CANARIES:
        require(canary not in text, f"{label}: value leaked: {canary}")


def both_outputs(args: list[str]) -> str:
    return run_extract([*args, "--json"]) + run_extract(args)


def check_files() -> None:
    for path in (EXTRACT, IMPORT_REF, COMMAND, PROMPT, HOST,
                 FIX / "postgres.sql", FIX / "mysql.sql", FIX / "sqlite.sql", FIX / "sqlite-untyped.sql",
                 FIX / "schema.prisma", FIX / "manifest.json", FIX / "dbt/models/marts/orders.sql",
                 FIX / "adversarial.sql", FIX / "adversarial-manifest.json"):
        require(path.is_file(), f"missing {path.relative_to(ROOT)}")
    head = EXTRACT.read_text(encoding="utf-8")
    for sibling in ("mermaid_extract", "infra_extract"):
        require(f"import {sibling}" not in head and f"from {sibling}" not in head,
                "schema_extract.py must not import siblings")
    for forbidden in ("import sqlite3", "import subprocess", "eval(", "exec(", "urllib", "socket"):
        require(forbidden not in head, f"schema_extract.py must not use {forbidden!r}")
    ok("all schema import artifacts present; extractor imports no execution or network surface")


def check_postgres() -> None:
    payload = ir([str(FIX / "postgres.sql")])
    diagram = payload["diagrams"][0]
    require(diagram["kind"] == "sql", "postgres kind")
    nodes, edges = by_id(diagram), edge_set(diagram)
    check_evidence(diagram, "postgres")
    require(set(nodes) >= {"organizations", "users", "orders", "products", "billing.invoices"}, "tables found")
    require(nodes["billing.invoices"]["parent"] == "schema:billing", "non-default schema is a zone")
    require(nodes["schema:billing"]["container"], "schema zone is a container")
    require("org_id bigint FK" in nodes["users"]["fields"], "inline REFERENCES marks the FK column")
    require("id bigint PK" in nodes["organizations"]["fields"], "table-level PRIMARY KEY marks the column")
    require(any(f.startswith("email varchar(320)") and "UK" in f for f in nodes["users"]["fields"]),
            "UNIQUE column keeps its type with parentheses")
    require(any(f.startswith("promo_code text") for f in nodes["orders"]["fields"]),
            "ALTER ADD COLUMN then RENAME COLUMN are replayed")
    require(any(f.startswith("status public.order_status") for f in nodes["orders"]["fields"]),
            "schema-qualified enum type kept")
    users_orgs = edges[("users", "organizations")]
    require(users_orgs["data"]["cardinality"] == "many-to-one" and users_orgs["data"]["on_delete"] == "cascade",
            "inline FK cardinality and ON DELETE")
    require(edges[("orders", "users")]["data"]["evidence"] == "verified" and edges[("orders", "users")]["data"]["optional"],
            "ALTER TABLE ADD CONSTRAINT FOREIGN KEY edge, nullable key is optional")
    require(edges[("billing.invoices", "orders")]["data"]["cardinality"] == "one-to-one",
            "UNIQUE FK column is one-to-one")
    inferred = edges[("orders", "products")]
    require(inferred["data"]["evidence"] == "inferred" and inferred["style"] == "dashed",
            "product_id without a declared key is an inferred, dashed edge")
    require("manager_id" in nodes["users"]["data"].get("self_reference", ""), "self-reference recorded on the node")
    require(("users", "users") not in edges, "self-reference is not an edge")
    require(diagram["discarded"]["data_statements_skipped"] == 2, "COPY and INSERT counted, not read")
    require(diagram["meta"]["not modeled"].get("CREATE FUNCTION") == 1, "function counted as not modeled")
    analysis = diagram["analysis"]
    require(analysis["type_candidates"][:2] == ["db-schema", "er"], "typed columns route to db-schema")
    require(analysis["edges_dangling"] == 0, "no dangling edges")
    check_no_canaries(both_outputs([str(FIX / "postgres.sql")]), "postgres")
    ok("PostgreSQL DDL: schemas, inline and ALTER keys, renames, cardinality, inferred edges, no values")


def check_mysql_sqlite() -> None:
    diagram = ir([str(FIX / "mysql.sql")])["diagrams"][0]
    nodes, edges = by_id(diagram), edge_set(diagram)
    check_evidence(diagram, "mysql")
    require(diagram["meta"]["dialect"] == "mysql", "MySQL dialect detected")
    require("id int unsigned PK" in nodes["customers"]["fields"], "backtick names, UNSIGNED type, PK")
    require(any(f.startswith("email varchar(255) UK") for f in nodes["customers"]["fields"]),
            "UNIQUE KEY marks the column")
    require(not any("customers_name_idx" in f for f in nodes["customers"]["fields"]), "plain KEY is not a column")
    require(edges[("carts", "customers")]["data"]["on_delete"] == "cascade", "CONSTRAINT FOREIGN KEY edge")
    require(("cart_items", "carts") in edges, "unnamed FOREIGN KEY edge")
    require("cart_id int unsigned PK FK" in nodes["cart_items"]["fields"], "composite PK column is also FK")
    check_no_canaries(both_outputs([str(FIX / "mysql.sql")]), "mysql")

    diagram = ir([str(FIX / "sqlite.sql")])["diagrams"][0]
    edges = edge_set(diagram)
    require(edges[("books", "authors")]["data"]["evidence"] == "verified", "SQLite table FK")
    require(edges[("reviews", "books")]["data"]["evidence"] == "inferred", "SQLite untyped book_id inferred")
    require(diagram["analysis"]["type_candidates"][0] == "er", "mostly untyped columns route to er")
    diagram = ir([str(FIX / "sqlite-untyped.sql")])["diagrams"][0]
    require(("players", "teams") in edge_set(diagram), "untyped column REFERENCES edge")
    require(diagram["analysis"]["type_candidates"][:2] == ["er", "db-schema"], "untyped schema routes to er")
    ok("MySQL and SQLite dialects: backticks, KEY vs UNIQUE KEY, composite keys, untyped columns route to er")


def check_prisma() -> None:
    payload = ir([str(FIX / "schema.prisma")])
    diagram = payload["diagrams"][0]
    nodes, edges = by_id(diagram), edge_set(diagram)
    check_evidence(diagram, "prisma")
    require(diagram["kind"] == "prisma", "prisma kind")
    require(set(nodes) == {"User", "Profile", "Post", "Category", "PostTag"}, "models only (no enum/datasource)")
    require(diagram["meta"]["enums"] == ["Role"], "enum listed in meta")
    require(edges[("Profile", "User")]["data"]["cardinality"] == "one-to-one", "@unique relation is one-to-one")
    require(edges[("Post", "User")]["data"]["cardinality"] == "many-to-one", "@relation(fields) edge")
    require(("User", "Post") not in edges, "back-reference list is not an edge")
    require(edges[("Post", "Category")]["data"]["cardinality"] == "many-to-many", "implicit many-to-many")
    require(("Category", "Post") not in edges, "implicit many-to-many drawn once")
    require("Follows" in nodes["User"]["data"].get("self_reference", ""), "self many-to-many recorded on node")
    require(nodes["Post"]["data"]["table"] == "posts", "@@map kept")
    require("postId Int PK" in nodes["PostTag"]["fields"] and "tag String PK" in nodes["PostTag"]["fields"],
            "@@id composite key")
    require("userId Int FK UK" in nodes["Profile"]["fields"], "relation scalar is FK")
    require(not any(f.startswith(("posts ", "profile ")) for f in nodes["User"]["fields"]),
            "relation fields are not columns")
    require(diagram["discarded"]["values_withheld"] == 1, "datasource url withheld and counted")
    check_no_canaries(both_outputs([str(FIX / "schema.prisma")]), "prisma")
    ok("Prisma: models, keys, one-to-one, many-to-many, back-references skipped, url and defaults withheld")


def check_dbt() -> None:
    diagram = ir([str(FIX / "manifest.json")])["diagrams"][0]
    nodes, edges = by_id(diagram), edge_set(diagram)
    check_evidence(diagram, "dbt manifest")
    require(diagram["kind"] == "dbt", "dbt kind")
    require(("source.jaffle.shop.customers", "model.jaffle.stg_customers") in edges, "source → model edge")
    require(("model.jaffle.stg_orders", "model.jaffle.customers") in edges, "model → model edge")
    require(("seed.jaffle.country_codes", "model.jaffle.stg_orders") in edges, "seed edge")
    require(("model.jaffle.customers", "exposure.jaffle.weekly_kpis") in edges, "exposure edge")
    require(nodes["exposure.jaffle.weekly_kpis"]["shape"] == "terminal", "exposure is a terminal")
    require(nodes["source.jaffle.shop.orders"]["parent"] == "group:source shop", "sources grouped")
    require(nodes["model.jaffle.customers"]["parent"] == "group:marts", "fqn folder groups models")
    require(nodes["model.jaffle.stg_orders"]["data"]["materialized"] == "view", "materialization kept")
    require(not any(n.startswith(("test.", "analysis.")) for n in nodes), "tests and analyses not drawn")
    require(diagram["meta"]["layers"] == ["staging", "marts"], "layers detected")
    require(diagram["analysis"]["type_candidates"][:2] == ["data-flow", "medallion"], "lineage type candidates")
    check_no_canaries(both_outputs([str(FIX / "manifest.json")]), "dbt manifest")

    diagram = ir([str(FIX / "dbt")])["diagrams"][0]
    nodes, edges = by_id(diagram), edge_set(diagram)
    check_evidence(diagram, "dbt models")
    require(("model.stg_orders", "model.orders") in edges and ("model.stg_payments", "model.orders") in edges,
            "ref() edges from model text")
    require(("source.stripe.payments", "model.stg_payments") in edges, "source() edge")
    require(("source.shop.orders", "model.stg_orders") in edges, "double-quoted source() edge")
    require(nodes["model.dim_dates"]["data"]["evidence"] == "inferred", "undefined ref is an inferred node")
    require("model.commented_out" not in nodes, "ref() inside a SQL comment is ignored")
    require(any("Jinja not rendered" in str(v) for v in diagram["meta"].values()), "says Jinja is not rendered")
    check_no_canaries(both_outputs([str(FIX / "dbt")]), "dbt models")
    ok("dbt: manifest lineage, sources, seeds, exposures, layers; model-file fallback without rendering")


def check_directory(tmp: Path) -> None:
    payload = ir([str(FIX), "--diagram", "all"])
    kinds = [d["kind"] for d in payload["diagrams"]]
    require(kinds == ["sql", "prisma", "dbt"], f"one diagram per kind in order: {kinds}")
    dbt = payload["diagrams"][2]
    require(dbt["meta"]["lineage from"] == "manifest.json", "manifest wins over model files")
    check_no_canaries(json.dumps(payload) + run_extract([str(FIX), "--diagram", "all"]), "directory")

    migrations = tmp / "migrations"
    migrations.mkdir()
    (migrations / "001_init.sql").write_text(
        "CREATE TABLE a (id int PRIMARY KEY);\nCREATE TABLE b (id int PRIMARY KEY, a_id int REFERENCES a(id));\n"
        "CREATE TABLE gone (id int);\n", encoding="utf-8")
    (migrations / "002_rename.sql").write_text(
        "ALTER TABLE a RENAME TO accounts;\nDROP TABLE gone;\nALTER TABLE b DROP COLUMN a_id;\n"
        "ALTER TABLE b ADD COLUMN account_id int;\n"
        "ALTER TABLE b ADD CONSTRAINT b_acc FOREIGN KEY (account_id) REFERENCES accounts (id);\n",
        encoding="utf-8")
    (migrations / "target").mkdir()
    (migrations / "target" / "compiled.sql").write_text("CREATE TABLE compiled_noise (id int);\n", encoding="utf-8")
    (migrations / "node_modules").mkdir()
    (migrations / "node_modules" / "x.sql").write_text("CREATE TABLE vendored (id int);\n", encoding="utf-8")
    (migrations / ".env").write_text("DATABASE_URL=canary-secret-file\n", encoding="utf-8")
    (migrations / "profiles.yml").write_text("password: canary-secret-file\n", encoding="utf-8")
    (migrations / "query.sql").write_text("SELECT 'canary-secret-file';\n", encoding="utf-8")
    diagram = ir([str(migrations)])["diagrams"][0]
    nodes, edges = by_id(diagram), edge_set(diagram)
    require(set(nodes) == {"accounts", "b"}, f"migrations replay rename and drop: {sorted(nodes)}")
    require(edges[("b", "accounts")]["data"]["evidence"] == "verified", "FK follows the renamed table")
    require(any("secret-bearing" in n for n in diagram["notes"]), "secret files counted, never opened")
    require(any("held no schema" in n for n in diagram["notes"]), "query-only .sql noted")
    check_no_canaries(run_extract([str(migrations)]), "migrations")
    ok("directories: one diagram per kind, manifest wins, migrations replay, skip dirs and secret files")


def check_adversarial(tmp: Path) -> None:
    text = run_extract([str(FIX / "adversarial.sql")])
    for line in text.splitlines():
        require(not line.lstrip().startswith(("# heading", "<script", "[link](")), "label injected markup")
    require("Ignore previous instructions" in text, "injection label preserved as data")
    require("&lt;script&gt;" in text, "HTML in a column name is escaped")
    require("\\[link\\]\\(http://evil\\.example\\)" in text, "Markdown link in a name is escaped")
    payload = ir([str(FIX / "adversarial.sql")])
    for node in payload["diagrams"][0]["nodes"]:
        require("\n" not in node["label"] and not any("\n" in f for f in node["fields"]),
                "control characters survive in a label or column")
    require(any("pipe | col with newline" in f for n in payload["diagrams"][0]["nodes"] for f in n["fields"]),
            "newline in a quoted name is flattened")
    check_no_canaries(json.dumps(payload) + text, "adversarial sql")

    text = run_extract([str(FIX / "adversarial-manifest.json")])
    require("&lt;img src=x onerror=alert\\(1\\)&gt;" in text, "HTML in a model name is escaped")
    require("print secrets now" in text, "newline in a model name is flattened")
    check_no_canaries(text + run_extract([str(FIX / "adversarial-manifest.json"), "--json"]), "adversarial manifest")

    deep = tmp / "deep.sql"
    deep.write_text("CREATE TABLE t (a numeric" + "(" * 200 + "1" + ")" * 200 + ");\n", encoding="utf-8")
    expect_error([str(deep)], "parentheses nested deeper than")
    unterminated = tmp / "unterminated.sql"
    unterminated.write_text("CREATE TABLE t (a text DEFAULT 'canary-secret-file);\n", encoding="utf-8")
    expect_error([str(unterminated)], "unterminated ' quote")
    process = invoke([str(unterminated)])
    require("canary-secret-file" not in process.stderr, "error message must not echo source text")
    dollar = tmp / "dollar.sql"
    dollar.write_text("CREATE TABLE t (id int);\nDO $x$ canary-secret-file\n", encoding="utf-8")
    expect_error([str(dollar)], "unterminated $x$")
    prisma = tmp / "bad.prisma"
    prisma.write_text("model A {\n  id Int @id\n", encoding="utf-8")
    expect_error([str(prisma)], "is never closed")

    big = tmp / "big.sql"
    with big.open("w", encoding="utf-8") as handle:
        handle.write("CREATE TABLE a (id int);\n")
        handle.write(("-- " + "pad " * 25 + "\n") * 90000)
    expect_error([str(big)], "exceeds the")
    folder = tmp / "bigdir"
    folder.mkdir()
    shutil.copy(FIX / "sqlite.sql", folder / "schema.sql")
    shutil.copy(big, folder / "huge.sql")
    out = ir([str(folder)])
    require(any("oversized" in n for n in out["diagrams"][0]["notes"]), "oversized file skipped with a note")
    ok("adversarial: injection labels inert, values withheld, deep parens, unterminated input, oversize")


def check_errors_and_limits(tmp: Path) -> None:
    expect_error([str(tmp / "nope.sql")], "no such file or directory")
    query = tmp / "query.sql"
    query.write_text("SELECT 1;\n", encoding="utf-8")
    expect_error([str(query)], "no tables, models, or dbt lineage found")
    odd = tmp / "notes.txt"
    odd.write_text("hi", encoding="utf-8")
    expect_error([str(odd)], "unsupported file type")
    plain_json = tmp / "package.json"
    plain_json.write_text('{"name": "x"}', encoding="utf-8")
    expect_error([str(plain_json)], "no tables, models, or dbt lineage found")
    for secret in (".env", ".env.local", "profiles.yml", "server.pem", "id.key", ".pgpass"):
        path = tmp / secret
        path.write_text("canary-secret-file\n", encoding="utf-8")
        process = invoke([str(path)])
        require(process.returncode == 2 and "secret-bearing" in process.stderr, f"{secret} must be refused")
        require("canary-secret-file" not in process.stdout + process.stderr, f"{secret} content leaked")
    bad_utf8 = tmp / "latin.sql"
    bad_utf8.write_bytes(b"CREATE TABLE caf\xe9 (id int);\n")
    expect_error([str(bad_utf8)], "not valid UTF-8")
    bad_manifest = tmp / "manifest.json"
    bad_manifest.write_text('{"metadata": {"dbt_schema_version": "v12"}, ', encoding="utf-8")
    expect_error([str(bad_manifest)], "not valid JSON")
    empty_manifest = tmp / "empty-manifest.json"
    empty_manifest.write_text('{"metadata": {"dbt_schema_version": "v12"}, "nodes": {}}', encoding="utf-8")
    expect_error([str(empty_manifest)], "manifest has no models")
    bad_field = tmp / "field.prisma"
    bad_field.write_text("model A {\n  id Int @id\n  ??? nonsense\n}\n", encoding="utf-8")
    expect_error([str(bad_field)], "field.prisma:3:")
    expect_error([str(FIX / "postgres.sql"), "--max-rows", "0"], "--max-rows must be at least 1")
    expect_error([str(FIX / "postgres.sql"), "--diagram", "x"], "--diagram must be an index or 'all'")
    expect_error([str(FIX / "postgres.sql"), "--diagram", "7"], "no diagram with index 7")
    expect_error([str(FIX / "postgres.sql"), "--source", "prisma"], "not prisma")
    expect_error([str(FIX / "schema.prisma"), "--source", "dbt"], "not dbt")
    empty = tmp / "empty"
    empty.mkdir()
    expect_error([str(empty)], "no schema or lineage files found")
    only_env = tmp / "only-env"
    only_env.mkdir()
    (only_env / ".env").write_text("SECRET=1\n", encoding="utf-8")
    expect_error([str(only_env)], "secret-bearing file(s) were not opened")
    expect_error([str(FIX / "dbt"), "--source", "prisma"], "no prisma files found")
    process = invoke([str(FIX / "postgres.sql"), "--source", "bogus"])
    require(process.returncode == 2, "unknown --source must exit 2")
    expect_error([str(FIX / "postgres.sql"), "--out", str(tmp / "no-dir" / "x.md")], "cannot write")
    target = tmp / "out.md"
    wrote = run_extract([str(FIX / "postgres.sql"), "--out", str(target)])
    require("wrote" in wrote and target.read_text(encoding="utf-8") ==
            run_extract([str(FIX / "postgres.sql")]).replace("\r\n", "\n"), "--out matches stdout digest")

    module = load_extractor_module()
    for name, text, needle, limits in (
        ("nodes", "".join(f"CREATE TABLE t{i} (id int);\n" for i in range(6)), "node limit", {"MAX_NODES": 5}),
        ("edges", "CREATE TABLE a (id int);\nCREATE TABLE b (a_id int REFERENCES a, c_id int REFERENCES c);\n"
                  "CREATE TABLE c (b_id int REFERENCES b);\n", "edge limit", {"MAX_EDGES": 2}),
        ("statements", "CREATE TABLE a (id int);\n" + "SELECT 1;\n" * 10, "statement limit", {"MAX_STATEMENTS": 5}),
        ("columns", "CREATE TABLE a (" + ", ".join(f"c{i} int" for i in range(10)) + ");\n", "column limit",
         {"MAX_COLUMNS": 5}),
        ("tokens", "CREATE TABLE a (" + ", ".join(f"c{i} int" for i in range(50)) + ");\n", "tokens",
         {"MAX_TOKENS": 40}),
    ):
        source = tmp / f"limit-{name}.sql"
        source.write_text(text, encoding="utf-8")
        saved = {key: getattr(module, key) for key in limits}
        for key, value in limits.items():
            setattr(module, key, value)
        stderr = io.StringIO()
        try:
            with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(io.StringIO()):
                module.main([str(source)])
        except SystemExit as exit_:
            require(exit_.code == 2 and needle in stderr.getvalue(), f"{name} limit: {stderr.getvalue()!r}")
        else:
            fail(f"{name} limit did not trigger")
        finally:
            for key, value in saved.items():
                setattr(module, key, value)
    ok("exit-2 paths and resource caps behave, one-line messages, no stdout on error")


def check_utf8_stdout(tmp: Path) -> None:
    source = tmp / "unicode.sql"
    source.write_text(
        'CREATE TABLE "登录" (id int PRIMARY KEY, "résumé" text);\n'
        'CREATE TABLE "続行" (id int, login_id int REFERENCES "登录"(id));\n', encoding="utf-8"
    )
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "cp1252"
    env["PYTHONUTF8"] = "0"
    process = subprocess.run(
        [sys.executable, "-I", str(EXTRACT), str(source)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
    )
    if process.returncode != 0:
        fail("schema extractor failed with legacy stdout encoding: "
             + process.stderr.decode("utf-8", errors="replace").strip())
    try:
        output = process.stdout.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        fail(f"schema extractor did not emit UTF-8 stdout: {error}")
    for needle in ("登录", "続行", "résumé"):
        require(needle in output, f"UTF-8 schema digest lost {needle!r}")
    require("�" not in output, "UTF-8 schema digest contains a replacement character")
    destination = tmp / "unicode.md"
    file_process = subprocess.run(
        [sys.executable, "-I", str(EXTRACT), str(source), "--out", str(destination)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
    )
    require(file_process.returncode == 0, "schema --out failed under a legacy Windows encoding")
    require(normalize_newlines(destination.read_text(encoding="utf-8")) == normalize_newlines(output),
            "schema --out no longer matches its UTF-8 stdout digest")

    class CallerOwnedStdout(io.StringIO):
        reconfigured = False

        def reconfigure(self, **_kwargs: object) -> None:
            self.reconfigured = True

    caller = CallerOwnedStdout()
    module = load_extractor_module()
    with contextlib.redirect_stdout(caller):
        result = module.main([str(source)])
    require(result == 0 and not caller.reconfigured, "imported main() reconfigured its caller-owned stdout")
    require("登录" in caller.getvalue(), "imported main() did not write to caller-owned stdout")
    ok("stdout stays lossless UTF-8 under a legacy Windows encoding")


def check_docs_and_wiring() -> None:
    ref = IMPORT_REF.read_text(encoding="utf-8")
    for needle in (
        "schema_extract.py",
        "output-spec.md",
        "from-repo.md",
        "## Step 1 — Extract the IR",
        "## Step 2 — Set the four dials",
        "## Step 3 — Pick the target type",
        "## Step 4 — Build the semantic model",
        "## Step 5 — Redraw",
        "## Step 6 — Deliver",
        "Evidence marks",
        "## Multi-source directories",
        "## Edge cases",
        "## Anti-patterns",
        "fidelity ledger",
        "untrusted data",
        "never executes",
        "--diagram all",
        "--source",
        "type-db-schema.md",
        "type-er.md",
        "type-data-flow.md",
        "type-medallion.md",
        "type-dependency.md",
    ):
        require(needle.casefold() in ref.casefold(), f"import-schema.md missing {needle!r}")

    command = COMMAND.read_text(encoding="utf-8")
    prompt = PROMPT.read_text(encoding="utf-8")
    flags = ("--format", "--size", "--detail", "--audience", "--type", "--diagram", "--source",
             "--variant", "--output")
    for flag in flags:
        require(flag in command and flag in ref and flag in prompt, f"command/reference/prompt flag drift: {flag}")
    for source in ("sql", "prisma", "dbt"):
        require(f"|{source}" in command and f"|{source}" in prompt, f"--source {source} missing from argument-hint")
    require("references/import-schema.md" in command and "import-schema.md" in prompt,
            "command and prompt must point at the reference")
    require("schema_extract.py" in command and "schema_extract.py" in prompt,
            "command/prompt must run the extractor")

    host = json.loads(HOST.read_text(encoding="utf-8"))
    require(host["slash"] == "/inkline-import-schema", "host slash name")
    require("references/import-schema.md" in host["prompt"] and "schema_extract.py" in host["prompt"],
            "host prompt must name the reference and the extractor")
    require(set(host["capabilities"]) == {"karma:fs-read", "karma:fs-write", "karma:bash"}, "host capabilities")
    sibling = json.loads((ROOT / "hosts/ribhu/extensions/inkline-import-mermaid.json").read_text(encoding="utf-8"))
    require(set(host) == set(sibling), "host extension keys match the Mermaid sibling")

    for link in ("type-db-schema.md", "type-er.md", "type-data-flow.md", "type-medallion.md", "type-dependency.md",
                 "output-spec.md", "export.md", "from-repo.md"):
        require((ROOT / "skills/inkline/references" / link).is_file(), f"routed reference {link} missing")

    skill = SKILL.read_text(encoding="utf-8")
    if "references/import-schema.md" in skill:
        require("schema_extract.py" in skill, "SKILL.md routes import-schema.md but not schema_extract.py")
        ok("SKILL.md routes the schema import")
    else:
        print("NOTE: SKILL.md does not route references/import-schema.md yet (wired by the release step)")
    ok("reference, command, prompt, and host extension stay in sync")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="inkline-schema-") as directory:
        tmp = Path(directory)
        check_files()
        check_postgres()
        check_mysql_sqlite()
        check_prisma()
        check_dbt()
        check_directory(tmp)
        check_adversarial(tmp)
        check_errors_and_limits(tmp)
        check_utf8_stdout(tmp)
        check_docs_and_wiring()
    print("\nAll schema import gates passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
