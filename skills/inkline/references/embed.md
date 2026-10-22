# Embed in a doc site

Put an exported diagram into a docs site, README or wiki page so it follows the site's light/dark theme. **Manual only — never run unprompted.**

## Trigger

Load this file when the user asks to embed, include, add or publish a diagram in GitHub, MkDocs, Docusaurus, Astro / Starlight, VitePress, Notion or Confluence ("put this in our README", "add it to the docs site", "how do I show the dark version in dark mode").

## Procedure

1. **Export first.** Embeds point at exported files, never at the diagram HTML. Follow [export.md](export.md):
   - Sites that switch theme with a toggle (MkDocs Material, Docusaurus, Starlight, VitePress) need **two SVGs**: a light source and its `-dark` twin, or an auto-theme source exported once and its PNG pair if the site cannot show SVG.
   - GitHub and plain Astro follow the reader's OS scheme. One **auto-theme SVG** already does that inside `<img>`; two files work too.
   - Notion and Confluence: export a **PNG** at scale 2.
2. **Generate the snippet.** From this skill's directory:

   ```
   python3 scripts/embed_snippet.py <diagram.svg> [--dark <diagram-dark.svg>] [--site SITE] [--alt TEXT] [--relative-to DIR]
   ```

   `SITE` is `github`, `mkdocs`, `docusaurus`, `starlight`, `astro`, `vitepress`, `notion`, `confluence` or `all` (default). Set `--relative-to` to the folder of the page that will hold the snippet, so paths resolve from there. Alt text defaults to `alt_text.py`'s short alt (the SVG `<title>`, plus the diagram type when the `<desc>` names one); it is escaped for each syntax. Add `--long` to also print a collapsible text description (a `<details>` block of the groups and connections) for pages that can carry one.
3. **Hand over the snippet and its one setup note** (below). Don't edit the user's site config unless they ask.

## What each site gets

| Site | Light + dark | Setup note |
|---|---|---|
| GitHub README / wiki | `<picture>` with a `prefers-color-scheme: dark` source | Follows the reader's GitHub theme |
| MkDocs (Material) | two images with `#only-light` / `#only-dark` | Needs Material for MkDocs |
| Docusaurus (MDX) | `<ThemedImage>` with `useBaseUrl` | Paths are relative to `static/` (the script drops a leading `static/`) |
| Astro / Starlight | `<img>` pair with `dark:sl-hidden` / `light:sl-hidden` | Files go in `public/`; plain Astro gets `<picture>` |
| VitePress | `<img>` pair with `inkline-light` / `inkline-dark` | Add the printed one-line CSS rule to `.vitepress/theme/custom.css` |
| Notion | upload guidance | No theme switch for images: pick the palette that matches the page |
| Confluence | upload guidance | Set alt text in the image properties |

With one SVG and no `--dark`, every Markdown site gets a plain `![alt](path.svg)`.

## Edge cases

- **Site toggle vs OS scheme:** an auto-theme SVG inside `<img>` follows the OS, not a site's manual toggle. If the site has a toggle, export light and dark files and pass `--dark`.
- **Relative paths with spaces** are percent-encoded in Markdown snippets and left as-is in HTML attributes.
- **SVG blocked by the host** (some wikis strip SVG uploads): use the PNG export with the same snippet; the script accepts `.png` inputs.
- **Inlining several SVGs in one page** is safe: export namespaces `<defs>` IDs (see [export.md § Scope](export.md#scope)).

## What this never does

- Edits the site's config, theme CSS or build files on its own.
- Embeds the diagram HTML in an `<iframe>` or inlines a `<script>`.
- Uploads anything to Notion, Confluence or any other service.
