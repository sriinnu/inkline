#!/usr/bin/env python3
"""Extract a normalized intermediate representation (IR) from a BPMN 2.0 XML file.

Trust boundary: this program parses bounded XML. It never runs a process
engine, never evaluates a condition expression or a script task, never
resolves an import, a DTD, an entity, or a URL, and never fetches anything.
`<!DOCTYPE` and `<!ENTITY` are refused before parsing, so XXE and
entity-expansion ("billion laughs") inputs exit 2. Element names,
documentation, and condition text are untrusted data emitted only as inert
text. Script bodies are counted and never emitted.

Mapping:
- Each collaboration becomes one diagram: participants are pool containers,
  lanes (including nested lane sets) are lane containers, and message flows
  join them. Each process that no collaboration references is a diagram too.
- Tasks, events (start / intermediate / boundary / end, with their trigger),
  gateways, sub-processes (containers), call activities, data objects, and
  data stores become nodes; sequence flows, message flows (dashed), and data
  associations (dotted) become edges. Text annotations become notes.
- Lanes or two or more pools route to swimlane; otherwise flowchart.
- Diagram interchange (BPMNDiagram coordinates), extension elements,
  documentation, and scripts are discarded and counted.

Usage:
    python3 bpmn_extract.py <file.bpmn> [--diagram N|all] [--json]
                            [--max-rows N] [--out PATH]

Exit codes: 0 success, 2 unreadable, malformed, unsafe, or over limits.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, NoReturn

MAX_SOURCE_BYTES = 8 * 1024 * 1024
MAX_XML_DEPTH = 64
MAX_XML_ELEMENTS = 200_000
MAX_NODES = 2000
MAX_EDGES = 5000
MAX_LABEL_CHARS = 2000
BUDGETS = {"swimlane": (14, 18), "flowchart": (12, 16)}

BPMN_NS = "http://www.omg.org/spec/BPMN/20100524/MODEL"
DI_NAMESPACES = {
    "http://www.omg.org/spec/BPMN/20100524/DI",
    "http://www.omg.org/spec/DD/20100524/DI",
    "http://www.omg.org/spec/DD/20100524/DC",
}
TASKS = {
    "task", "userTask", "serviceTask", "scriptTask", "manualTask", "businessRuleTask",
    "sendTask", "receiveTask", "callActivity",
}
EVENTS = {
    "startEvent": "start", "endEvent": "end", "intermediateCatchEvent": "intermediate catch",
    "intermediateThrowEvent": "intermediate throw", "boundaryEvent": "boundary",
}
GATEWAYS = {
    "exclusiveGateway": "exclusive", "parallelGateway": "parallel", "inclusiveGateway": "inclusive",
    "eventBasedGateway": "event-based", "complexGateway": "complex",
}
SUBPROCESSES = {"subProcess": "sub-process", "transaction": "transaction", "adHocSubProcess": "ad-hoc sub-process"}
DATA = {"dataObjectReference": "data object", "dataStoreReference": "data store", "dataObject": None,
        "dataInput": "data input", "dataOutput": "data output"}
TRIGGERS = {
    "messageEventDefinition": "message", "timerEventDefinition": "timer", "errorEventDefinition": "error",
    "signalEventDefinition": "signal", "escalationEventDefinition": "escalation",
    "compensateEventDefinition": "compensation", "conditionalEventDefinition": "conditional",
    "linkEventDefinition": "link", "terminateEventDefinition": "terminate", "cancelEventDefinition": "cancel",
}
# Children of flow elements that carry no drawable structure.
STRUCTURAL_IGNORED = {
    "incoming", "outgoing", "laneSet", "lane", "flowNodeRef", "childLaneSet", "ioSpecification",
    "inputSet", "outputSet", "property", "dataInputAssociation", "dataOutputAssociation",
    "conditionExpression", "documentation", "extensionElements", "script", "multiInstanceLoopCharacteristics",
    "standardLoopCharacteristics", "sourceRef", "targetRef", "assignment", "dataState", "text",
    "participantMultiplicity", "loopCardinality", "completionCondition", "inputDataItem", "outputDataItem",
}
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def _configure_stdout_utf8() -> None:
    """Emit digests as UTF-8 even when Windows selects a legacy codepage."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors="strict")


class ExtractError(Exception):
    """An input the extractor refuses. `main()` reports it and exits 2."""


