# Style Guide

Colours, fonts and drawing tokens are defined here and nowhere else. Other references name a role (`accent`, `muted`), so changing this file changes every new diagram. To build a skin from a website, run [`onboarding.md`](onboarding.md).

---

## Tokens

### Semantic roles

| Role | Purpose | Default (light) | Default (dark) |
|---|---|---|---|
| `paper` | Page background, default node fill | `#f7f5f0` (drafting-paper) | `#1b2733` (blueprint-ink) |
| `paper-2` | Diagram container bg, secondary fill | `#ece9e1` | `#263646` |
| `ink` | Primary text, primary stroke | `#1b2733` (blueprint-ink) | `#f7f5f0` (drafting-paper) |
| `ink-strong` | High-contrast text on accent fills | `#111111` | `#111111` |
| `muted` | Secondary text, default arrow stroke | `#475a6b` (slate) | `#c3c8cc` (graphite) |
| `soft` | Sublabels, boundary labels | `#56687a` | `#93a3b1` |
| `rule` | Hairline borders | `rgba(27,39,51,0.12)` | `rgba(247,245,240,0.12)` |
| `rule-solid` | Stronger borders, baselines | `#c3c8cc` (graphite) | `rgba(195,200,204,0.25)` |
| `accent` | Focal / 1–2 max per diagram | `#0d7a6a` (teal-ink) | `#4cc4ad` |
| `accent-tint` | Fill for accent-bordered boxes | `rgba(13,122,106,0.08)` | `rgba(76,196,173,0.10)` |
| `link` | HTTP/API calls, external arrows | `#3b4fb8` | `#8b9cf0` |

The light and dark values make up the default Inkline skin. It starts from five brand colours: `drafting-paper` `#f7f5f0`, `blueprint-ink` `#1b2733`, `teal-ink` `#13a08b`, `slate` `#475a6b` and `graphite` `#c3c8cc`. The light `accent` is not the raw teal. Raw teal is too pale for a label on paper, so the skin darkens the same hue to `#0d7a6a`. `soft`, `rule` and `link` are derived to fill roles the five colours do not name.

### Contrast contract

`scripts/verify-contrast.py` measures the WCAG 2.x ratio of each role against the `paper` of its skin and fails when one is too low. `ink-strong` is measured against an `accent` fill at 0.85.

| Use | Minimum vs. its actual background |
|---|---|
| Regular text, including any `soft`, `link`, or `accent` used as text | 4.5:1 |
| Large text (24px+, or 18.7px+ at weight 600+) | 3:1 |
| Essential non-text marks: lines, arrows, borders, focus outlines, data points | 3:1 against the adjacent color |
| Decorative rules and translucent tints (`rule`, `rule-solid`, `paper-2`, `accent-tint`, fills at opacity) | No minimum, but never the only carrier of meaning |

- A role used two ways must pass both. `accent` draws lines and also sets labels, so it needs 4.5:1.
- An `rgba()` value is blended over `paper` before it is measured.
- The script measures against `paper` only. Text on `paper-2` or in an `accent-tint` box has less contrast, so check it against that surface yourself.
- Current light ratios: `accent` 4.81:1, `soft` 5.27:1, `link` 6.43:1, `muted` 6.55:1. Dark: `accent` 7.08:1, `soft` and `link` 5.86:1.

### Inversion rule (light → dark)

Swap the role values column for column. Translucent ink `rgba(27,39,51,X)` becomes `rgba(247,245,240,X)` at the same opacity. The accent becomes the lighter `#4cc4ad`.

### Series palette (multi-series chart types only)

For charts where overlapping shapes must be told apart, such as radar. The focal series still takes `accent`; the others take these.

| Token | Light | Dark | Notes |
|---|---|---|---|
| `series-1` | `#8a8f5a` (olive) | `#aab07a` | Non-focal series |
| `series-2` | `#9a5f7a` (rose) | `#c38aa4` | Non-focal series |
| `series-3` | `#b8915a` (mustard) | `#d3ad7a` | Non-focal series |
| `series-4` | `#9c6b50` (rust-brown) | `#b88670` | Non-focal series |
| `series-5` | `#6e6479` (slate) | `#8d8298` | Non-focal series |

Fill at 0.18 opacity in light and 0.22 in dark, with a full-strength stroke. Other diagram types use ink and muted tints, not these colours.

### Terminal skin (opt-in alternate)

The fixed palette of the [terminal pane](primitive-terminal.md). Onboarding leaves it alone.

