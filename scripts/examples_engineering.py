"""Declared data and drawings for P&ID, electrical single-line and quantum circuit."""

from __future__ import annotations

from figkit import Spec


# ---------------------------------------------------------------- P&ID
def valve(g, x, y, d, fill="base", tone="ink"):
    g.poly([(x - 14, y - 9), (x + 14, y + 9), (x + 14, y - 9), (x - 14, y + 9)], fill, tone, 1.4, d=d)


def bubble(g, x, y, letters, loop, panel=False, tone="ink"):
    g.circle(x, y, 22, "paper")
    g.circle(x, y, 22, "accent@0.10" if tone == "accent" else "base", tone, 1.3, d=dict(tag=f"{letters}-{loop}", mount="panel" if panel else "field"))
    if panel:
        g.line(x - 22, y, x + 22, y, tone, 1)
    g.mono(x, y - 4, letters, tone, size=10, weight=600)
    g.mono(x, y + 12, loop, tone)


def pid(g):
    P = lambda i, a, b: dict(pipe=i, **{"from": a, "to": b})
    S = lambda a, b: dict(signal=f"{a}-{b}", **{"from": a, "to": b})
    g.raw('<g data-pid="buffer-tank">')
    g.wire([(112, 144), (190, 144)], "ink", sw=2, head=False, d=P("feed-1", "FEED", "HV-101"))
    g.wire([(218, 144), (288, 144)], "ink", sw=2, d=P("feed-2", "HV-101", "T-101"))
    g.wire([(348, 296), (348, 352), (448, 352)], "ink", sw=2, d=P("suction", "T-101", "P-101"))
    g.wire([(496, 352), (690, 352)], "ink", sw=2, head=False, d=P("discharge-1", "P-101", "LV-101"))
    g.wire([(718, 352), (872, 352)], "ink", sw=2, d=P("discharge-2", "LV-101", "PRODUCT"))
    g.wire([(408, 200), (482, 200)], "ink", head=False, d=P("level-tap", "T-101", "LT-101"))
    g.wire([(526, 200), (682, 200)], "accent", "5,4", d=S("LT-101", "LIC-101"))
    g.wire([(704, 222), (704, 318)], "accent", "5,4", d=S("LIC-101", "LV-101"))
    g.line(600, 304, 600, 352, "ink", 1.2, d=dict(pipe="tap", **{"from": "PI-102", "to": "discharge-1"}))
    # relief line
    g.wire([(348, 88), (348, 56), (410, 56)], "ink", sw=2, head=False, d=P("relief-1", "T-101", "PSV-103"))
    g.wire([(438, 56), (504, 56)], "ink", sw=2, d=P("relief-2", "PSV-103", "FLARE"))
    # vessel
    g.rect(288, 88, 120, 208, "paper", rx=32)
    g.rect(288, 88, 120, 208, "base", "ink", 1.6, 32, d=dict(tag="T-101"))
    g.raw(f'<path d="M 289 172 H 407 V 264 A 31 31 0 0 1 376 295 H 320 A 31 31 0 0 1 289 264 Z" fill="{g.c("link@0.10")}"/>')
    g.line(289, 172, 407, 172, "link", 1)
    g.name(348, 224, "Buffer tank")
    g.mono(348, 240, "T-101 · 20 m³")
    # equipment
    valve(g, 204, 144, dict(tag="HV-101"))
    g.line(204, 144, 204, 126, "ink", 1.4)  # hand wheel
    g.line(194, 126, 214, 126, "ink", 1.4)
    g.mono(204, 172, "HV-101")
    valve(g, 424, 56, dict(tag="PSV-103"))
    g.poly([(424, 56), (424, 46), (418, 43), (430, 39), (418, 35), (430, 31), (424, 28)], stroke="ink", sw=1.2, close=False)  # spring
    g.mono(424, 84, "PSV-103")
    g.circle(472, 352, 24, "base", "ink", 1.6, d=dict(tag="P-101"))
    g.poly([(462, 338), (496, 352), (462, 366)], "none", "ink", 1.3)
    g.name(472, 396, "Product pump")
    g.mono(472, 412, "P-101 · 15 m³/h")
    valve(g, 704, 352, dict(tag="LV-101"), "accent@0.14", "accent")
    g.line(704, 352, 704, 332, "accent", 1.4)
    g.path("M 690 332 A 14 14 0 0 1 718 332 Z", "accent@0.14", "accent", 1.4)
    g.mono(704, 380, "LV-101", "accent")
    g.mono(704, 392, "fails closed")
    bubble(g, 504, 200, "LT", "101", tone="accent")
    bubble(g, 704, 200, "LIC", "101", True, "accent")
    bubble(g, 600, 282, "PI", "102")
    g.name(740, 196, "Level controller", "accent", "start")
    g.mono(740, 212, "holds the tank at 60%", anchor="start")
    for x, y, a, b, tag, anchor in ((40, 140, "Feed", "DN80, 6 bar", "FEED", "start"), (884, 348, "Product", "DN50", "PRODUCT", "start"), (516, 52, "To flare", "set at 8 bar", "FLARE", "start")):
        g.name(x, y, a, anchor=anchor, d=dict(tag=tag))
        g.mono(x, y + 14, b, anchor=anchor)
    g.raw("</g>")
    g.legend(436, [(g.sw_line("ink", sw=2), "Pipe"), (g.sw_line("muted", "5,4"), "Signal"), (lambda x, y: valve(g, x + 12, y, None), "Valve"),
                   (lambda x, y: g.circle(x + 12, y, 8, "base", "ink"), "Instrument in the field"),
                   (lambda x, y: (g.circle(x + 12, y, 8, "base", "ink"), g.line(x + 4, y, x + 20, y, "ink")), "In the control room"), (g.sw_box("accent@0.10", "accent"), "Level loop 101")])


