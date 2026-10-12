#!/usr/bin/env python3
"""Build the industrial-pack examples (references/pack-industrial.md) with inkline_draw.

    python scripts/build-industrial-examples.py          # write the examples
    python scripts/build-industrial-examples.py --check  # exit 1 if a checked-in example is stale
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "skills" / "inkline" / "assets"
sys.path.insert(0, str(ROOT / "skills" / "inkline" / "scripts"))
from inkline_draw import Diagram  # noqa: E402


def uns_tree():
    d = Diagram("uns-tree", 960, 480, "Unified Namespace: one cell's topics",
                "Topic tree of an ISA-95 style Unified Namespace from enterprise down to one saw cell, with the delivery contract of each leaf topic.")
    names = [("ENT", "acme"), ("SITE", "vienna"), ("AREA", "sawing"), ("LINE", "line-4"), ("CELL", "saw-01")]
    xs = [32 + 148 * i for i in range(5)]
    for i in range(4):
        d.arrow([(xs[i] + 116, 240), (xs[i + 1], 240)])
    d.label(460, 229, "+")  # single-level wildcard matches any line
    d.arrow([(386, 272), (386, 344), (476, 344)], dashed=True)
    d.arrow([(740, 224), (760, 224), (760, 160), (780, 160)], "accent")
    d.arrow([(740, 240), (780, 240)])
    d.arrow([(740, 256), (760, 256), (760, 320), (780, 320)])
    for x, (tag, name) in zip(xs, names):
        d.node(x, 208, 116, 64, "backend", tag, name)
    d.node(476, 320, 116, 48, "optional", "LINE", "+ 11 lines")
    d.node(780, 128, 148, 64, "focal", "LEAF", "state", "QoS 1 · retained · LWT")
    d.node(780, 208, 148, 64, "store", "LEAF", "temp/gearoil", "QoS 0 · every 1 s")
    d.node(780, 288, 148, 64, "store", "LEAF", "alarms", "QoS 1 · per event")
    d.legend([("focal", "Retained state + Last Will"), ("backend", "Namespace level"), ("store", "Leaf topic"),
              ("optional", "Collapsed siblings"), ("accent", "Topic the reader must get right")])
    return d, "UNS · Tree variant", [
        "Full leaf path: <code>acme/vienna/sawing/line-4/saw-01/state</code>. A dashboard for every saw on every line subscribes to <code>acme/vienna/sawing/+/+/state</code>.",
        "<code>+</code> on an edge matches exactly one level; <code>#</code> matches the rest of the path. Wildcards are edge labels, never nodes.",
        "<code>state</code> is retained and doubles as the Last Will topic, so a new subscriber immediately sees <em>online</em> or <em>offline</em>.",
    ]


def purdue():
    d = Diagram("purdue-layers", 960, 700, "Purdue levels of the Vienna plant",
                "Purdue model of a plant network from enterprise systems down to field devices, with the IT/OT DMZ as the only path between them.")
    d.zone(80, 96, 736, 160, "ENTERPRISE · IT")
    d.zone(80, 340, 736, 280, "OPERATIONS · OT")
    d.arrow([(800, 398), (832, 398), (832, 308), (800, 308)], label="HISTORIAN COPY")
    d.arrow([(800, 288), (832, 288), (832, 214), (800, 214)], label="READ ONLY")
    bands = [
        (128, "backend", "L5", "Enterprise network", "M365 · VPN · internet"),
        (188, "backend", "L4", "Business planning", "SAP S/4 · BI"),
        (272, "security", "L3.5", "IT/OT DMZ", "historian mirror · jump host · patch server"),
        (372, "backend", "L3", "Site operations", "MES · historian · OPC UA server"),
        (432, "backend", "L2", "Supervisory control", "SCADA · HMI panels"),
        (492, "backend", "L1", "Basic control", "S7-1500 PLCs · safety PLC"),
        (552, "store", "L0", "Process", "sensors · drives · actuators"),
    ]
    for y, kind, tag, name, sub in bands:
        d.node(96, y, 704, 52, kind, tag, name, sub)
    d.legend([("security", "IT/OT boundary"), ("backend", "Network level"), ("store", "Field devices"),
              ("muted", "Allowed cross-boundary flow")])
    return d, "Purdue · Layer-stack variant", [
        "Only two flows cross the boundary, and both terminate in the DMZ: the historian replicates up to its mirror, and L4 reads the mirror. No system in L4 talks to L3 directly.",
        "If the real network has a direct L4→L3 path (for example an ERP writing work orders into the MES), draw it in the accent colour; that path is the finding.",
        "Zones and conduits per IEC 62443 map onto these bands: each band is a zone, each arrow a conduit.",
    ]


def alarm_lifecycle():
    d = Diagram("alarm-lifecycle", 960, 600, "ISA-18.2 alarm lifecycle",
                "State machine of an alarm under ISA-18.2: normal, unacknowledged, acknowledged and return-to-normal states, plus the shelved, suppressed and out-of-service states that are not annunciated.")
    d.zone(736, 208, 192, 272, "NOT ANNUNCIATED")
    d.arrow([(116, 232), (116, 144), (280, 144)], label="ALARM")
    d.arrow([(448, 144), (536, 144)], "accent", label="ACK")
    d.arrow([(592, 176), (592, 448), (91, 448), (91, 296)], label="CLEARS")
    d.arrow([(364, 176), (364, 352)], label="CLEARS UNACKED")
    d.arrow([(280, 384), (141, 384), (141, 296)], label="ACK")
    d.arrow([(704, 144), (728, 144), (728, 272), (752, 272)], dashed=True, label="SHELVE", label_side="left")
    d.node(40, 232, 152, 64, "backend", "A", "Normal", "process in limits")
    d.node(280, 112, 168, 64, "focal", "B", "Unacknowledged", "active · not acked")
    d.node(536, 112, 168, 64, "backend", "C", "Acknowledged", "active · acked")
    d.node(280, 352, 168, 64, "backend", "D", "RTN unack", "cleared · not acked")
    d.node(752, 240, 160, 64, "optional", "E", "Shelved", "operator · time-limited")
    d.node(752, 320, 160, 64, "optional", "F", "Suppressed", "by design · logic")
    d.node(752, 400, 160, 64, "optional", "G", "Out of service", "maintenance")
    d.legend([("focal", "Needs operator action"), ("backend", "Annunciated state"), ("optional", "Not annunciated"),
              ("accent", "Operator acknowledgement"), ("async", "Operator action")])
    return d, "ISA-18.2 · State-machine variant", [
        "Letters follow the ISA-18.2 state model (A–G). Only A–D are annunciated; E–G hide the alarm from the operator, which is why they belong in the drawing.",
        "Shelving must be time-limited and logged; suppressed-by-design follows plant state (e.g. a stopped line), and out-of-service is a maintenance decision. Their transitions back to Normal are left out to keep the cycle readable.",
    ]


BUILDERS = {"example-uns-tree.html": uns_tree, "example-purdue-layers.html": purdue, "example-alarm-lifecycle.html": alarm_lifecycle}


def main() -> int:
    stale = []
    for name, build in BUILDERS.items():
        d, eyebrow, notes = build()
        problems = d.check()
        if problems:
            print(f"{name}: " + "; ".join(problems))
            return 1
        html = d.page(eyebrow, d.title, notes)
        path = ASSETS / name
        if "--check" in sys.argv:
            if not path.exists() or path.read_text(encoding="utf-8") != html:
                stale.append(name)
        else:
            path.write_text(html, encoding="utf-8", newline="\n")
            print("wrote", path.relative_to(ROOT))
    if stale:
        print("stale: " + ", ".join(stale) + " — run python scripts/build-industrial-examples.py")
        return 1
    if "--check" in sys.argv:
        print("industrial examples up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
