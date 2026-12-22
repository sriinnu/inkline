# Quantum circuit

**Best for:** the gates of a quantum program in order: one horizontal wire for each qubit, gates left to right, and double lines for ordinary bits after measurement. Use it to explain an algorithm, a protocol or an error-correction step.

**Not this type:**

- Ordinary logic with branches → **Flowchart** (`type-flowchart.md`).
- Messages between machines → **Sequence** (`type-sequence.md`).
- A hybrid system where a quantum processor is one component → **Architecture** (`type-architecture.md`).

## Layout conventions

- **Wires** are evenly spaced, one for each qubit, with name and start state on the left (`q0`, `|0⟩`).
- **Columns are time steps.** Gates in one column act at the same moment and share no qubit.
- **One-qubit gates** are square boxes with their letter. A controlled gate is a dot on the control, a line, and the gate or ⊕ on the target.
- **Measurement** is a meter box. After it the wire is double, because it carries a bit.
- **Name the stages** below the wires (`Share an entangled pair`, `Measure two qubits`). Most readers follow these, not the gates.
- The accent marks one stage or one wire.

### Machine-readable data contract

- `<g data-quantum-circuit data-x0 data-step data-qubits>` wraps the marks. Wires carry `data-qubit`; bit lines carry `data-classical`.
- Each gate: `data-gate data-col data-target`, plus `data-control` for controlled gates. `M` is measurement.

## Anti-patterns

- Gates sized by importance. All boxes are equal; the accent does that job.
- A whole algorithm in one strip. Fold repeated blocks into one named box with a count.
- Glowing spheres and other quantum decoration.

## Honesty rules

- No qubit is used by two gates in one column, and no gate acts on a qubit after it is measured.
- A gate controlled by a bit comes after the measurement that makes the bit.
- Say if results come from a simulator or from hardware.
- Budget: 6 qubits, 10 columns, 16 gates.
- `scripts/verify-type-contracts.py` checks gate positions and letters, control dots, wires and the order of measurement, plus the budget. It does not read names or prose, so look at the picture for those.

## Examples

- `assets/example-quantum-circuit.html`: minimal light
- `assets/example-quantum-circuit-dark.html`: minimal dark
- `assets/example-quantum-circuit-full.html`: full editorial with cards
