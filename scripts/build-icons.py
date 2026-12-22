#!/usr/bin/env python3
"""Build the icon catalog (references/primitive-icons.md) and gallery (assets/icons.html).

The generic icons are ours: scripts/icons/<name>.svg, thin lines with one solid part. Edit
the file and run this. Logos are read from scripts/vendor/icons, or downloaded there once
from a pinned upstream, and repainted with `currentColor`. Both outputs are committed.

Run: python scripts/build-icons.py (exit 1 if any icon is missing or unreadable)
"""

from __future__ import annotations

import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

# `python -I` leaves this folder off sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pageshell  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
MD_OUT = REPO / "skills/inkline/references/primitive-icons.md"
HTML_OUT = REPO / "skills/inkline/assets/icons.html"
VENDOR_DIR = REPO / "scripts/vendor/icons"
OWN_DIR = REPO / "scripts/icons"

# Upstreams are pinned to a commit or an exact npm version; bump them on purpose.
_TABLER = "https://raw.githubusercontent.com/tabler/tabler-icons/a4ce1404bc6d24d3c365afe7b258d6bf6f48d62d/icons/"
_SIMPLE = "https://raw.githubusercontent.com/simple-icons/simple-icons/dc7b10662a0a2cfdfc9305e2a2b06c023c30724a/icons/"
URLS = {
    "tabler": (_TABLER + "outline/{id}.svg", _TABLER + "{id}.svg"),
    "simple": (_SIMPLE + "{id}.svg", "https://cdn.jsdelivr.net/npm/simple-icons@16.35.0/icons/{id}.svg"),
    "logz": ("https://raw.githubusercontent.com/log-z/logos/6881928961b8782c37e4915d81e8f1b8538c062e/website-logos/{id}.svg",),
    "devicon": ("https://raw.githubusercontent.com/devicons/devicon/6a37858047b0e8d9c9c0e68f4a071fc410652e89/icons/{id}/{id}-{variant}.svg",),
    "url": ("{id}",),
}
# source: (name in credits, licence, repository), in the order the catalog credits them
CREDITS = {
    "tabler": ("Tabler Icons", "MIT", "https://github.com/tabler/tabler-icons"),
    "simple": ("Simple Icons", "CC0", "https://github.com/simple-icons/simple-icons"),
    "devicon": ("Devicon", "MIT", "https://github.com/devicons/devicon"),
    "logz": ("log-z/logos", "MIT", "https://github.com/log-z/logos"),
}