def _fail(message: str) -> NoReturn:
    raise ExtractError(message)


def _clean(value: Any) -> str:
    text = CONTROL_CHARS.sub("", str(value or "")).replace("\r\n", "\n").replace("\r", "\n")
    text = "\n".join(" ".join(part.split()) for part in text.split("\n")).strip()
    return text if len(text) <= MAX_LABEL_CHARS else text[:MAX_LABEL_CHARS] + "…"


def _local(tag: str) -> tuple[str, str]:
    if tag.startswith("{"):
        namespace, _, name = tag[1:].partition("}")
        return namespace, name
    return "", tag


@dataclass
class Node:
    id: str
    label: str = ""
    shape: str = "task"
    parent: str | None = None
    depth: int = 0
    container: bool = False
    children: list[str] = field(default_factory=list)
    fields: list[str] = field(default_factory=list)
    in_degree: int = 0
    out_degree: int = 0


@dataclass
class Edge:
    id: str
    source: str
    target: str
    label: str = ""
    kind: str = "sequence"  # sequence, message, data, association
    style: str = "solid"
    flags: list[str] = field(default_factory=list)


@dataclass
class Diagram:
    index: int
    kind: str  # collaboration or process
    source_id: str
    title: str = ""
    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    meta: dict[str, str] = field(default_factory=dict)
    lanes: int = 0
    pools: int = 0
    dangling: int = 0

    @property
    def node_map(self) -> dict[str, Node]:
        return {node.id: node for node in self.nodes}


@dataclass
class Ledger:
    discarded: dict[str, int] = field(
        default_factory=lambda: {
            "diagram_interchange": 0,
            "documentation": 0,
            "scripts": 0,
            "extension_elements": 0,
            "unsupported_elements": 0,
        }
    )
    unsupported: dict[str, int] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# Safe loading
# --------------------------------------------------------------------------- #


def _read_bounded(path: Path) -> bytes:
    try:
        with path.open("rb") as source:
            data = source.read(MAX_SOURCE_BYTES + 1)
    except OSError as error:
        _fail(f"{path}: {error.strerror or 'cannot read'}")
    if len(data) > MAX_SOURCE_BYTES:
        _fail(f"source exceeds the {MAX_SOURCE_BYTES // (1024 * 1024)} MiB limit")
    return data