# ---------------------------------------------------------------- single-line
# id, role, x, name, sub, kW
FEEDERS = [("pv", "variable", 180, "Solar roof", "300 kW inverter", 300), ("battery", "firm", 392, "Battery", "250 kW · 500 kWh", 250),
           ("ev", "load", 608, "EV charging", "8 × 50 kW", 400), ("building", "load", 820, "Building", "350 kW peak", 350)]


def breaker(g, x, y, bid, label=True):
    g.rect(x - 10, y - 10, 20, 20, "base", "ink", 1.4, d=dict(breaker=bid))
    g.line(x - 5, y - 5, x + 5, y + 5, "ink", 1.4)
    g.line(x - 5, y + 5, x + 5, y - 5, "ink", 1.4)
    if label:
        g.mono(x + 18, y + 3, bid, anchor="start")


def single_line(g):
    g.raw('<g data-single-line="office-site" data-transformer-kva="630" data-bus-v="400" data-load="750" data-firm="250" data-net="500">')
    g.line(500, 66, 500, 216, "ink", 1.6)
    g.poly([(500, 44), (488, 68), (512, 68)], "ink")
    g.name(524, 60, "Grid", anchor="start")
    g.mono(556, 60, "20 kV", anchor="start")
    g.rect(486, 88, 28, 48, "paper")
    g.circle(500, 101, 13, "none", "ink", 1.6)
    g.circle(500, 121, 13, "none", "ink", 1.6)
    g.name(524, 108, "Transformer T1", anchor="start")
    g.mono(524, 124, "630 kVA · 20 / 0.4 kV", anchor="start")
    breaker(g, 500, 176, "Q0")
    g.rect(112, 213, 776, 6, "ink", d=dict(bus="main", volts=400))
    g.mono(112, 204, "400 V busbar", "ink", "start", 10, 500)
    for i, (fid, role, x, name, sub, kw) in enumerate(FEEDERS):
        focal = fid == "battery"
        g.line(x, 219, x, 316, "accent" if focal else "ink", 1.6, d=dict(feeder=fid, bus="main", breaker=f"Q{i + 1}", role=role, kw=kw))
        breaker(g, x, 264, f"Q{i + 1}")
        g.node(x - 72, 316, 144, 64, name, sub, kind="focal" if focal else "external" if role == "load" else "backend", d=dict(equipment=fid))
        g.mono(x, 398, {"variable": "supplies, when sunny", "firm": "supplies or charges", "load": "uses"}[role])
    g.name(500, 432, "Peak: 400 + 350 kW of load, less 250 kW from the battery, leaves 500 kW on a 630 kVA transformer", size=13, d=dict(role="summary"))
    g.raw("</g>")
    g.legend(456, [(lambda x, y: breaker(g, x + 12, y, None, False), "Circuit breaker"), (lambda x, y: (g.circle(x + 8, y, 6, "none", "ink"), g.circle(x + 16, y, 6, "none", "ink")), "Transformer"),
                   (g.sw_box("base", "ink"), "Source"), (g.sw_box("ink@0.03", "ink@0.30"), "Load"), (g.sw_box("accent@0.10", "accent"), "Source the peak relies on")])


# ---------------------------------------------------------------- quantum circuit
# column, gate, target qubit, control (qubit or classical bit), focal
GATES = [(1, "H", 1, None), (2, "CX", 2, 1), (3, "CX", 1, 0), (4, "H", 0, None), (5, "M", 0, None), (5, "M", 1, None), (6, "X", 2, 1), (7, "Z", 2, 0)]


