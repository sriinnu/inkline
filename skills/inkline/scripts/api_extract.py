#!/usr/bin/env python3
"""Extract a normalized intermediate representation (IR) from API specifications.

Trust boundary: this program parses bounded text. It never calls an API, never
fetches a remote or file `$ref` (each one is listed in the fidelity ledger),
and never emits descriptions, examples, defaults, or schema bodies. Local
`#/...` refs are resolved with a depth cap and cycle detection. Every name,
path, and summary is untrusted data, emitted only as inert text.

Sources (auto-detected; one diagram per spec file):
  openapi   OpenAPI 3.0 / 3.1, YAML or JSON
  swagger   Swagger 2.0, YAML or JSON
  asyncapi  AsyncAPI 2.x and 3.x, YAML or JSON

Views:
  architecture (default)  OpenAPI: the API as a container of tag groups (or
                          path groups, marked inferred) with their operations,
                          security schemes, callbacks, webhooks, and links.
                          AsyncAPI: the application, its servers, channels,
                          and send / receive edges.
  sequence                A call flow: OpenAPI links and callbacks in order
                          (exit 2 when the spec has neither); AsyncAPI
                          operations in declared order.

Usage:
    python3 api_extract.py <file-or-dir> [--view architecture|sequence]
                           [--diagram N|all] [--json] [--max-rows N] [--out PATH]

Exit codes: 0 success, 2 unreadable, unsupported, malformed, or over limits.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import import_ir as ir  # noqa: E402  (sibling module; -I drops the script dir)

SUPPORTED = "OpenAPI 3.x, Swagger 2.0, AsyncAPI 2.x/3.x (YAML or JSON)"
METHODS = ("get", "put", "post", "delete", "options", "head", "patch", "trace")
MAX_REF_DEPTH = 32
MAX_REF_RESOLUTIONS = 20000
MAX_SCAN_NODES = 500000
MAX_OPS_LISTED = 12
SPEC_KEY = re.compile(r"""^\s*["']?(openapi|swagger|asyncapi)["']?\s*:""", re.M)


class Spec:
    """A parsed document plus bounded local `$ref` resolution."""

    def __init__(self, root: dict, rel: str, diagram: ir.Diagram) -> None:
        self.root = root
        self.rel = rel
        self.diagram = diagram
        self.resolutions = 0
        self.cycles: set[str] = set()

    def deref(self, value: Any) -> Any:
        seen: list[str] = []
        while isinstance(value, dict) and isinstance(value.get("$ref"), str):
            ref = value["$ref"]
            if not ref.startswith("#"):
                return {}  # remote / file refs are listed once by scan_refs()
            if ref in seen:
                if ref not in self.cycles:
                    self.cycles.add(ref)
                    self.diagram.discarded["cyclic_refs"] += 1
                    self.diagram.notes.append(f"cyclic $ref not expanded: {ir.clean(ref, 100)}")
                return {}
            if len(seen) >= MAX_REF_DEPTH:
                self.diagram.notes.append(f"$ref chain deeper than {MAX_REF_DEPTH}: {ir.clean(ref, 100)}")
                return {}
            self.resolutions += 1
            if self.resolutions > MAX_REF_RESOLUTIONS:
                ir.fail(f"{self.rel}: more than {MAX_REF_RESOLUTIONS} $ref resolutions")
            seen.append(ref)
            value = self.pointer(ref)
            if value is None:
                self.diagram.notes.append(f"local $ref has no target: {ir.clean(ref, 100)}")
                return {}
        return value

    def pointer(self, ref: str) -> Any:
        node: Any = self.root
        for part in ref[1:].split("/")[1:] if ref.startswith("#/") else []:
            part = part.replace("~1", "/").replace("~0", "~")
            if isinstance(node, dict):
                node = node.get(part)
            elif isinstance(node, list) and part.isdigit() and int(part) < len(node):
                node = node[int(part)]
            else:
                return None
        return node if ref.startswith("#/") or ref == "#" else None

    def scan_refs(self) -> None:
        """List every non-local $ref once; nothing is fetched."""
        remote: list[str] = []
        stack: list[Any] = [self.root]
        visited = 0
        while stack:
            node = stack.pop()
            visited += 1
            if visited > MAX_SCAN_NODES:
                ir.fail(f"{self.rel}: document has more than {MAX_SCAN_NODES} values")
            if isinstance(node, dict):
                ref = node.get("$ref")
                if isinstance(ref, str) and not ref.startswith("#"):
                    remote.append(ref)
                stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(node)
        unique = sorted(set(remote))
        self.diagram.discarded["includes_not_followed"] = len(unique)
        for ref in unique[:20]:
            self.diagram.notes.append(f"remote $ref not fetched: {_scrub_url(self.diagram, ref)}")
        if len(unique) > 20:
            self.diagram.notes.append(f"+{len(unique) - 20} more remote $refs not fetched")


def _scrub_url(diagram: ir.Diagram, value: Any) -> str:
    """URL as inert text with credentials and query strings removed."""
    text = ir.clean(value, 200)
    scrubbed = re.sub(r"(//)[^/@\s]*@", r"\1", text)
    scrubbed = re.sub(r"^[^/@\s:]+:[^/@\s]*@", "", scrubbed)  # AsyncAPI 3 `host` has no scheme
    scrubbed = re.sub(r"\?[^#\s]*", "", scrubbed)
    if scrubbed != text:
        diagram.discarded["secret_values_withheld"] += 1
    return scrubbed[:120]


def _servers(spec: Spec) -> list[str]:
    root = spec.root
    out: list[str] = []
    if "swagger" in root:
        host = root.get("host")
        if isinstance(host, str):
            schemes = [s for s in ir.l(root.get("schemes")) if isinstance(s, str)] or ["https"]
            base = root.get("basePath") if isinstance(root.get("basePath"), str) else ""
            out = [_scrub_url(spec.diagram, f"{schemes[0]}://{host}{base}")]
    else:
        servers = root.get("servers")
        entries = servers.values() if isinstance(servers, dict) else ir.l(servers)
        for server in list(entries)[:8]:
            server = spec.deref(server)
            server = ir.d(server)
            url = server.get("url") or server.get("host")
            if isinstance(url, str):
                protocol = server.get("protocol")
                text = _scrub_url(spec.diagram, url)
                out.append(f"{text} ({ir.clean(protocol, 20)})" if isinstance(protocol, str) else text)
    if any("{" in s for s in out):
        spec.diagram.notes.append("server URL variables kept as templates; defaults not read")
    return out


def _security_schemes(spec: Spec) -> dict[str, dict]:
    root = spec.root
    schemes = ir.d(ir.d(root.get("components")).get("securitySchemes")) or ir.d(root.get("securityDefinitions"))
    return {str(k): ir.d(spec.deref(v)) for k, v in list(schemes.items())[:20]}


def _scheme_label(scheme: dict) -> str:
    kind = ir.clean(scheme.get("type"), 30) or "scheme"
    if kind == "http" and scheme.get("scheme"):
        return f"http {ir.clean(scheme['scheme'], 20)}"
    if kind == "apiKey" and scheme.get("in"):
        return f"apiKey in {ir.clean(scheme['in'], 20)}"
    if kind == "oauth2":
        flows = list(ir.d(scheme.get("flows"))) or [ir.clean(scheme.get("flow"), 30)]
        return "oauth2 " + ", ".join(ir.clean(f, 30) for f in flows if f)
    return kind


def _operations(spec: Spec) -> list[dict]:
    ops: list[dict] = []
    for path, item in list(ir.d(spec.root.get("paths")).items()):
        item = ir.d(spec.deref(item))
        for method in METHODS:
            op = item.get(method)
            if not isinstance(op, dict):
                continue
            op = ir.d(spec.deref(op))
            tags = [t for t in ir.l(op.get("tags")) if isinstance(t, str)]
            segment = next((s for s in str(path).split("/") if s and not s.startswith("{")), "root")
            ops.append({
                "path": ir.clean(path, 100),
                "method": method.upper(),
                "id": ir.clean(op.get("operationId"), 80),
                "summary": ir.clean(op.get("summary"), 80),
                "group": ir.clean(tags[0] if tags else segment, 60),
                "tagged": bool(tags),
                "op": op,
                "security": op.get("security", spec.root.get("security")),
            })
            if len(ops) > ir.MAX_EDGES:
                ir.fail(f"{spec.rel}: more than {ir.MAX_EDGES} operations")
    return ops


def _links(spec: Spec, op: dict, by_ref: dict[str, dict]) -> list[tuple[str, dict | None, str]]:
    """(link name, target operation or None, status) for every response link."""
    found: list[tuple[str, dict | None, str]] = []
    for status, response in list(ir.d(op["op"].get("responses")).items()):
        response = ir.d(spec.deref(response))
        for name, link in list(ir.d(response.get("links")).items()):
            link = ir.d(spec.deref(link))
            target = None
            if isinstance(link.get("operationId"), str):
                target = by_ref.get(link["operationId"])
            elif isinstance(link.get("operationRef"), str):
                ref = link["operationRef"]
                target = by_ref.get(ref) if ref.startswith("#") else None
                if not ref.startswith("#"):
                    spec.diagram.notes.append(f"link {ir.clean(name, 40)}: remote operationRef not followed")
            if target is None:
                spec.diagram.notes.append(f"link {ir.clean(name, 40)}: target operation not found in this spec")
            found.append((ir.clean(name, 40), target, ir.clean(status, 10)))
    return found


def _callbacks(spec: Spec, op: dict) -> list[tuple[str, str, list[str]]]:
    found: list[tuple[str, str, list[str]]] = []
    for name, callback in list(ir.d(op["op"].get("callbacks")).items()):
        callback = ir.d(spec.deref(callback))
        for expression, item in list(callback.items())[:4]:
            item = ir.d(spec.deref(item))
            methods = [m.upper() for m in METHODS if isinstance(item.get(m), dict)]
            found.append((ir.clean(name, 40), ir.clean(expression, 100), methods))
    return found


def _index_ops(ops: list[dict]) -> dict[str, dict]:
    by_ref: dict[str, dict] = {}
    for op in ops:
        if op["id"]:
            by_ref[op["id"]] = op
        pointer = "#/paths/" + op["path"].replace("~", "~0").replace("/", "~1") + "/" + op["method"].lower()
        by_ref[pointer] = op
    return by_ref


def _op_text(op: dict) -> str:
    return f"{op['method']} {op['path']}"


def build_openapi(spec: Spec, kind: str) -> None:
    diagram = spec.diagram
    root = spec.root
    info = ir.d(root.get("info"))
    title = ir.clean(info.get("title"), 80) or "API"
    diagram.meta["spec"] = f"{kind} {ir.clean(root.get(kind), 20)}"
    diagram.meta["api"] = title
    if info.get("version") is not None:
        diagram.meta["version"] = ir.clean(info.get("version"), 30)
    servers = _servers(spec)
    if servers:
        diagram.meta["servers"] = servers
    ops = _operations(spec)
    by_ref = _index_ops(ops)
    schemes = _security_schemes(spec)

    diagram.add_node("api", title, "rect", None, True, {"evidence": "verified", "operations": len(ops)})
    groups: dict[str, list[dict]] = {}
    for op in ops:
        groups.setdefault(op["group"], []).append(op)
    for group, members in groups.items():
        listed = [_op_text(o) for o in members[:MAX_OPS_LISTED]]
        if len(members) > MAX_OPS_LISTED:
            listed.append(f"+{len(members) - MAX_OPS_LISTED} more")
        tagged = all(o["tagged"] for o in members)
        diagram.add_node(f"group:{group}", group, "rect", "api", False, {
            "evidence": "verified" if tagged else "inferred",
            "grouped_by": "tag" if tagged else "first path segment",
            "operations": listed,
        })
    for name, scheme in schemes.items():
        diagram.add_node(f"auth:{name}", ir.clean(name, 60), "hexagon", None, False,
                         {"evidence": "verified", "scheme": _scheme_label(scheme)})
    for op in ops:
        source = f"group:{op['group']}"
        for requirement in ir.l(op["security"]):
            for name in ir.d(requirement):
                if str(name) in schemes:
                    diagram.link(source, f"auth:{name}", "secured by")
        for name, target, status in _links(spec, op, by_ref):
            if target and target["group"] != op["group"]:
                diagram.link(source, f"group:{target['group']}", f"link: {name}")
        for name, expression, methods in _callbacks(spec, op):
            node = f"callback:{name}"
            diagram.add_node(node, f"{name} callback", "rect", None, False, {
                "evidence": "verified", "url_expression": expression, "methods": methods or ["?"]})
            diagram.link(source, node, "callback")
    for name, item in list(ir.d(root.get("webhooks")).items())[:40]:
        item = ir.d(spec.deref(item))
        methods = [m.upper() for m in METHODS if isinstance(item.get(m), dict)]
        node = f"webhook:{ir.clean(name, 60)}"
        diagram.add_node(node, f"{ir.clean(name, 60)} webhook", "rect", None, False,
                         {"evidence": "verified", "methods": methods or ["?"]})
        diagram.link("api", node, "webhook")
    if not ops and not ir.d(root.get("webhooks")):
        diagram.notes.append("spec declares no operations")
    diagram.notes.append("descriptions, examples, defaults, and schema bodies are not read out")
    candidates = ["architecture", "dependency"]
    if any(n.id.startswith("callback:") for n in diagram.nodes) or any("link:" in e.label for e in diagram.edges):
        candidates.append("sequence")
    diagram.meta["type_candidates"] = candidates


def sequence_openapi(spec: Spec, kind: str) -> None:
    diagram = spec.diagram
    root = spec.root
    title = ir.clean(ir.d(root.get("info")).get("title"), 80) or "API"
    diagram.meta["spec"] = f"{kind} {ir.clean(root.get(kind), 20)}"
    diagram.meta["api"] = title
    ops = _operations(spec)
    by_ref = _index_ops(ops)
    messages: list[tuple[str, str, str, str, str]] = []
    receivers: list[str] = []
    for op in ops:
        links = [(n, t, s) for n, t, s in _links(spec, op, by_ref) if t is not None]
        callbacks = _callbacks(spec, op)
        if not links and not callbacks:
            continue
        messages.append(("client", "api", _op_text(op), "verified", "solid"))
        for name, target, status in links:
            messages.append(("api", "client", f"{status} · link {name}", "verified", "dashed"))
            messages.append(("client", "api", _op_text(target), "verified", "solid"))
        for name, expression, methods in callbacks:
            receiver = f"callback:{name}"
            if receiver not in receivers:
                receivers.append(receiver)
            label = f"{'/'.join(methods) or 'call'} {name} → {expression}"
            messages.append(("api", receiver, label, "verified", "solid"))
    if not messages:
        ir.fail(f"{spec.rel}: --view sequence needs response links or callbacks, and this spec has none "
                "(use the default architecture view)")
    diagram.add_node("client", "Client", "actor", None, False,
                     {"evidence": "inferred", "role": "caller implied by the spec"})
    diagram.add_node("api", title, "rect", None, False, {"evidence": "verified"})
    for receiver in receivers:
        diagram.add_node(receiver, receiver.split(":", 1)[1] + " receiver", "rect", None, False,
                         {"evidence": "verified"})
    _append_messages(diagram, messages)
    diagram.meta["type_candidates"] = ["sequence"]


def _append_messages(diagram: ir.Diagram, messages: list[tuple[str, str, str, str, str]]) -> None:
    """Sequence messages repeat between the same pair, so they bypass Diagram.link's de-duplication."""
    if len(messages) > ir.MAX_EDGES:
        ir.fail(f"more than {ir.MAX_EDGES} sequence messages")
    for source, target, label, evidence, style in messages:
        number = len(diagram.edges) + 1
        diagram.edges.append(ir.Edge(id=f"m{number}", source=source, target=target, label=ir.clean(label, 100),
                                     style=style, order=number, data={"evidence": evidence}))


def _asyncapi_channels(spec: Spec) -> dict[str, dict]:
    return {str(k): ir.d(spec.deref(v)) for k, v in ir.d(spec.root.get("channels")).items()}


def _message_names(spec: Spec, value: Any) -> list[str]:
    """Message names from an AsyncAPI message, oneOf list, or messages map; never the payload."""
    names: list[str] = []
    candidates: list[Any] = []
    if isinstance(value, dict) and isinstance(value.get("oneOf"), list):
        candidates = value["oneOf"]
    elif isinstance(value, list):
        candidates = value
    elif isinstance(value, dict) and value and all(isinstance(v, dict) for v in value.values()) \
            and "payload" not in value and "$ref" not in value and "name" not in value:
        candidates = list(value.values())
    elif value is not None:
        candidates = [value]
    for item in candidates[:8]:
        ref = item.get("$ref") if isinstance(item, dict) else None
        resolved = ir.d(spec.deref(item))
        name = resolved.get("name") or resolved.get("messageId") or resolved.get("title")
        if not name and isinstance(ref, str):
            name = ref.rsplit("/", 1)[-1]
        if name:
            names.append(ir.clean(name, 60))
    return names


def _asyncapi_flows(spec: Spec, channels: dict[str, dict]) -> list[tuple[str, str, str, str]]:
    """(direction send|receive, channel key, operation id, message names) in declared order."""
    flows: list[tuple[str, str, str, str]] = []
    version = str(spec.root.get("asyncapi", ""))
    if version.startswith("2"):
        for key, channel in channels.items():
            for verb, direction in (("subscribe", "send"), ("publish", "receive")):
                op = channel.get(verb)
                if isinstance(op, dict):
                    op = ir.d(spec.deref(op))
                    messages = ", ".join(_message_names(spec, op.get("message")))
                    flows.append((direction, key, ir.clean(op.get("operationId"), 60), messages))
        return flows
    by_pointer = {"#/channels/" + k.replace("~", "~0").replace("/", "~1"): k for k in channels}
    for op_id, op in ir.d(spec.root.get("operations")).items():
        op = ir.d(spec.deref(op))
        action = op.get("action")
        channel_ref = ir.d(op.get("channel")).get("$ref")
        key = by_pointer.get(channel_ref) if isinstance(channel_ref, str) else None
        if action not in ("send", "receive") or key is None:
            spec.diagram.notes.append(f"operation {ir.clean(op_id, 40)}: no local channel or action, not drawn")
            continue
        messages = ", ".join(_message_names(spec, op.get("messages")) or
                             _message_names(spec, channels[key].get("messages")))
        flows.append((action, key, ir.clean(op_id, 60), messages))
    return flows


def _channel_label(key: str, channel: dict) -> str:
    address = channel.get("address")
    return ir.clean(address if isinstance(address, str) else key, 80)


def build_asyncapi(spec: Spec, view: str) -> None:
    diagram = spec.diagram
    root = spec.root
    info = ir.d(root.get("info"))
    title = ir.clean(info.get("title"), 80) or "Application"
    diagram.meta["spec"] = f"asyncapi {ir.clean(root.get('asyncapi'), 20)}"
    diagram.meta["application"] = title
    servers = _servers(spec)
    if servers:
        diagram.meta["servers"] = servers
    channels = _asyncapi_channels(spec)
    flows = _asyncapi_flows(spec, channels)
    diagram.add_node("app", title, "rect", None, False, {"evidence": "verified"})
    server_names = [str(k) for k in ir.d(root.get("servers"))]
    nest = len(server_names) == 1
    if nest:
        server = ir.d(spec.deref(ir.d(root.get("servers"))[server_names[0]]))
        diagram.add_node(f"server:{server_names[0]}", ir.clean(server_names[0], 60), "rect", None, True, {
            "evidence": "verified", "protocol": ir.clean(server.get("protocol"), 20)})
    used = {key for _, key, _, _ in flows}
    for key, channel in channels.items():
        if view == "sequence" and key not in used:
            continue
        parent = f"server:{server_names[0]}" if nest else None
        messages = _message_names(spec, channel.get("messages"))
        data: dict[str, Any] = {"evidence": "verified"}
        if messages:
            data["messages"] = messages
        diagram.add_node(f"channel:{key}", _channel_label(key, channel), "queue", parent, False, data)
    if view == "sequence":
        if not flows:
            ir.fail(f"{spec.rel}: --view sequence needs operations, and this spec has none")
        messages = []
        for direction, key, op_id, names in flows:
            label = " · ".join(x for x in (op_id, names) if x) or direction
            pair = ("app", f"channel:{key}") if direction == "send" else (f"channel:{key}", "app")
            messages.append((*pair, f"{direction} {label}", "verified", "solid"))
        _append_messages(diagram, messages)
        diagram.meta["type_candidates"] = ["sequence"]
        diagram.notes.append("AsyncAPI documents one application; other producers and consumers are not named")
        return
    for direction, key, op_id, names in flows:
        label = f"{direction}" + (f" {names}" if names else "")
        if direction == "send":
            diagram.link("app", f"channel:{key}", label)
        else:
            diagram.link(f"channel:{key}", "app", label)
    if nest:
        diagram.notes.append("channels are nested under the only server declared")
    diagram.notes.append("payload schemas, bindings, and examples are not read out")
    diagram.meta["type_candidates"] = ["architecture", "data-flow"]


def load(file: Path, rel: str, direct: bool) -> dict | None:
    text = ir.read_bounded(file, rel)
    if file.suffix.lower() == ".json" or text.lstrip().startswith("{"):
        try:
            doc = json.loads(text)
        except json.JSONDecodeError as error:
            if not direct:
                return None
            ir.fail(f"{rel}: invalid JSON at line {error.lineno}")
    else:
        docs = ir.parse_yaml_documents(text, rel)
        doc = docs[0] if docs else None
    if not isinstance(doc, dict) or not any(k in doc for k in ("openapi", "swagger", "asyncapi")):
        if direct:
            ir.fail(f"{rel}: no openapi, swagger, or asyncapi key (supported: {SUPPORTED})")
        return None
    return doc


def build(doc: dict, rel: str, index: int, view: str) -> ir.Diagram:
    kind = next(k for k in ("asyncapi", "openapi", "swagger") if k in doc)
    version = str(doc.get(kind, ""))
    if kind == "openapi" and not version.startswith("3"):
        ir.fail(f"{rel}: openapi {ir.clean(version, 20)} is not 3.x")
    if kind == "swagger" and not version.startswith("2"):
        ir.fail(f"{rel}: swagger {ir.clean(version, 20)} is not 2.0")
    if kind == "asyncapi" and not version[:1] in ("2", "3"):
        ir.fail(f"{rel}: asyncapi {ir.clean(version, 20)} is not 2.x or 3.x")
    diagram = ir.Diagram(index=index, kind=kind if view == "architecture" else f"{kind}-sequence",
                         direction="LR" if view == "architecture" else "TB")
    diagram.discarded = {"secret_values_withheld": 0, "includes_not_followed": 0, "cyclic_refs": 0}
    diagram.meta["file"] = ir.clean(rel, 200)
    spec = Spec(doc, rel, diagram)
    spec.scan_refs()
    if kind == "asyncapi":
        build_asyncapi(spec, view)
    elif view == "sequence":
        sequence_openapi(spec, kind)
    else:
        build_openapi(spec, kind)
    ir.finalize(diagram)
    return diagram


def collect(path: Path, view: str) -> list[ir.Diagram]:
    if not path.exists():
        ir.fail(f"{path}: no such file or directory")
    if path.is_file():
        if ir.SECRET_FILE.search(path.name):
            ir.fail(f"{path.name}: refusing to read a secret file")
        files, root, direct = [path], path.parent, True
    else:
        files, _ = ir.walk(path, lambda p: p.suffix.lower() in (".yaml", ".yml", ".json"))
        root, direct = path, False
    docs: list[tuple[str, dict]] = []
    total = 0
    for file in files:
        rel = file.name if direct else file.relative_to(root).as_posix()
        if not direct:
            try:
                with file.open("rb") as head:
                    if not SPEC_KEY.search(head.read(4096).decode("utf-8", "replace")):
                        continue
            except OSError:
                continue
        total += file.stat().st_size
        if total > ir.MAX_TOTAL_BYTES:
            ir.fail(f"input exceeds {ir.MAX_TOTAL_BYTES // (1024 * 1024)} MiB in total")
        try:
            doc = load(file, rel, direct)
        except ir.ExtractError:
            if direct:
                raise
            doc = None
        if doc is not None:
            docs.append((rel, doc))
    if not docs:
        ir.fail(f"no API specifications found (supported: {SUPPORTED})")
    return [build(doc, rel, i, view) for i, (rel, doc) in enumerate(docs)]


def _run(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("path", help="a spec file, or a directory to search for specs")
    parser.add_argument("--view", default="architecture", choices=("architecture", "sequence"),
                        help="architecture (default) or a sequence call flow")
    parser.add_argument("--diagram", help="diagram index or 'all' (default: first spec)")
    parser.add_argument("--json", action="store_true", help="emit the full IR as JSON")
    parser.add_argument("--max-rows", type=int, default=40, help="rows per table in the digest (default 40)")
    parser.add_argument("--out", help="write to this path instead of stdout")
    args = parser.parse_args(argv)
    if args.max_rows < 1:
        ir.fail("--max-rows must be at least 1")
    path = Path(args.path)
    diagrams = collect(path, args.view)
    selected = ir.select_diagrams(diagrams, args.diagram)
    output = (ir.to_json(path, diagrams, selected) if args.json
              else ir.digest("API IR", path, diagrams, selected, args.max_rows))
    ir.emit(output, args.out)
    return 0


def main(argv: list[str] | None = None) -> int:
    return ir.guarded("api_extract", lambda: _run(argv))


if __name__ == "__main__":
    ir.configure_stdout_utf8()
    raise SystemExit(main())