def _reject_unsafe_xml(data: bytes) -> str:
    """Accept UTF-8 only so the DTD check below cannot be dodged with another encoding."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\x00" in data[:200]:
        _fail("BPMN must be UTF-8 (UTF-16 input is refused)")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        _fail("BPMN is not valid UTF-8")
    declaration = re.match(r"\s*<\?xml[^>]*?encoding\s*=\s*[\"']([^\"']+)[\"']", text)
    if declaration and declaration.group(1).lower().replace("_", "-") not in {"utf-8", "utf8", "us-ascii", "ascii"}:
        _fail(f"declared encoding {declaration.group(1)[:20]!r} is refused; BPMN must be UTF-8")
    lowered = text.lower()
    if "<!doctype" in lowered or "<!entity" in lowered:
        _fail("DOCTYPE/ENTITY declarations are refused (XXE and entity expansion)")
    return text


def _parse(text: str) -> ET.Element:
    count = 0
    depth = 0
    root: ET.Element | None = None
    try:
        parser = ET.XMLPullParser(events=("start", "end"))
        parser.feed(text)
        parser.close()
        for event, element in parser.read_events():
            if event == "start":
                count += 1
                depth += 1
                if root is None:
                    root = element
                if depth > MAX_XML_DEPTH:
                    _fail(f"XML nested deeper than {MAX_XML_DEPTH}")
                if count > MAX_XML_ELEMENTS:
                    _fail(f"XML has more than {MAX_XML_ELEMENTS} elements")
            else:
                depth -= 1
    except ET.ParseError as error:
        line = getattr(error, "position", (0, 0))[0]
        _fail(f"malformed XML (line {line})")
    if root is None:
        _fail("empty XML document")
    return root


# --------------------------------------------------------------------------- #
# BPMN model -> diagrams
# --------------------------------------------------------------------------- #


def _text_of(element: ET.Element) -> str:
    return _clean("".join(element.itertext()))


def _children(element: ET.Element, name: str) -> list[ET.Element]:
    return [child for child in element if _local(child.tag) == (BPMN_NS, name)]


class Builder:
    def __init__(self, root: ET.Element, ledger: Ledger) -> None:
        self.root = root
        self.ledger = ledger
        self.processes = {item.get("id", ""): item for item in _children(root, "process")}
        self.messages = {item.get("id", ""): _clean(item.get("name")) for item in _children(root, "message")}
        self.data_objects: dict[str, str] = {}
        self.annotations: dict[str, str] = {}
        self.count_discards()

    def count_discards(self) -> None:
        for element in self.root.iter():
            namespace, name = _local(element.tag)
            if namespace in DI_NAMESPACES and name in {"BPMNShape", "BPMNEdge"}:
                self.ledger.discarded["diagram_interchange"] += 1
            elif namespace == BPMN_NS and name == "documentation":
                self.ledger.discarded["documentation"] += 1
            elif namespace == BPMN_NS and name == "script":
                self.ledger.discarded["scripts"] += 1
            elif namespace == BPMN_NS and name == "extensionElements":
                self.ledger.discarded["extension_elements"] += 1
            elif namespace == BPMN_NS and name == "textAnnotation":
                self.annotations[element.get("id", "")] = "".join(_text_of(item) for item in _children(element, "text"))
            elif namespace == BPMN_NS and name == "dataObject":
                self.data_objects[element.get("id", "")] = _clean(element.get("name"))
            elif namespace == BPMN_NS and name == "import":
                self.ledger.notes.append(f"import {_clean(element.get('location'))[:120]} — not followed")

    def diagrams(self) -> list[Diagram]:
        diagrams: list[Diagram] = []
        referenced: set[str] = set()
        for collaboration in _children(self.root, "collaboration"):
            diagram = Diagram(index=len(diagrams), kind="collaboration", source_id=_clean(collaboration.get("id")),
                              title=_clean(collaboration.get("name")))
            self.collaboration(diagram, collaboration, referenced)
            diagrams.append(diagram)
        for process_id, process in self.processes.items():
            if process_id in referenced:
                continue
            diagram = Diagram(index=len(diagrams), kind="process", source_id=_clean(process_id),
                              title=_clean(process.get("name")))
            self.process(diagram, process, None)
            self.finish(diagram)
            diagrams.append(diagram)
        if not diagrams:
            _fail("no process or collaboration found")
        return diagrams

    # -- structure -------------------------------------------------------- #

    def add(self, diagram: Diagram, node: Node, seen: dict[str, Node]) -> Node:
        if len(diagram.nodes) >= MAX_NODES:
            _fail(f"node limit exceeded (max {MAX_NODES})")
        if not node.id:
            _fail("flow element without an id")
        if node.id in seen:
            _fail(f"duplicate element id {node.id[:60]!r}")
        seen[node.id] = node
        diagram.nodes.append(node)
        return node

    def collaboration(self, diagram: Diagram, collaboration: ET.Element, referenced: set[str]) -> None:
        seen: dict[str, Node] = {}
        diagram._seen = seen  # type: ignore[attr-defined]
        for participant in _children(collaboration, "participant"):
            pool_id = _clean(participant.get("id"))
            process_id = participant.get("processRef", "")
            process = self.processes.get(process_id)
            fields = ["element: pool"]
            if process is None:
                fields.append("black box" if not process_id else f"process {process_id[:60]} missing")
            label = _clean(participant.get("name")) or (_clean(process.get("name")) if process is not None else "") or pool_id
            self.add(diagram, Node(id=pool_id, label=label, shape="pool", container=process is not None, fields=fields), seen)
            diagram.pools += 1
            if process is not None:
                referenced.add(process_id)
                self.process(diagram, process, pool_id)
        for flow in _children(collaboration, "messageFlow"):
            self.edge(diagram, flow, "message")
        for association in _children(collaboration, "association"):
            self.edge(diagram, association, "association")
        for annotation in _children(collaboration, "textAnnotation"):
            self.annotation(diagram, annotation)
        for child in collaboration:
            namespace, name = _local(child.tag)
            if namespace == BPMN_NS and name not in {"participant", "messageFlow", "association", "textAnnotation",
                                                     "documentation", "extensionElements", "group"}:
                self.unsupported(name)
        self.finish(diagram)

    def process(self, diagram: Diagram, process: ET.Element, pool: str | None) -> None:
        seen: dict[str, Node] = getattr(diagram, "_seen", None) or {}
        diagram._seen = seen  # type: ignore[attr-defined]
        lane_of: dict[str, str] = {}
        for lane_set in _children(process, "laneSet"):
            self.lanes(diagram, lane_set, pool, lane_of, seen, 0)
        self.flow_elements(diagram, process, pool, lane_of, seen)

    def lanes(self, diagram: Diagram, lane_set: ET.Element, parent: str | None, lane_of: dict[str, str],
              seen: dict[str, Node], depth: int) -> None:
        if depth > 16:
            _fail("lanes nested deeper than 16")
        for lane in _children(lane_set, "lane"):
            lane_id = _clean(lane.get("id"))
            self.add(diagram, Node(id=lane_id, label=_clean(lane.get("name")) or lane_id, shape="lane",
                                   parent=parent, container=True, fields=["element: lane"]), seen)
            diagram.lanes += 1
            for reference in _children(lane, "flowNodeRef"):
                lane_of[_clean(reference.text)] = lane_id
            for child_set in _children(lane, "childLaneSet"):
                self.lanes(diagram, child_set, lane_id, lane_of, seen, depth + 1)

    def flow_elements(self, diagram: Diagram, scope: ET.Element, parent: str | None, lane_of: dict[str, str],
                      seen: dict[str, Node]) -> None:
        flows: list[tuple[ET.Element, str]] = []
        for child in scope:
            namespace, name = _local(child.tag)
            if namespace != BPMN_NS:
                if namespace not in DI_NAMESPACES:
                    self.ledger.discarded["extension_elements"] += 1
                continue
            element_id = _clean(child.get("id"))
            owner = lane_of.get(element_id, parent)
            label = _clean(child.get("name"))
            if name in TASKS:
                fields = [f"type: {name}"]
                if name == "callActivity" and child.get("calledElement"):
                    fields.append(f"calls: {_clean(child.get('calledElement'))[:120]}")
                if name == "scriptTask":
                    fields.append("script: omitted")
                fields += self.markers(child)
                self.add(diagram, Node(id=element_id, label=label or name, shape="task", parent=owner, fields=fields), seen)
            elif name in EVENTS:
                fields = [f"event: {EVENTS[name]}"]
                trigger = next((TRIGGERS[_local(item.tag)[1]] for item in child
                                if _local(item.tag)[0] == BPMN_NS and _local(item.tag)[1] in TRIGGERS), "")
                if trigger:
                    fields.append(f"trigger: {trigger}")
                if name == "boundaryEvent":
                    fields.append(f"attached to: {_clean(child.get('attachedToRef'))[:120]}")
                    if child.get("cancelActivity") == "false":
                        fields.append("non-interrupting")
                if name == "startEvent" and child.get("isInterrupting") == "false":
                    fields.append("non-interrupting")
                self.add(diagram, Node(id=element_id, label=label, shape="event", parent=owner, fields=fields), seen)
            elif name in GATEWAYS:
                fields = [f"gateway: {GATEWAYS[name]}"]
                if child.get("default"):
                    fields.append(f"default flow: {_clean(child.get('default'))[:120]}")
                self.add(diagram, Node(id=element_id, label=label, shape="gateway", parent=owner, fields=fields), seen)
            elif name in SUBPROCESSES:
                fields = [f"type: {SUBPROCESSES[name]}"] + self.markers(child)
                if child.get("triggeredByEvent") == "true":
                    fields.append("event sub-process")
                self.add(diagram, Node(id=element_id, label=label or SUBPROCESSES[name], shape="subprocess",
                                       parent=owner, container=True, fields=fields), seen)
                self.flow_elements(diagram, child, element_id, {}, seen)
            elif name in DATA:
                if DATA[name] is None:
                    continue  # the dataObject itself is drawn through its references
                fields = [f"data: {DATA[name]}"]
                if name == "dataObjectReference" and not label:
                    label = self.data_objects.get(child.get("dataObjectRef", ""), "")
                if child.get("isCollection") == "true":
                    fields.append("collection")
                self.add(diagram, Node(id=element_id, label=label or DATA[name], shape="store" if "store" in name.lower()
                                       else "document", parent=owner, fields=fields), seen)
            elif name == "sequenceFlow":
                flows.append((child, "sequence"))
            elif name == "association":
                flows.append((child, "association"))
            elif name == "textAnnotation":
                self.annotation(diagram, child)
            elif name in {"laneSet", "documentation", "extensionElements", "ioSpecification", "property",
                          "dataObject", "group", "category"}:
                continue
            else:
                self.unsupported(name)
            for association in child:
                association_name = _local(association.tag)[1]
                if _local(association.tag)[0] == BPMN_NS and association_name in {"dataInputAssociation", "dataOutputAssociation"}:
                    sources = [_clean(item.text) for item in _children(association, "sourceRef")]
                    targets = [_clean(item.text) for item in _children(association, "targetRef")]
                    if association_name == "dataInputAssociation":
                        pairs = [(source, element_id) for source in sources]
                    else:
                        pairs = [(element_id, target) for target in targets]
                    for source, target in pairs:
                        self.data_edge(diagram, source, target, _clean(association.get("id")))
        for flow, kind in flows:
            self.edge(diagram, flow, kind)

    def markers(self, element: ET.Element) -> list[str]:
        result = []
        for child in element:
            name = _local(child.tag)[1]
            if name == "multiInstanceLoopCharacteristics":
                result.append("multi-instance: " + ("sequential" if child.get("isSequential") == "true" else "parallel"))
            elif name == "standardLoopCharacteristics":
                result.append("loop")
        if element.get("isForCompensation") == "true":
            result.append("compensation")
        return result

    def annotation(self, diagram: Diagram, annotation: ET.Element) -> None:
        text = "".join(_text_of(item) for item in _children(annotation, "text"))
        if text and len(diagram.notes) < 60:
            diagram.notes.append(f"annotation {_clean(annotation.get('id'))[:60]}: {text[:300]}")

    def unsupported(self, name: str) -> None:
        self.ledger.discarded["unsupported_elements"] += 1
        self.ledger.unsupported[name] = self.ledger.unsupported.get(name, 0) + 1

    def edge(self, diagram: Diagram, flow: ET.Element, kind: str) -> None:
        if len(diagram.edges) >= MAX_EDGES:
            _fail(f"edge limit exceeded (max {MAX_EDGES})")
        source, target = _clean(flow.get("sourceRef")), _clean(flow.get("targetRef"))
        if kind == "association" and (source in self.annotations or target in self.annotations):
            # An annotation is a note, so its association names what the note is about.
            note, subject = (source, target) if source in self.annotations else (target, source)
            if len(diagram.notes) < 60:
                diagram.notes.append(f"annotation {note[:60]} is attached to {subject[:60]}")
            return
        label = _clean(flow.get("name"))
        flags: list[str] = []
        condition = _children(flow, "conditionExpression")
        if condition:
            flags.append("conditional")
            if not label:
                label = _text_of(condition[0])[:200]
        if kind == "message" and flow.get("messageRef"):
            message = self.messages.get(flow.get("messageRef", ""), "")
            label = label or message
        diagram.edges.append(Edge(
            id=_clean(flow.get("id")), source=source, target=target, label=label, kind=kind,
            style={"sequence": "solid", "message": "dashed", "association": "dotted"}[kind], flags=flags,
        ))

    def data_edge(self, diagram: Diagram, source: str, target: str, edge_id: str) -> None:
        if len(diagram.edges) >= MAX_EDGES:
            _fail(f"edge limit exceeded (max {MAX_EDGES})")
        diagram.edges.append(Edge(id=edge_id, source=source, target=target, kind="data", style="dotted"))

    def finish(self, diagram: Diagram) -> None:
        nodes = diagram.node_map
        defaults = {}
        for node in diagram.nodes:
            for value in node.fields:
                if value.startswith("default flow: "):
                    defaults[value[len("default flow: "):]] = node.id
        kept: list[Edge] = []
        for edge in diagram.edges:
            if edge.source not in nodes or edge.target not in nodes:
                diagram.dangling += 1
                continue
            if edge.id in defaults:
                edge.flags.append("default")
            nodes[edge.source].out_degree += 1
            nodes[edge.target].in_degree += 1
            kept.append(edge)
        diagram.edges = kept
        for node in diagram.nodes:
            for value in node.fields:
                if value.startswith("attached to: ") and value[len("attached to: "):] in nodes:
                    host = nodes[value[len("attached to: "):]]
                    node.fields.append(f"boundary of: {host.label}")
        for node in diagram.nodes:
            if node.parent is not None:
                if node.parent not in nodes:
                    node.parent = None
                    continue
                nodes[node.parent].children.append(node.id)
        for node in diagram.nodes:
            depth, current, seen = 0, node.parent, set()
            while current is not None and current in nodes and current not in seen:
                seen.add(current)
                depth += 1
                current = nodes[current].parent
            node.depth = depth
        diagram.meta["pools"] = str(diagram.pools)
        diagram.meta["lanes"] = str(diagram.lanes)
        if diagram.dangling:
            diagram.notes.append(f"{diagram.dangling} flow(s) reference missing elements and were dropped")
        if hasattr(diagram, "_seen"):
            del diagram._seen  # type: ignore[attr-defined]


def load(path: Path) -> tuple[Ledger, list[Diagram]]:
    text = _reject_unsafe_xml(_read_bounded(path))
    root = _parse(text)
    if _local(root.tag) != (BPMN_NS, "definitions"):
        namespace, name = _local(root.tag)
        _fail(f"root element is {name[:40]!r} in {namespace[:80] or 'no namespace'!r}; expected BPMN 2.0 'definitions'")
    ledger = Ledger()
    try:
        diagrams = Builder(root, ledger).diagrams()
    except RecursionError:
        _fail("BPMN nests too deeply")
    return ledger, diagrams


# --------------------------------------------------------------------------- #
# Analysis and output
# --------------------------------------------------------------------------- #


def _has_cycle(diagram: Diagram) -> bool:
    adjacency: dict[str, list[str]] = {node.id: [] for node in diagram.nodes}
    for edge in diagram.edges:
        if edge.kind == "sequence":
            adjacency.setdefault(edge.source, []).append(edge.target)
    state: dict[str, int] = {}
    for start in adjacency:
        if state.get(start):
            continue
        stack: list[tuple[str, Any]] = [(start, iter(adjacency[start]))]
        state[start] = 1
        while stack:
            node, targets = stack[-1]
            for target in targets:
                if state.get(target) == 1:
                    return True
                if not state.get(target):
                    state[target] = 1
                    stack.append((target, iter(adjacency.get(target, []))))
                    break
            else:
                state[node] = 2
                stack.pop()
    return False


def _type_candidates(diagram: Diagram) -> list[str]:
    if diagram.lanes or diagram.pools >= 2:
        return ["swimlane", "flowchart", "sequence"]
    return ["flowchart", "swimlane", "state"]


def analyze(diagram: Diagram) -> dict[str, Any]:
    containers = [node for node in diagram.nodes if node.container or node.children]
    leaves = [node for node in diagram.nodes if not (node.container or node.children)]
    shapes: dict[str, int] = {}
    for node in diagram.nodes:
        shapes[node.shape] = shapes.get(node.shape, 0) + 1
    names = {node.id: node.label or node.id for node in diagram.nodes}
    hubs = [
        {"id": node.id, "label": names[node.id], "degree": node.in_degree + node.out_degree}
        for node in sorted(leaves, key=lambda item: (item.in_degree + item.out_degree, item.id), reverse=True)[:5]
        if node.in_degree + node.out_degree > 0
    ]
    candidates = _type_candidates(diagram)
    node_budget, edge_budget = BUDGETS.get(candidates[0], (12, 16))
    collapsible = sorted(
        (
            {"id": node.id, "label": names[node.id], "children": len(node.children),
             "child_labels": [names.get(child, child) for child in node.children][:8]}
            for node in containers if node.children
        ),
        key=lambda item: item["children"], reverse=True,
    )
    kinds: dict[str, int] = {}
    for edge in diagram.edges:
        kinds[edge.kind] = kinds.get(edge.kind, 0) + 1
    starts = [names[node.id] for node in leaves if any(value == "event: start" for value in node.fields)]
    ends = [names[node.id] for node in leaves if any(value == "event: end" for value in node.fields)]
    return {
        "nodes_total": len(diagram.nodes),
        "nodes_drawable": len(leaves),
        "containers": len(containers),
        "leaves": len(leaves),
        "edges_total": len(diagram.edges),
        "edges_labeled": sum(bool(edge.label) for edge in diagram.edges),
        "edge_kinds": kinds,
        "edges_dangling": diagram.dangling,
        "max_depth": max((node.depth for node in diagram.nodes), default=0),
        "shapes": dict(sorted(shapes.items(), key=lambda item: (-item[1], item[0]))),
        "has_cycle": _has_cycle(diagram),
        "hubs": hubs,
        "entry_points": starts[:6],
        "terminals": ends[:6],
        "orphans": [names[node.id] for node in leaves if not node.in_degree and not node.out_degree
                    and node.shape != "event"][:6],
        "type_candidates": candidates,
        "collapsible_groups": collapsible[:8],
        "node_budget": node_budget,
        "edge_budget": edge_budget,
        "over_node_budget": len(leaves) > node_budget,
        "over_edge_budget": len(diagram.edges) > edge_budget,
    }


def _escape_markdown(text: str) -> str:
    encoded = html.escape(text, quote=False)
    return re.sub(r"([\\`*{}\[\]()#+\-.!_|>])", r"\\\1", encoded)


def _escape_table(text: str) -> str:
    return _escape_markdown(text.replace("\n", " ⏎ "))


def digest(path: Path, ledger: Ledger, diagrams: list[Diagram], selected: list[Diagram], max_rows: int) -> str:
    output = [f"# BPMN IR — {path.name}", ""]
    output.append(f"{len(diagrams)} diagram(s): " + ", ".join(
        f"[{item.index}] {item.kind} {_escape_markdown(item.title or item.source_id)} ({len(item.nodes)}n/{len(item.edges)}e)"
        for item in diagrams))
    discarded = ledger.discarded
    output.append(
        f"- discarded: {discarded['diagram_interchange']} DI shape/edge(s) (layout), {discarded['documentation']} "
        f"documentation, {discarded['scripts']} script body(ies) (never emitted), "
        f"{discarded['extension_elements']} extension element(s)"
    )
    if ledger.unsupported:
        output.append("- unsupported: " + ", ".join(f"{_escape_markdown(name)} ×{count}"
                                                    for name, count in sorted(ledger.unsupported.items())))
    if ledger.notes:
        output.append("- ledger: " + "; ".join(_escape_markdown(note) for note in ledger.notes[:12]))
    for diagram in selected:
        info = analyze(diagram)
        output.extend([
            "", f"## Diagram {diagram.index} — {diagram.kind} {_escape_markdown(diagram.title or diagram.source_id)}", "",
            "- source layout: discarded (BPMN DI coordinates)",
            f"- pools: {diagram.pools}, lanes: {diagram.lanes}",
            f"- nodes: {info['nodes_total']} total / {info['nodes_drawable']} drawable / "
            f"{info['containers']} containers, depth {info['max_depth']}",
            f"- edges: {info['edges_total']} ({info['edges_labeled']} labeled; kinds {info['edge_kinds']}), "
            f"cycle: {info['has_cycle']}, dangling dropped: {info['edges_dangling']}",
            f"- shapes: {info['shapes']}",
            f"- type candidates: {', '.join(info['type_candidates'])}",
            f"- budget: nodes {'OVER' if info['over_node_budget'] else 'ok'} (max {info['node_budget']}), "
            f"edges {'OVER' if info['over_edge_budget'] else 'ok'} (max {info['edge_budget']})",
        ])
        if info["entry_points"]:
            output.append(f"- start events: {', '.join(_escape_markdown(label) for label in info['entry_points'])}")
        if info["terminals"]:
            output.append(f"- end events: {', '.join(_escape_markdown(label) for label in info['terminals'])}")
        if info["hubs"]:
            output.append("- hubs (focal candidates): " + ", ".join(
                f"{_escape_markdown(hub['label'])}({hub['degree']})" for hub in info["hubs"]))
        if info["orphans"]:
            output.append(f"- unconnected: {', '.join(_escape_markdown(label) for label in info['orphans'])}")
        if diagram.notes:
            output.append("- notes: " + "; ".join(_escape_markdown(note) for note in diagram.notes[:10]))
        if info["collapsible_groups"]:
            output.append("- collapsible groups (simplify here first):")
            for group in info["collapsible_groups"]:
                output.append(f"  - {_escape_markdown(group['label'])} — {group['children']} children: "
                              + ", ".join(_escape_markdown(label) for label in group["child_labels"]))
        output.extend(["", "### Nodes", "", "| id | label | shape | depth | parent | deg | fields |",
                       "|---|---|---|---|---|---|---|"])
        for node in diagram.nodes[:max_rows]:
            output.append(
                f"| {_escape_table(node.id)} | {_escape_table(node.label) or '-'} | {node.shape} | {node.depth} | "
                f"{_escape_table(node.parent) if node.parent else '-'} | {node.in_degree}/{node.out_degree} | "
                f"{_escape_table('; '.join(node.fields)) or '-'} |"
            )
        if len(diagram.nodes) > max_rows:
            output.append(f"| … | +{len(diagram.nodes) - max_rows} more (use --json) | | | | | |")
        names = {node.id: (node.label or node.id).split("\n")[0] for node in diagram.nodes}
        output.extend(["", "### Edges", "", "| source | target | label | kind | marks |", "|---|---|---|---|---|"])
        for edge in diagram.edges[:max_rows]:
            marks = " ".join([edge.style] + edge.flags)
            output.append(
                f"| {_escape_table(names.get(edge.source, edge.source))} | {_escape_table(names.get(edge.target, edge.target))} "
                f"| {_escape_table(edge.label) or '-'} | {edge.kind} | {marks} |"
            )
        if len(diagram.edges) > max_rows:
            output.append(f"| … | +{len(diagram.edges) - max_rows} more (use --json) | | | |")
    output.append("")
    return "\n".join(output)


def to_json(path: Path, ledger: Ledger, diagrams: list[Diagram], selected: list[Diagram]) -> str:
    return json.dumps(
        {
            "source": str(path),
            "diagrams_total": len(diagrams),
            "discarded": ledger.discarded,
            "unsupported": ledger.unsupported,
            "ledger": ledger.notes,
            "diagrams": [
                {
                    "index": diagram.index,
                    "kind": diagram.kind,
                    "id": diagram.source_id,
                    "title": diagram.title,
                    "analysis": analyze(diagram),
                    "meta": diagram.meta,
                    "notes": diagram.notes,
                    "nodes": [asdict(node) for node in diagram.nodes],
                    "edges": [asdict(edge) for edge in diagram.edges],
                }
                for diagram in selected
            ],
        },
        indent=2,
        ensure_ascii=False,
    )


def select(diagrams: list[Diagram], selector: str | None) -> list[Diagram]:
    if selector is None:
        return diagrams[:1]
    if selector == "all":
        return diagrams
    if selector.isdecimal():
        index = int(selector)
        if index >= len(diagrams):
            _fail(f"no diagram with index {index} (have 0..{len(diagrams) - 1})")
        return [diagrams[index]]
    _fail("--diagram must be an index or 'all'")


def main(argv: list[str] | None = None) -> int:
    try:
        return _run(argv)
    except ExtractError as error:
        print(f"bpmn_extract: {error}", file=sys.stderr)
        raise SystemExit(2) from None
    except RecursionError:
        print("bpmn_extract: input nests too deeply", file=sys.stderr)
        raise SystemExit(2) from None


def _run(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("file", help="BPMN 2.0 XML (.bpmn, .bpmn20.xml, .xml)")
    parser.add_argument("--diagram", help="diagram index or 'all' (default: first)")
    parser.add_argument("--json", action="store_true", help="emit the full IR as JSON")
    parser.add_argument("--max-rows", type=int, default=40, help="rows per table in the Markdown digest (default 40)")
    parser.add_argument("--out", help="write to this path instead of stdout")
    args = parser.parse_args(argv)
    if args.max_rows < 1:
        _fail("--max-rows must be at least 1")
    path = Path(args.file)
    if not path.is_file():
        _fail(f"{path}: no such file")
    ledger, diagrams = load(path)
    selected = select(diagrams, args.diagram)
    output = to_json(path, ledger, diagrams, selected) if args.json else digest(path, ledger, diagrams, selected, args.max_rows)
    if args.out:
        try:
            Path(args.out).write_text(output, encoding="utf-8")
        except OSError as error:
            _fail(f"cannot write {args.out}: {error.strerror or 'write failed'}")
        print(f"wrote {args.out} ({len(output)} bytes)")
    else:
        sys.stdout.write(output if output.endswith("\n") else output + "\n")
    return 0


if __name__ == "__main__":
    _configure_stdout_utf8()
    raise SystemExit(main())