def quantum(g):
    x0, dx, rows = 160, 100, (96, 184, 272)
    X = lambda c: x0 + c * dx
    end, measured = 920, 5
    g.raw(f'<g data-quantum-circuit="teleport" data-x0="{x0}" data-step="{dx}" data-qubits="3">')
    for (a, b, name) in ((0.5, 2.5, "Share an entangled pair"), (2.5, 5.5, "Measure two qubits"), (5.5, 7.5, "Correct the third")):
        g.rect(X(a) + 4, 40, (b - a) * dx - 8, 280, "ink@0.03", rx=4)
        g.mono(X((a + b) / 2), 340, name, "ink", size=10)
    for q, (y, name) in enumerate(zip(rows, ("q0  |ψ⟩", "q1  |0⟩", "q2  |0⟩"))):
        g.mono(144, y + 4, name, "ink", "end", 12, 500)
        stop = X(measured) if q < 2 else end
        g.line(152, y, stop, y, "ink", 1.2, d=dict(qubit=q))
        if q < 2:
            for o in (-2, 2):
                g.line(stop, y + o, X(7 if q == 0 else 6), y + o, "muted", 1, d=dict(classical=q) if o < 0 else None)
    for col, gate, t, c in GATES:
        x, y = X(col), rows[t]
        d = dict(gate=gate, col=col, target=t, control=c)
        if col > measured:
            for o in (-2, 2):
                g.line(x + o, rows[c] - (2 if o > 0 else -2), x + o, y - 20, "muted", 1)
            g.circle(x, rows[c], 5, "muted")
        elif gate == "CX":
            g.line(x, rows[c], x, y, "ink", 1.2)
            g.circle(x, rows[c], 5, "ink")
            g.circle(x, y, 13, "base", "ink", 1.4, d=d)
            g.line(x - 13, y, x + 13, y, "ink", 1.4)
            g.line(x, y - 13, x, y + 13, "ink", 1.4)
            continue
        focal = col > measured
        g.rect(x - 20, y - 20, 40, 40, "paper", rx=2)
        g.rect(x - 20, y - 20, 40, 40, "accent@0.12" if focal else "ink@0.06" if gate == "M" else "base", "accent" if focal else "ink", 1.4, 2, d=d)
        if gate == "M":
            g.path(f"M {x - 11} {y + 7} A 11 11 0 0 1 {x + 11} {y + 7}", stroke="ink", sw=1.4)
            g.line(x, y + 7, x + 8, y - 9, "ink", 1.4)
        else:
            g.text(x, y + 5, gate, 15, weight=600, fill="accent" if focal else "ink", anchor="middle")
    g.mono(928, rows[2] + 4, "|ψ⟩", "ink", "start", 13, 600)
    g.raw("</g>")
    g.legend(368, [(g.sw_line("ink"), "Qubit"), (lambda x, y: (g.line(x, y - 2, x + 24, y - 2, "muted"), g.line(x, y + 2, x + 24, y + 2, "muted")), "Classical bit"),
                   (lambda x, y: (g.circle(x + 12, y, 8, "base", "ink", 1.2), g.line(x + 4, y, x + 20, y, "ink"), g.line(x + 12, y - 8, x + 12, y + 8, "ink")), "Flip if the dot is 1"),
                   (lambda x, y: (g.rect(x + 3, y - 8, 18, 16, "ink@0.06", "ink", 1, 2), g.path(f"M {x + 7} {y + 4} A 5 5 0 0 1 {x + 17} {y + 4}", stroke="ink")), "Measurement"), (g.sw_box("accent@0.12", "accent"), "Runs only if the measured bit is 1")])


SPECS = [
    Spec("pid", "P&ID (sample, not reviewed by a specialist)", "One loop keeps the tank at 60%", "Feed enters a buffer tank, a pump sends product out, and level controller LIC-101 reads transmitter LT-101 and moves valve LV-101 to hold the tank at 60%. Sample figure, not reviewed by a specialist.",
         492, pid, "Solid lines carry liquid, dashed lines carry signals. Follow loop 101 from the tank to the transmitter, the controller and the valve.",
         [("Loop 101", "accent", "Measure, decide, move", "LT-101 reads the level, LIC-101 compares it with 60%, LV-101 opens or closes."), ("If air fails", "ink", "LV-101 closes", "Product stops and the tank fills until someone closes HV-101 by hand."),
          ("Not shown", "muted", "Trips, alarms, minimum flow", "A real tank needs a high-level alarm and the pump a way to run when LV-101 is shut.")], "Sample drawing. Not for construction."),
    Spec("single-line", "Electrical single-line (sample, not reviewed by a specialist)", "The battery keeps the site inside its transformer", "A 630 kVA transformer feeds a 400 V busbar with solar, battery, EV charging and building feeders; the battery cuts the 750 kW peak to 500 kW. Sample figure, not reviewed by a specialist.",
         512, single_line, "One line stands for all three phases. Every feeder leaves the busbar through its own breaker.",
         [("Peak", "accent", "750 kW without the battery", "That is 120 kW more than the transformer can carry."), ("Solar", "ink", "Not counted on", "The peak comes on winter evenings, so its 300 kW is left out."),
          ("Assumption", "muted", "Battery charged, power factor 1", "500 kWh covers two hours of peak. At 0.95 the net 500 kW is 526 kVA, still inside.")], "Sample site. Not for construction."),
    Spec("quantum-circuit", "Quantum circuit", "Teleporting one qubit's state", "Two qubits are entangled, the first two are measured, and the two measured bits decide which corrections turn the third qubit into the original state.",
         424, quantum, "Time runs left to right. Single lines are qubits, double lines are the ordinary bits left after measurement.",
         [("Corrections", "accent", "X, then Z", "Each runs only when its measured bit is 1."), ("Cost", "ink", "Two ordinary bits", "They must be sent, so nothing travels faster than light."),
          ("No copy", "muted", "q0 is used up", "Measuring destroys the original, so there is only ever one.")], "Standard teleportation circuit"),
]