| Token | Hex | Purpose |
|---|---|---|
| `terminal-page` | `#0b1117` | Page background behind the pane |
| `terminal-paper` | `#121b24` | Pane, node fill |
| `terminal-bar` | `#18232e` | Status bar |
| `terminal-border` | `#2a3744` | Pane border, hairlines |
| `terminal-ink` | `#f7f5f0` | Primary text, primary stroke (the same value as the default `paper`) |
| `terminal-muted` | `#9aa6b0` | Secondary text, sublabels, ring stroke |
| `terminal-soft` | `#5a6774` | Third level: spokes, dashed writes |
| `terminal-accent` | `#4cc4ad` | The one accent: focal station and prompt sign |
| `terminal-accent-tint` | `rgba(76,196,173,0.12)` | Fill for accent-bordered boxes |

It has one accent. Everything else is an ink, muted or soft tone.

---

## Typography

| Role | Family | Size | Weight | Usage |
|---|---|---|---|---|
| `title` | Fraunces | 1.75rem | 400 | Page H1 |
| `node-name` | IBM Plex Sans (sans) | 12px | 600 | Human-readable labels |
| `sublabel` | Paper Mono | 9px | 400 | Port, protocol, URL, field type |
| `eyebrow` | Paper Mono | 7–8px | 500, tracked 0.18em, uppercase | Type tags, axis labels |
| `arrow-label` | Paper Mono | 8px | 400, tracked 0.06em | Arrow annotations |
| `callout` | Fraunces *italic* | 14px | 400 | Editorial asides only |

Mono is for technical strings: ports, commands, URLs, field types. Names are set in `IBM Plex Sans`, the page title in `Fraunces`, and italic `Fraunces` only for [callouts](primitive-annotation.md). Do not use JetBrains Mono as a general "developer" face.

### Font stack

```html
<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,400;1,9..144,400&family=IBM+Plex+Sans:wght@400;500;600&family=Noto+Serif:ital@0;1&family=Noto+Sans+KR:wght@400;500;600&family=Noto+Serif+KR:wght@400&family=Noto+Sans+TC:wght@400;500;600&family=Noto+Serif+TC:wght@400&display=swap" rel="stylesheet">
```

Paper Mono is not on Google Fonts. Its one file comes from jsDelivr at a fixed version, declared in the page's `<style>`:

```css
@font-face { font-family: 'Paper Mono'; src: url("https://cdn.jsdelivr.net/gh/paper-design/paper-mono@v1.000/fonts/webfonts/PaperMono%5Bwght%5D.woff2") format('woff2'); font-weight: 100 800; font-display: swap; }
```

Copy the URL exactly. `self_check.py` and the skin linter accept this one address and refuse every other external `url()`.

### Font source

This setting decides whether a figure makes any network request. A saved profile carries it.

Font source: `web`

| Value | What ships | Network |
|---|---|---|
| `web` (default) | The Google Fonts `<link>` and the Paper Mono `@font-face` above | `fonts.googleapis.com`, `fonts.gstatic.com` and `cdn.jsdelivr.net` |
| `system` | Neither; each stack falls back to the platform's faces | None |

Choose `system` when the user asks for offline output, system fonts or no Google Fonts, or when the line above says `system`. Then:

- Remove the `<link>` and the `@font-face`, and the `@import` in exports. Keep every `font-family` stack: each ends in a generic family, and a viewer with these fonts installed still gets them.
- Keep the normal label padding, because fallback faces have other widths.
- Export with `python3 scripts/export_svg.py <file> --system-fonts`.
- Check with `python3 scripts/self_check.py --offline <file>`, which fails while either web font source is present.

The repository's render linter blocks the network by default, so shipped templates and examples are measured with fallback faces. For the real faces offline, install `Fraunces`, `IBM Plex Sans` and `Paper Mono` (all SIL Open Font License) and still choose `system`.

### Width of non-Latin text

Measure per character, never per script. A wide or full-width character (Hangul, Han, `（）「」，。：`) costs 1em. Any other character costs the Latin advance of its face: 0.60em in sans, 0.62em in mono (Paper Mono is 0.61em). Combining marks cost nothing. Add the costs, multiply by the font size, add padding, and round the box up to a multiple of 4.

In `주문 v2.1` two characters are wide and five are narrow. A count of Hangul, Latin letters and spaces would miss `2`, `.` and `1`. `verify-treemap.py` checks this width for treemap cell labels; for other types you have to check it yourself.