# One icon per line: name source/id | description. `inkline/` is our own, in scripts/icons.
# `url/` takes a full address, whose licence has to be checked by hand.
MANIFEST = {
    "Compute": """
        laptop     inkline/laptop     | User laptop or workstation.
        phone      inkline/phone      | Mobile phone or tablet client.
        desktop    inkline/desktop    | Desktop computer.
        server     inkline/server     | Physical server or VM host.
        container  inkline/container  | Container image or running instance.
        vm         inkline/vm         | Virtual machine.
    """,
    "People": """
        user   inkline/user   | End user or single actor.
        users  inkline/users  | Group / cohort / team.
        admin  inkline/admin  | Privileged user / admin.
        robot  inkline/robot  | Bot, agent, or automated process.
    """,
    "Network": """
        cloud          inkline/cloud          | Cloud provider or boundary.
        internet       inkline/internet       | Public internet.
        cdn            inkline/cdn            | CDN or edge cache.
        firewall       inkline/firewall       | Firewall or perimeter control.
        vpn            inkline/vpn            | VPN or encrypted tunnel.
        load-balancer  inkline/load-balancer  | Load balancer / traffic split.
        gateway        inkline/gateway        | API gateway or ingress door.
        dns            inkline/dns            | DNS / name resolution.
    """,
    "Data": """
        database  inkline/database  | Relational or document database.
        file      inkline/file      | Generic file.
        log       inkline/log       | Log file / event stream.
        queue     inkline/queue     | Message queue / FIFO.
        cache     inkline/cache     | Cache layer.
        bucket    inkline/bucket    | Object storage / S3 bucket.
        backup    inkline/backup    | Backup or snapshot.
        search    inkline/search    | Search index / query.
    """,
    "Kubernetes": """
        pod         inkline/pod         | Pod (smallest deployable unit).
        node        inkline/node        | Cluster node.
        service     inkline/service     | K8s service / virtual endpoint.
        deployment  inkline/deployment  | Deployment rollout.
        ingress     inkline/ingress     | Ingress controller / route in.
        volume      inkline/volume      | Persistent volume.
    """,
    "Action": """
        api       inkline/api       | API surface / endpoint.
        request   inkline/request   | Outbound request.
        response  inkline/response  | Inbound response.
        sync      inkline/sync      | Sync / reconcile loop.
        lock      inkline/lock      | Locked / authenticated.
        key       inkline/key       | Key / secret.
        alert     inkline/alert     | Warning / paged alert.
    """,
    "DevOps": """
        git-branch  inkline/git-branch  | Branch / fork point.
        terminal    inkline/terminal    | Shell / CLI.
        pipeline    inkline/pipeline    | CI/CD pipeline.
        bug         inkline/bug         | Bug / defect.
        monitoring  inkline/monitoring  | Metrics / observability.
        test        inkline/test        | Test / experiment.
    """,
    # Logos are never redrawn. Tabler has some as outlines; Simple Icons fills the rest.
    "Brand": """
        docker            tabler/brand-docker        | Docker engine / image.
        terraform         tabler/brand-terraform     | Terraform IaC.
        aws               tabler/brand-aws           | Amazon Web Services.
        azure             tabler/brand-azure         | Microsoft Azure.
        github            tabler/brand-github        | GitHub.
        kubernetes        simple/kubernetes          | Kubernetes.
        gcp               simple/googlecloud         | Google Cloud.
        postgres          simple/postgresql          | PostgreSQL.
        redis             logz/redis                 | Redis.
        nginx             simple/nginx               | Nginx.
        gitea             simple/gitea               | Gitea self-hosted git.
        keycloak          simple/keycloak            | Keycloak identity / SSO.
        active-directory  inkline/active-directory   | Active Directory / LDAP identity directory.
        minio             simple/minio               | MinIO S3-compatible object storage.
        mysql             logz/mysql                 | MySQL.
        oracle            simple/oracle              | Oracle Database.
        sqlserver         simple/microsoftsqlserver  | Microsoft SQL Server.
        sqlite            simple/sqlite              | SQLite embedded database.
        hive              simple/apachehive          | Apache Hive data warehouse.
        starrocks         logz/starrocks             | StarRocks MPP analytical DB.
    """,
    "Data stack": """
        nifi      simple/apachenifi                            | Apache NiFi data flow.
        airflow   simple/apacheairflow                         | Apache Airflow scheduler / DAG runner.
        hop       url/https://hop.apache.org/img/hop-logo.svg  | Apache Hop data orchestration / ETL.
        pentaho   url/https://cdn.worldvectorlogo.com/logos/pentaho-2.svg  | Pentaho PDI (Kettle) ETL & data integration.
        dagster   url/https://cdn.prod.website-files.com/681399f654933b29e12fb8bd/6a04996c4dd28c8ad73bbf3d_Dagster%20Icon.svg  | Dagster data orchestration platform.
        trino     simple/trino                                 | Trino distributed SQL query engine.
        superset  simple/apachesuperset                        | Apache Superset BI / dashboards.
        redash    simple/redash                                | Redash open-source BI & dashboards.
        tableau   simple/tableau                               | Tableau data visualization.
        powerbi   simple/powerbi                               | Microsoft Power BI.
        jupyter   simple/jupyter                               | Jupyter / JupyterLab notebooks.
    """,
    "Language": """
        python  simple/python  | Python.
        r       simple/r       | R statistical language.
        sql     inkline/sql    | SQL / generic relational query.
    """,
    "Statistical tools": """
        spss     devicon:plain/spss     | IBM SPSS Statistics.
        sas      url/https://upload.wikimedia.org/wikipedia/commons/1/10/SAS_logo_horiz.svg  | SAS analytics platform.
        stata    url/https://icon.icepanel.io/Technology/svg/Stata.svg  | Stata statistical software.
        rstudio  devicon:plain/rstudio  | RStudio / Posit IDE for R and Python.
        qgis     simple/qgis            | QGIS open-source GIS platform.
    """,
    "File formats": """
        excel  inkline/excel  | Microsoft Excel spreadsheet.
        csv    inkline/csv    | Comma-separated values file.
        txt    inkline/txt    | Plain text file.
    """,
}


def _entry(line: str) -> tuple[str, str, str, str]:
    left, blurb = line.split("|", 1)
    slot, ref = left.split()
    source, _, ident = ref.partition("/")
    return slot, source, ident, blurb.strip()


ICONS = {category: [_entry(line) for line in text.strip().splitlines()] for category, text in MANIFEST.items()}


