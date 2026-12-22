# Electrical single-line

**Best for:** how a site is supplied with power, with the three phases drawn as one line: the grid connection, transformer, busbar and one feeder for each source or load, each with its breaker. Use it for factories, data centres, EV charging, solar and battery projects.

**Not this type:**

- Pipes, pumps and instruments → **P&ID** (`type-pid.md`).
- Racks, servers and networks → **Deployment** (`type-deployment.md`) or **Architecture** (`type-architecture.md`).
- Amounts of energy over a year → **Sankey** (`type-sankey.md`).

## Layout conventions

- **Power comes in at the top**, passes the transformer and meets a thick horizontal busbar.
- **Feeders hang from the busbar** at equal spacing, each with its own breaker and its equipment at the end.
- **Print ratings where they apply:** kVA on the transformer, volts on the busbar, kW on each feeder.
- **Symbols:** two overlapping circles for a transformer, a square with a cross on the line for a breaker.
- **A summary line** states the peak load, what reduces it, and the limit it has to stay under.
- The accent marks the one feeder that decides the outcome.

### Machine-readable data contract

- `<g data-single-line data-transformer-kva data-bus-v data-load data-firm data-net>` wraps the marks.
- The busbar: `<rect data-bus data-volts>`. Each feeder: `<line data-feeder data-bus data-breaker data-role="load|firm|variable" data-kw>`.
- Breakers: `<rect data-breaker>`. End boxes: `data-equipment="<feeder>"`.

## Anti-patterns

- Drawing all three phases or the protective earth. That is a wiring diagram.
- Counting solar as if it always produced. Mark it `variable` and leave it out of the peak.
- Two busbars joined with no tie breaker.

## Honesty rules

- Loads add up to the printed peak, and the peak less firm sources stays under the transformer rating.
- kW and kVA are equal only at a power factor of 1. State the assumption.
- This figure explains a design. It is not a drawing to work on live equipment from.
- Budget: 8 feeders, 2 busbars, 1 transformer for each busbar.
- `scripts/verify-type-contracts.py` checks the busbar, breaker and equipment of each feeder, the printed power and the sums, plus the budget. It does not read names or prose, so look at the picture for those.

## Examples

- `assets/example-single-line.html`: minimal light
- `assets/example-single-line-dark.html`: minimal dark
- `assets/example-single-line-full.html`: full editorial with cards