### Korean labels

`IBM Plex Sans` and `Fraunces` have no Hangul. Extend the stack on the element; do not change the skin.

```svg
<text font-family="'IBM Plex Sans', 'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif">결제 서비스</text>
```

A page title uses `'Fraunces', 'Noto Serif KR', serif`, so Latin and Hangul do not resolve to unrelated serifs. Both Noto faces are in the font link, so the file looks the same on every system; the local faces after them serve offline viewing.

For Hangul and for Han alike:

- Ports, protocols, field types and URLs stay Latin in mono. A sublabel written as prose may be translated, and then follows the last rule.
- Nothing is smaller than 12px. If a name does not fit, shorten the name.
- Arrow labels, eyebrows and legend text switch from tracked uppercase mono to 12px sans at weight 500, with no tracking or uppercase. The mask becomes 16px tall and as wide as the rule above gives.

### Traditional Chinese labels

```svg
<text font-family="'IBM Plex Sans', 'Noto Sans TC', 'PingFang TC', 'Microsoft JhengHei', sans-serif">請求項比對</text>
```

Titles use `'Fraunces', 'Noto Serif TC', serif`. Simplified Chinese uses `'Noto Sans SC'`, `'PingFang SC'` and `'Microsoft YaHei'`. The font link does not load an SC face, so it comes from the viewer's machine.

### Cyrillic labels

`IBM Plex Sans` includes Cyrillic; `Paper Mono` and `Fraunces` do not. Mono labels use `'Paper Mono', 'IBM Plex Mono', monospace`, with `&family=IBM+Plex+Mono:wght@400;500;600` added to the link. Sizes, tracking and uppercase stay as for Latin. Titles and italic callouts use `'Fraunces', 'Noto Serif', serif`. Put `'Noto Serif'` ahead of `'Noto Serif KR'` and `'Noto Serif TC'`: those faces also contain Cyrillic and would take it over.

Widths follow the rule above. Mono is exact. Sans is not: wide letters such as `Ж Ш Щ Ю Ы` run past 0.60em, so `Шкаф ODF-2`, budgeted at 72px at 12px, can draw wider. Look at it in a browser; no verifier sees the overshoot.

A label that must match something physical, such as a cabinet or a port, is printed exactly as on the thing. Do not transliterate it or change its case, even in a slot that is normally uppercase.

---

## Stroke, radius, spacing

| Token | Value | Use |
|---|---|---|
| `stroke-thin` | `0.8` | Tag-box outlines, leaf nodes |
| `stroke-default` | `1` | Most strokes |
| `stroke-strong` | `1.2` | Emphasis strokes |
| `radius-sm` | `4` | Small tags |
| `radius-md` | `6` | Node boxes |
| `radius-lg` | `8` | Containers, rings |
| `grid` | `4` | Every coord, size, and gap is divisible by 4 (hard rule) |

---

## Node type → treatment

Name these in type references instead of repeating colours.

| Type | Fill | Stroke |
|---|---|---|
| `focal` (1–2 max) | `accent-tint` | `accent` |
| `backend` | `#ffffff` (white) | `ink` |
| `store` | `ink @ 0.05` | `muted` |
| `external` | `ink @ 0.03` | `ink @ 0.30` |
| `input` | `muted @ 0.10` | `soft` |
| `optional` | `ink @ 0.02` | `ink @ 0.20` dashed `4,3` |
| `security` | `accent @ 0.05` | `accent @ 0.50` dashed `4,4` |

---

## Customizing the skin

- Run [onboarding](onboarding.md) with a URL, a skill or a folder.
- Edit the token tables by hand, then run `scripts/verify-contrast.py` and the pre-output checklist.
- Paste your design tokens into a new section and map them to the roles above.
- Save and switch named skins, or bind one to a project, with [`profiles.md`](profiles.md).

Whatever the skin:

- Every text role clears 4.5:1 on `paper` in both skins.
- There is one accent. A second one removes the focal signal.
- A brand with many colours contributes paper, ink and accent. The rest become muted tints.
- There are three families: serif, sans and mono. If the brand is all sans, keep `Fraunces` for `title` and `callout`.
- Paper is a warm off-white, not pure white.
- The 22×22 dot pattern (ink at about 10%) is an option for editorial pages. The default is plain `paper`.
- The figure sits on the page with no container box. The framed variant is opt-in ([layout-budget.md](layout-budget.md)).
