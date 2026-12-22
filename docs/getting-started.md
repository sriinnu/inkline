# Getting started with Inkline

Inkline turns a sentence like *"draw the architecture of our order service"* into a polished diagram: one
self-contained HTML file with inline SVG, in one house style, exportable to SVG or PNG.

This guide takes you from nothing to your first diagram in about five minutes.

1. [Before you start](#1-before-you-start)
2. [Install for your agent](#2-install-for-your-agent): Claude Code · Codex · Pi · OpenChamber / OpenCode · ribhu · claude.ai
3. [Your first diagram](#3-your-first-diagram)
4. [Export, import and brand profiles](#4-export-import-and-brand-profiles)
5. [Update and uninstall](#5-update-and-uninstall)
6. [Troubleshooting](#6-troubleshooting)

---

## 1. Before you start

| You need | Why | Check |
|---|---|---|
| **Git** | Every host clones the public repo | `git --version` |
| **Python 3.10+** | Export, import and the installer script | `python --version` |
| **Playwright + Chromium** *(optional)* | Only for PNG export | `python -c "import playwright"` |

To enable PNG export:

```bash
pip install playwright
python -m playwright install chromium
```

> **One host, one route.** Install Inkline in each agent through exactly one of the routes below. Mixing
> routes (for example a plugin *and* a copied skill folder) makes the agent see the skill twice.

---

## 2. Install for your agent

**One command for every agent.** From a clone, `python3 scripts/install.py` shows which agents you have and where Inkline
is installed; `python3 scripts/install.py install` installs it into each one through the route below, and `update` and
`uninstall` work the same way. Name agents to limit it (`install codex ribhu`); add `--dry-run` to see the commands first.
Without a clone:

```bash
curl -fsSL https://raw.githubusercontent.com/sriinnu/inkline/main/scripts/install.py | python3 - install
```

That keeps a clone in `~/.inkline/src` for the folder-based agents. The per-agent steps below are what it runs.
On Windows PowerShell: `irm https://raw.githubusercontent.com/sriinnu/inkline/main/scripts/install.py | python - install`. Without Python, `npx skills add sriinnu/inkline -g -s inkline`
installs the skill folder (skill only; the scripts for export and import still need Python).

Jump to yours. Every route installs the same skill folder, `skills/inkline/`.

### Claude Code

```bash
claude plugin marketplace add sriinnu/inkline
claude plugin install inkline@inkline
```

**Check:** `claude plugin list` shows `inkline@inkline ✔ enabled`. Start a **new session**, then run
`/inkline:doctor`.

**Commands:** `/inkline:export-diagram`, `/inkline:import-mermaid`, `/inkline:import-drawio`,
`/inkline:import-excalidraw`, `/inkline:profile`, `/inkline:doctor`.

### Codex

```bash
codex plugin marketplace add sriinnu/inkline
codex plugin add inkline@inkline
```

**Check:** `codex plugin list` shows `inkline`. Start a new session.

**Commands:** none. Just ask for a diagram in chat; Codex loads the skill on its own.

### Pi

```bash
pi install git:github.com/sriinnu/inkline
```

**Check:** `pi list` shows the package. Start a new session, then run `/doctor`.

**Commands:** `/export-diagram`, `/import-mermaid`, `/import-drawio`, `/import-excalidraw`, `/profile`, `/doctor`.

### OpenChamber / OpenCode

OpenChamber runs on OpenCode, so both read OpenCode's skill folder. Clone once, then run the installer:

```bash
git clone https://github.com/sriinnu/inkline.git ~/code/inkline
python ~/code/inkline/scripts/install-skill.py opencode
```

This copies the skill to `~/.config/opencode/skills/inkline`. Add `--link` instead to link your clone, so
`git pull` updates it in place.

**Check:** restart OpenChamber (or OpenCode) and ask *"which skills do you have?"*. `inkline` should be listed.

**Commands:** none. Ask in chat.

### ribhu

Inside ribhu:

```text
/skills add sriinnu/inkline --skill inkline
```

That fetches the skill into `~/.ribhu/skills/inkline` and allows it.

To also get the slash commands, run the installer from a clone, then allow the skill and restart ribhu:

```bash
git clone https://github.com/sriinnu/inkline.git ~/code/inkline
python ~/code/inkline/scripts/install-skill.py ribhu
```

```text
/skills allow inkline
```

**Check:** `/skills` lists `inkline` as allowed; `/commands` lists the `/inkline-*` commands.

**Commands:** `/inkline-export`, `/inkline-import-mermaid`, `/inkline-import-drawio`,
`/inkline-import-excalidraw`, `/inkline-profile`, `/inkline-doctor`.

> ribhu ties an allow to the exact contents of `SKILL.md`. After every Inkline update, run
> `/skills allow inkline` again.

### Kiro, Qwen Code, Cline

Each reads its own folder (`~/.kiro/skills`, `~/.qwen/skills`, `~/.cline/skills`):

```bash
python ~/code/inkline/scripts/install-skill.py kiro     # or qwen, cline
```

### claude.ai (chat and Cowork)

claude.ai cannot install from GitHub, so you upload the skill as a zip. Build it from a clone:

```bash
python scripts/package-skill.py   # writes dist/inkline-skill.zip
```

Then in claude.ai open **Settings → Capabilities → Skills** and upload `dist/inkline-skill.zip` as a new skill. Skills are per account, so one upload covers both chat and Cowork.

The upload accepts at most 200 files, so the zip leaves out the gallery and the examples that the picker does not load;
the templates stay, so every variant can still be drawn. There are no slash commands here: ask in chat, for example
*"draw an architecture diagram of …"*. The diagram itself is HTML/SVG and works fully; exports that need
Playwright (PNG, PDF, carousel) do not run in claude.ai.

**Check:** **inkline** is listed and switched on under Skills, and in a new chat *"draw a sequence diagram of a login
flow"* produces an Inkline diagram.

### Any other agent that reads `~/.agents/skills`

Codex, Gemini CLI, GitHub Copilot, Cursor, Windsurf, Roo, Kilo, Factory Droid, Goose, OpenCode, Pi, Zed, Junie,
Augment and Amp all read this one folder,
so a single install covers every one of them:

```bash
python ~/code/inkline/scripts/install-skill.py agents
```

Codex reads it too, so skip the Codex plugin when you use this route (`install.py` does that for you).

---

## 3. Your first diagram

Open your agent **in the project you want to draw** and describe the diagram:

```text
Draw an architecture diagram of this repo: services, data stores, and how requests flow.
```

```text
Make a sequence diagram of the login flow, from browser to Keycloak to the API.
```

```text
Gantt chart for the Q1 roadmap: discovery in January, build in February, rollout in March.
```

What happens:

1. **Style question (first time per project).** Inkline asks whether to customize the look. Answer
   **"keep default"** for the Inkline style, or give a website URL and it will match that brand.
2. **Plan.** It states the diagram type and size, and what it will leave out to keep the diagram readable.
   Redirect it here if needed.
3. **Output.** A single `.html` file. Open it in any browser.

Good habits:

- **Whole codebase?** Use the from-repo command (§4). It marks every hop as verified in code, documented only, or inferred, and asks before drawing.
- **Industrial work:** ask for a *UNS topic tree*, *Purdue levels* or *ISA-18.2 alarm lifecycle* to get the industrial variants.
- **Dark mode:** ask for an *auto-theme* diagram to get one file that follows the reader's light/dark setting.

- **Name the type** if you know it: architecture, sequence, state machine, ER, Gantt, swimlane, Sankey…
  There are 58; see the README.
- **Say where to save it**, for example *"save to docs/diagrams/"*.
- **Ask for one diagram at a time.** Above 9 boxes, Inkline splits into an overview plus a detail diagram.

---

## 4. Export, import and brand profiles

| Task | Claude Code | Pi | ribhu | Codex / OpenChamber |
|---|---|---|---|---|
| Export to SVG / PNG | `/inkline:export-diagram file.html` | `/export-diagram file.html` | `/inkline-export file.html` | *"export file.html to svg and png"* |
| Redraw Mermaid | `/inkline:import-mermaid file.mmd` | `/import-mermaid file.mmd` | `/inkline-import-mermaid file.mmd` | *"redraw this mermaid as an inkline diagram"* |
| Redraw draw.io | `/inkline:import-drawio file.drawio` | `/import-drawio file.drawio` | `/inkline-import-drawio file.drawio` | *"redraw this draw.io file"* |
| Redraw Excalidraw | `/inkline:import-excalidraw file.excalidraw` | `/import-excalidraw …` | `/inkline-import-excalidraw …` | *"redraw this excalidraw board"* |
| Brand profiles | `/inkline:profile` | `/profile` | `/inkline-profile` | *"save this look as profile acme"* |
| Diagram a whole repo | `/inkline:from-repo . "PLC to frontend"` | `/from-repo . …` | `/inkline-from-repo . …` | *"diagram this repo, focus on the data path"* |

Export flags: `--svg-only`, `--png-only`, `--scale=1|2|3`, `--output=<path>`. PNG needs Playwright (§1).

**Brand profiles** keep one look per client or project without touching the default skin. They are saved in
`~/.inkline/profiles/`, and a project picks one with a `.inkline` marker file.

---

## 5. Update and uninstall

| Host | Update | Uninstall |
|---|---|---|
| Claude Code | `claude plugin marketplace update inkline`, then `claude plugin update inkline@inkline` | `claude plugin uninstall inkline@inkline` |
| Codex | `codex plugin marketplace upgrade inkline` | `codex plugin remove inkline@inkline` |
| Pi | `pi update git:github.com/sriinnu/inkline` | `pi remove git:github.com/sriinnu/inkline` |
| OpenChamber / OpenCode | `git pull` in the clone, then rerun `install-skill.py opencode` (not needed with `--link`) | `python scripts/install-skill.py opencode --uninstall` |
| ribhu | `git pull`, rerun `install-skill.py ribhu`, then `/skills allow inkline` | `python scripts/install-skill.py ribhu --uninstall`, then `/skills revoke inkline` |
| claude.ai (chat and Cowork) | `git pull`, run `python scripts/package-skill.py`, then in **Settings → Capabilities → Skills** remove the old **inkline** and upload the new `dist/inkline-skill.zip` | Remove **inkline** in **Settings → Capabilities → Skills** |

Start a new agent session after any update (a new chat or Cowork task in claude.ai). `python3 scripts/install.py update`
updates every local agent at once; claude.ai always needs the zip re-uploaded by hand.

---

## 6. Troubleshooting

| Symptom | Fix |
|---|---|
| The skill or commands don't show up | Start a **new session**; skills load at session start |
| `Repository not found` / clone error | Check `git ls-remote https://github.com/sriinnu/inkline` works; behind a proxy, set `HTTPS_PROXY` |
| The skill appears twice | Two install routes for one host (see §1). Uninstall one |
| ribhu lists the skill as *held* | Run `/skills allow inkline` (needed again after every update) |
| PNG export says Playwright is missing | Install it (§1). SVG export works without it |
| Fonts look different offline | Diagrams load Fraunces and IBM Plex Sans from Google Fonts, and Paper Mono from jsDelivr. Ask for *"system fonts"* for offline output |
| Something else | Run the doctor command for your host (`/inkline:doctor`, `/doctor`, `/inkline-doctor`) and share its output |
