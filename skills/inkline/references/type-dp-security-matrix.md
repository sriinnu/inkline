# DP security matrix

**Best for:** who can do what on a platform: a grid of components against roles or groups, one permission in each cell, for access audits, RACI tables and agent tool permissions. Suits login, read and admin rights for engineers, scientists and administrators.

**Not this type:**

- Who talks to what, over which protocol → **DP integration** (`type-dp-integration.md`).
- How access is requested and granted → **Process** (`type-process.md`) or **Sequence** (`type-sequence.md`).

The cells are the message. There are no connectors and no arrows.

## 1. Inputs

```yaml
title: "Data platform access matrix"
roles:                              # 2..6 columns
  - { name: "Data Engineer",    code: "GRP-DATA-ENG" }
  - { name: "External Partner", code: "GRP-PARTNER" }
components:                         # 2..14 rows
  - { name: "Object storage", hint: "S3" }
  - { name: "BI tool", hint: "DASH" }
cells:
  - { row: 0, col: 0, value: "Write", level: "write" }
  - { row: 1, col: 1, value: "Read", sub: "shared dashboards", focal: true }
none_label: "None"                  # text for a cell you leave out
dark: false
```

| Field | Meaning |
|---|---|
| `code` | the group identifier under the role name |
| `hint` | short aside at the right of the component label |
| `level` | `full`, `write`, `read` or `none`. It sets the style |
| `value` | the words shown: "Admin", "SELECT", "Login" |
| `focal` | one cell at most; replaces `level` styling |
| `sub` | second line, for the focal cell |
| `color` | optional override (§4) on a cell, component or role |

`none` means no access. If the permission is unknown, say so outside the figure; do not draw it as `none`.

## 2. Layout

```
component column  x=12, width 208
role_x(j)         = 232 + j * 164                 # width 148, gap 16
viewBox_w         = 12 + 208 + 12 + n_roles*148 + (n_roles-1)*16 + 48      # 5 roles → 1084
header            y=72, height 52
row_y(k)          = 140 + k * 40                  # height 36
rows_bottom       = row_y(n_components - 1) + 36
legend_top        = rows_bottom + 20
viewBox_h         = legend_top + 44               # 5 rows → 400
```

Fill the canvas with `paper`. No dot pattern.

**Header.** The corner cell is white, stroke `ink @ 0.12` 0.8, `rx=6`, with "Component" (11px sans 600) over "vs. AD group" (mono `muted`), at `y=96` and `112`. Each role is an `ink` banner, `rx=6`: name at `y=92` (11px sans 600, `paper`), code at `y=108` (9px mono, opacity 0.85).

**Label cell.** White, `rx=4`, name at `x=24`, 11px sans 600. Hint right-aligned at `x=208`, 9px mono `muted`. Baseline `row_y + 22`.

**Value cell.** `rx=4`, stroke `ink @ 0.12` 0.6, text 10px sans, centered, baseline `row_y + 22`.

| `level` | Fill | Text |
|---|---|---|
| `full` | `ink @ 0.08` | `ink`, 600 |
| `write` | white | `ink` |
| `read` | `muted @ 0.08` | `muted` |
| `none` | `paper` | `soft` |
| focal | `accent @ 0.07`, stroke `accent` 1.4 | `accent`, 600 |

In the focal cell the value moves to `row_y + 18` and `sub` sits at `row_y + 30`, 8px mono, accent, opacity 0.85.

**Legend.** A hairline at `legend_top`, then "LEGEND" at `legend_top + 24` and one 16×12 swatch for each level in use, about 104px apart. Wrap to a second row if six roles leave no room.

## 3. Focal rule

The focal cell is the one rule that makes this platform's policy its own, for example the only access an outside group has. Zero or one. With more, stop and ask which.

## 4. Color override

`color` adds a concern to the level styling.

| On | Changes | Does not change |
|---|---|---|
| Cell | fill `rgba(C, 0.08)`, stroke `rgba(C, 0.45)` 1.0, text `C`, sub `rgba(C, 0.85)` | |
| Component | its label cell only: fill `rgba(C, 0.06)`, stroke `rgba(C, 0.45)`, name `C` | the value cells, the hint |
| Role | its banner fill `C` | the value cells |

- A focal cell ignores `color`.
- Banner text is white on a dark `C` (luminance 0.5 or less), otherwise `ink`. `text_color` on the role forces it.
- At most two colored cells, and five colored things in all.
- Do not tint a whole row or column of value cells. It buries the permissions.

| Color | Concern |
|---|---|
| `#b85450` rust red | elevated or break-glass access, audit flag |
| `#5a7d9a` slate blue | quality or monitoring gate |
| `#7a8c47` olive | cleared for publication |
| `#c9a23a` yellow | sandbox |
| `#8c6d3f` brown | archive, disaster recovery |

## 5. Dark mode

Take `paper`, `ink`, `muted`, `soft` and `accent` from the dark column of [`style-guide.md`](style-guide.md). The role banner stays `ink`, so it turns light with `paper` text.

| Element | Dark |
|---|---|
| Label and header stroke | `ink @ 0.18` |
| Label, header and `write` fill | `ink @ 0.06` |
| `full` fill | `ink @ 0.10` |
| `read` fill / text | `soft @ 0.12` / `soft` |
| `none` fill / text | `ink @ 0.02` / `muted` |
| Focal fill | `accent @ 0.12` |
| Override color | about 15% lighter; fill 0.12, stroke 0.55 |

## 6. Before you finish

1. The viewBox follows §2.
2. Every row and column is filled, omitted cells with `none_label`.
3. Zero or one focal cell.
4. The legend lists only the levels used.
5. No connector anywhere.
6. More than six roles or 14 components: split, for example people from service accounts, or by domain.

## Examples

- `assets/example-dp-security-matrix.html`: minimal light (5 kinds of clinic record × 5 login groups)
- `assets/example-dp-security-matrix-dark.html`: minimal dark
- `assets/example-dp-security-matrix-full.html`: full editorial with cards