def vendor_path(slot: str, source: str, source_id: str) -> Path:
    """Where the downloaded SVG is cached."""
    kind, _, variant = source.partition(":")
    if kind == "inkline":
        return OWN_DIR / f"{source_id}.svg"
    if kind == "url":  # an address makes a poor file name, so the icon's own name is used
        return VENDOR_DIR / kind / (re.sub(r"[^\w\-]", "_", slot) + ".svg")
    suffix = f"-{variant or 'plain'}" if kind == "devicon" else ""
    return VENDOR_DIR / kind / f"{source_id}{suffix}.svg"


def fetch(url: str) -> str | None:
    request = urllib.request.Request(url, headers={"User-Agent": "inkline-build/1.0 (https://github.com)"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.read().decode("utf-8")
    except urllib.error.HTTPError:
        return None
    except urllib.error.URLError as error:
        print(f"  network error for {url}: {error}", file=sys.stderr)
        return None


def download(source: str, source_id: str) -> str | None:
    kind, _, variant = source.partition(":")
    for template in URLS.get(kind, ()):  # ours has no upstream
        raw = fetch(template.format(id=source_id, variant=variant or "plain"))
        if raw:
            return raw
    return None


HEX = r"#[0-9a-fA-F]{3,8}"
WHITES = {"#fff", "#ffffff", "white", "#fefefe", "#fdfdfd"}
FILLED = 'fill="currentColor"'
STROKED = 'fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"'


def _body(raw: str, payload: str, *drop: str) -> str:
    """What sits inside <svg>, without the named elements."""
    found = re.search(r"<svg\b[^>]*>(.*?)</svg>", raw, flags=re.DOTALL | re.IGNORECASE)
    if not found:
        raise ValueError(f"no <svg> in {payload}")
    body = found.group(1)
    for tag in drop:
        body = re.sub(rf"<{tag}\b[^>]*>.*?</{tag}>", "", body, flags=re.DOTALL | re.IGNORECASE)
    return body


def _view_box(raw: str) -> str:
    found = re.search(r"""\bviewBox\s*=\s*(["'])(.*?)\1""", raw, flags=re.IGNORECASE)
    return found.group(2).strip() if found else "0 0 128 128"


def _icon(body: str, paint: str = FILLED, view_box: str = "0 0 24 24") -> str:
    return (
        f'<svg aria-hidden="true" width="24" height="24" viewBox="{view_box}" '
        f'{paint}>{" ".join(body.split())}</svg>'
    )


def normalize_own(raw: str) -> str:
    return _icon(_body(raw, "own icon"), STROKED)


def normalize_tabler(raw: str) -> str:
    body = _body(raw, "Tabler payload")
    # Tabler's invisible bounding-box path.
    return _icon(re.sub(r'<path\s+stroke="none"[^/]*?/>', "", body), STROKED)


def normalize_simple(raw: str) -> str:
    return _icon(_body(raw, "Simple Icons payload"))


def normalize_url(raw: str) -> str:
    """Any other SVG: keep its viewBox, and keep white, which cuts shapes out of two-colour logos."""

    def paint(colour: str) -> str:
        return "#fff" if colour.lower() in WHITES else "currentColor"

    def inline(found: re.Match) -> str:
        quote, css = found.groups()
        css = re.sub(rf"(\bfill\s*:\s*)({HEX}|white)\b", lambda m: m[1] + paint(m[2]), css, flags=re.IGNORECASE)
        css = re.sub(rf"(\bstroke\s*:\s*){HEX}\b", r"\1currentColor", css, flags=re.IGNORECASE)
        return f"style={quote}{css}{quote}"

    body = _body(raw, "payload", "style", "title", "defs")
    # Editor canvas offsets would push the drawing outside its own viewBox.
    body = re.sub(r'\btransform="translate\([^"]+\)"', "", body)
    rewrites = (
        (r"""style\s*=\s*(["'])(.*?)\1""", inline),
        (rf"""\bfill\s*=\s*(["'])({HEX}|white)\1""", lambda m: f'fill="{paint(m[2])}"'),
        (rf"""\bstroke\s*=\s*(["']){HEX}\1""", 'stroke="currentColor"'),
        (r"""\bfill\s*=\s*(["'])none\1""", ""),
    )
    for pattern, replacement in rewrites:
        body = re.sub(pattern, replacement, body, flags=re.IGNORECASE)
    return _icon(body, view_box=_view_box(raw))


def normalize_devicon(raw: str) -> str:
    body = _body(raw, "Devicon payload", "style", "title")
    body = re.sub(rf'\b(fill|stroke)="{HEX}"', r'\1="currentColor"', body)
    return _icon(re.sub(r'\bclass="[^"]*"', FILLED, body), view_box=_view_box(raw))


def normalize_logz(raw: str) -> str:
    body = _body(raw, "log-z payload", "style")
    body = re.sub(rf'\bclass="st\d+"|\bfill="{HEX}"', FILLED, body)
    return _icon(body, view_box="0 0 100 100")


NORMALIZERS = {
    "inkline": normalize_own,
    "tabler": normalize_tabler,
    "simple": normalize_simple,
    "logz": normalize_logz,
    "devicon": normalize_devicon,
    "url": normalize_url,
}

INTRO = """# Icons (primitive)

A monochrome 24×24 icon library for IT/cloud diagrams. Each icon uses `currentColor` so it inherits ink from its parent SVG and adapts to the editorial skin or any user-onboarded brand palette.

## Usage

Find the icon by name (the `### name` headings below). Copy the fenced `<svg>` snippet into your diagram. Default size is 24×24; wrap in `<g transform="translate(x,y) scale(s)">` to position and resize. Set `color`, `fill`, or `stroke` on the parent group/SVG to control color.

Generic icons are drawn for Inkline: a 1.5px line and one solid part that says what the thing is. They stay readable down to 16px. Brand logos belong to their owners and most are filled, so don't mix the two in one diagram without a reason.

"""


def _credit(source: str, source_id: str) -> str:
    kind, _, variant = source.partition(":")
    if kind == "inkline":
        return "Inkline (MIT)"
    if kind == "url":
        domain = re.sub(r"https?://([^/]+)/.*", r"\1", source_id)
        return f"Direct fetch / `{domain}` — verify license before use"
    name, licence, _ = CREDITS[kind]
    suffix = f"-{variant or 'plain'}" if kind == "devicon" else ""
    return f"{name} / `{source_id}{suffix}` ({licence})"


def _cell(slot: str, icon: str, extra: str = "") -> str:
    return f'<div class="cell{extra}"><div class="icon">{icon}</div><div class="name">{slot}</div></div>'


def _load(slot: str, source: str, source_id: str) -> str | None:
    path = vendor_path(slot, source, source_id)
    cached = path.exists()
    print(f"  {'local  ' if cached else 'fetching'} {source}/{source_id} -> {slot}", file=sys.stderr)
    if cached:
        return path.read_text(encoding="utf-8")
    raw = download(source, source_id)
    if raw is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(raw, encoding="utf-8")
    return raw


def build() -> tuple[list[str], list[str], list[str]]:
    """Catalog chunks, gallery chunks and the icons that could not be produced."""
    catalog, gallery, misses = [INTRO], [], []
    for category, entries in ICONS.items():
        catalog.append(f"## {category}\n\n")
        gallery.append(f'<section class="cat"><h2>{category}</h2><div class="grid">')
        for slot, source, source_id, blurb in entries:
            raw = _load(slot, source, source_id)
            if raw is None:
                misses.append(f"{slot} <- {source}/{source_id}")
                catalog.append(f"### {slot}\n_NOT FOUND — please pick a fallback_\n\n")
                gallery.append(_cell(slot, "∅", " missing"))
                continue
            try:
                icon = NORMALIZERS[source.partition(":")[0]](raw)
            except ValueError as error:
                misses.append(f"{slot} <- {source}/{source_id} (parse: {error})")
                continue
            catalog.append(f"### {slot}\n{blurb}\n\n```svg\n{icon}\n```\n\nSource: {_credit(source, source_id)}\n\n")
            gallery.append(_cell(slot, icon))
        gallery.append("</div></section>")
    credits = "".join(f"- **{name}** — {licence} — {home}\n" for name, licence, home in CREDITS.values())
    catalog.append(
        f"---\n\n## License attribution\n\n- **Inkline** — MIT — the generic icons\n{credits}\n"
        "All libraries' licenses permit redistribution, including in this repository's MIT-licensed source. "
        "Brand logos retain their respective trademarks; this set is for documentation and illustrative use only.\n"
    )
    return catalog, gallery, misses


GALLERY_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Icon library · Inkline</title>
  <link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,400;1,9..144,400&family=IBM+Plex+Sans:wght@400;500;600&display=swap" rel="stylesheet">
  <style>
{FONT_FACE}
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    :root {
      --color-paper:   #f7f5f0;
      --color-paper-2: #ece9e1;
      --color-ink:     #1b2733;
      --color-muted:   #475a6b;
      --color-soft:    #56687a;
      --color-rule:    rgba(27,39,51,0.12);
      --color-accent:  #0d7a6a;
      --font-sans:     'IBM Plex Sans', system-ui, sans-serif;
      --font-serif:    'Fraunces', serif;
      --font-mono:     'Paper Mono', ui-monospace, monospace;
    }
    body {
      font-family: var(--font-sans);
      background: var(--color-paper);
      color: var(--color-ink);
      min-height: 100vh;
      padding: 3rem 2rem;
    }
    .container { max-width: 1200px; margin: 0 auto; }
    .header { margin-bottom: 2.5rem; }
    .eyebrow {
      font-family: var(--font-mono);
      font-size: 0.66rem;
      font-weight: 500;
      letter-spacing: 0.18em;
      text-transform: uppercase;
      color: var(--color-muted);
      margin-bottom: 0.75rem;
    }
    h1 {
      font-family: var(--font-serif);
      font-size: clamp(1.75rem, 3vw + 1rem, 2.5rem);
      font-weight: 400;
      letter-spacing: -0.02em;
      line-height: 1.1;
      margin-bottom: 0.5rem;
    }
    .subtitle {
      font-size: 1rem;
      line-height: 1.55;
      color: var(--color-muted);
      max-width: 64ch;
    }
    .cat { margin-top: 2.5rem; }
    .cat h2 {
      font-family: var(--font-serif);
      font-size: 1.25rem;
      font-weight: 400;
      margin-bottom: 1rem;
      padding-bottom: 0.5rem;
      border-bottom: 1px solid var(--color-rule);
      color: var(--color-ink);
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(6, 1fr);
      gap: 0.5rem;
    }
    @media (max-width: 980px) { .grid { grid-template-columns: repeat(4, 1fr); } }
    @media (max-width: 600px) { .grid { grid-template-columns: repeat(2, 1fr); } }
    .cell {
      background: #fff;
      border: 1px solid var(--color-rule);
      border-radius: 6px;
      padding: 1rem 0.5rem 0.75rem;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 0.5rem;
      color: var(--color-ink);
      transition: border-color 0.12s, color 0.12s;
    }
    .cell:hover { border-color: var(--color-accent); color: var(--color-accent); }
    .cell .icon { width: 48px; height: 48px; display: flex; align-items: center; justify-content: center; }
    .cell .icon svg { width: 100%; height: 100%; }
    .cell .name {
      font-family: var(--font-mono);
      font-size: 0.62rem;
      letter-spacing: 0.06em;
      color: var(--color-muted);
      text-align: center;
    }
    .cell.missing { opacity: 0.5; }
    .cell.missing .icon { font-size: 24px; color: var(--color-muted); }
    footer {
      margin-top: 3rem;
      padding-top: 1.5rem;
      border-top: 1px solid var(--color-rule);
      font-family: var(--font-mono);
      font-size: 0.72rem;
      letter-spacing: 0.06em;
      color: var(--color-soft);
    }
    footer a { color: inherit; text-decoration: underline dotted; }
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <p class="eyebrow">Icons · Inkline</p>
      <h1>Icon library</h1>
      <p class="subtitle">A small, monochrome library for IT/cloud illustrations. The generic icons are our own: a thin line and one solid part. Brand logos come from <a href="https://simpleicons.org" style="color:inherit">Simple Icons</a> (CC0), <a href="https://tabler.io/icons" style="color:inherit">Tabler Icons</a> (MIT) and others. Every icon uses <code>currentColor</code> so it inherits ink from its parent.</p>
    </div>
    {SECTIONS}
    <footer>
      Inkline · MIT · generic icons &nbsp;·&nbsp; Tabler Icons · MIT · github.com/tabler/tabler-icons &nbsp;·&nbsp; Simple Icons · CC0 · github.com/simple-icons/simple-icons &nbsp;·&nbsp; Devicon · MIT · github.com/devicons/devicon
    </footer>
  </div>
</body>
</html>
"""


def main() -> int:
    print("Building icon library…", file=sys.stderr)
    catalog, gallery, misses = build()
    face = pageshell.SHEET.splitlines()[0]
    page = GALLERY_TEMPLATE.replace("{FONT_FACE}", face).replace("{SECTIONS}", "\n".join(gallery))
    for path, text in ((MD_OUT, "".join(catalog)), (HTML_OUT, page)):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    total = sum(map(len, ICONS.values()))
    print(f"\nDone. {total - len(misses)}/{total} fetched.", file=sys.stderr)
    print(f"  primitive-icons.md: {MD_OUT}\n  icons.html:         {HTML_OUT}", file=sys.stderr)
    if not misses:
        return 0
    print(f"\n  {len(misses)} miss(es) — review and pick fallbacks:", file=sys.stderr)
    for miss in misses:
        print(f"    - {miss}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
