# Industrial pack

Three variants for factory, SCADA and IIoT work. Each one is a **variant of an existing type**: it borrows
that type's layout grammar and adds domain primitives, so it never expands the taxonomy (ADR 0002).
`pick_type.py` routes here when a request names the domain (UNS, Purdue, ISA-18.2, alarm lifecycle).

| Variant | Base type | Example | Load also |
|---|---|---|---|
| [UNS / MQTT topic tree](#uns--mqtt-topic-tree) | Tree | `assets/example-uns-tree.html` | `type-tree.md` |
| [Purdue / ISA-95 levels](#purdue--isa-95-levels) | Layer stack | `assets/example-purdue-layers.html` | `type-layers.md` |
| [ISA-18.2 alarm lifecycle](#isa-182-alarm-lifecycle) | State machine | `assets/example-alarm-lifecycle.html` | `type-state.md` |

All three examples are built with `scripts/inkline_draw.py`. Copy the build function in
`scripts/build-industrial-examples.py` (repository checkout) as the starting point.

---

## UNS / MQTT topic tree

**Best for:** a Unified Namespace or MQTT topic hierarchy (ISA-95 style `enterprise/site/area/line/cell/…`),
and what a client may expect on each leaf topic.

- **Direction:** left → right, one column per namespace level. The level name goes in the node tag
  (`SITE`, `AREA`, `LINE`, `CELL`), the topic segment is the node name, and the full path is the sublabel only on leaves.
- **Leaves carry the contract.** Each leaf sublabel states delivery semantics in mono: `QoS 1 · retained`,
  `QoS 0 · 1 s`, `LWT`. These are the "badges"; never color-code QoS.
- **One path, not the whole namespace.** Draw the chain to one representative cell and fan out its leaves.
  Siblings collapse to a single `+ 11 lines` style node (`optional` kind) rather than eleven boxes.
- **Wildcards** are labels on the edge into the level they match (`+` single level, `#` multi-level), never nodes.
- **Accent:** the one topic the reader must get right, usually the retained `state` topic that carries the
  Last Will. Max 2 accents as always.
- **Budget:** 9 nodes: 5 levels + up to 3 leaves + 1 collapsed-siblings node.

## Purdue / ISA-95 levels

**Best for:** where systems sit in the plant network, and which flows may cross the IT/OT boundary.

- **Bands, top to bottom:** L5 Enterprise network, L4 Business planning, L3.5 IT/OT DMZ, L3 Site operations,
  L2 Supervisory control, L1 Basic control, L0 Process. The level number is the node tag (`L3.5`).
- **Two zones:** `ENTERPRISE · IT` around L5–L4 and `OPERATIONS · OT` around L3–L0. The DMZ sits between them,
  outside both zones, in the `security` treatment, and is the focal element.
- **Cross-boundary flows only.** Draw arrows only for traffic that crosses a zone edge, routed outside the bands
  on the right, each terminating in the DMZ. Nothing goes from L4 straight to L3: if the real network allows that,
  it is the finding, so draw it in accent and call it out in the notes.
- **Sublabels name real systems** (`SAP S/4`, `MES · historian`, `WinCC · HMI`, `S7-1500`), not generic categories.
- **Budget:** 7 bands + at most 3 cross-boundary arrows.

## ISA-18.2 alarm lifecycle

**Best for:** how an alarm moves between states for operators, and which states are not annunciated.

- **Core cycle (annunciated):** Normal → Unacknowledged (`ALARM`) → Acknowledged (`ACK`) → Normal (`CLEARS`),
  plus Unacknowledged → Return-to-normal unacknowledged (`CLEARS UNACKED`) → Normal (`ACK`).
- **Accent:** Unacknowledged, the state that demands operator action, and its `ACK` transition.
- **Not annunciated:** Shelved, Suppressed by design and Out of service go in one zone labelled
  `NOT ANNUNCIATED`, drawn in the `optional` treatment. Draw only the transition into Shelved (`SHELVE`, from
  Acknowledged); explain the others in the notes. The point is that they exist and are invisible, not their wiring.
- **Transition labels are ISA-18.2 events**, in caps, ≤14 characters. Guards (e.g. *shelving is time-limited*)
  go in the notes, not on arrows.
- **Budget:** 7 states, 6 transitions.
