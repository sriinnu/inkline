# Third-party licenses

The Inkline plugin itself is MIT-licensed (see [`LICENSE`](LICENSE)). It bundles content from the following third-party sources, redistributed under their respective licenses.

## Tabler Icons

- **License:** MIT
- **Upstream:** https://github.com/tabler/tabler-icons
- **Used in:** stroked icons in `skills/inkline/references/primitive-icons.md` and `skills/inkline/assets/icons.html` (categories: Compute, People, Network, Data, Kubernetes, Action, DevOps, plus the stroked Brand outlines for Docker, Terraform, AWS, Azure, GitHub).

The MIT license is reproduced in full at https://github.com/tabler/tabler-icons/blob/main/LICENSE.

## Simple Icons

- **License:** CC0 1.0 Universal (Public Domain Dedication)
- **Upstream:** https://github.com/simple-icons/simple-icons
- **Used in:** filled brand silhouettes in `skills/inkline/references/primitive-icons.md` and `skills/inkline/assets/icons.html` (Kubernetes, Google Cloud, PostgreSQL, Nginx, Gitea, Keycloak, MinIO, Apache NiFi, Apache Airflow, Trino, Apache Superset, Jupyter, Python, R).

The CC0 dedication is reproduced in full at https://github.com/simple-icons/simple-icons/blob/develop/LICENSE.md.

## log-z/logos

- **License:** MIT
- **Upstream:** https://github.com/log-z/logos/tree/main/website-logos
- **Used in:** filled brand silhouettes that aren't carried by Simple Icons or Tabler — currently MySQL, Redis, and StarRocks. Source SVGs are 100×100 with embedded `<style>` + class-based fills; the build script strips the style block and rewrites class refs to `currentColor` for monochrome consistency.

The MIT license is reproduced in full at https://github.com/log-z/logos/blob/main/LICENSE.

## Devicon

- **License:** MIT
- **Upstream:** https://github.com/devicons/devicon
- **Used in:** the RStudio and SPSS icons in `scripts/vendor/icons/devicon/`.

The MIT license is reproduced in full at https://github.com/devicons/devicon/blob/master/LICENSE.

## Fraunces, IBM Plex Sans, Paper Mono

- **License:** SIL Open Font License 1.1
- **Upstream:** https://github.com/undercasetype/Fraunces https://github.com/IBM/plex and https://github.com/paper-design/paper-mono
- **Used in:** the default skin's typography. Generated diagrams load the first two from Google Fonts and Paper Mono from jsDelivr at view time (or fall back to system fonts in `system` font mode); `assets/logo-wordmark*.svg` names Fraunces as live text. No font file is bundled.

The licenses are reproduced in full at https://github.com/google/fonts/blob/main/ofl/fraunces/OFL.txt, https://github.com/IBM/plex/blob/master/LICENSE.txt and https://github.com/paper-design/paper-mono/blob/v1.000/OFL.txt.

## diagram-design

- **License:** MIT
- **Upstream:** https://github.com/cathrynlavery/diagram-design (v2.6.74)
- **Used in:** Inkline's skill structure, diagram-type references, templates, and verification scripts derive from this project. Its copyright notice is retained in [`LICENSE`](LICENSE).

## One-off sourced icons

The `scripts/vendor/icons/url/` directory contains one-off sourced icons for SAS, from [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:SAS_logo_horiz.svg) (public domain), and Stata, from the [IcePanel Technology Icons collection](https://icon.icepanel.io/Technology/svg/Stata.svg) published via techicons.dev. Their provenance is recorded here; use of these product marks is covered by the Trademarks note below.

## Trademarks

Brand logos remain the trademarks of their respective owners. Their inclusion in this icon set is for documentation and illustrative use only. The presence of a brand mark in this repository does not imply endorsement, sponsorship, or affiliation.
