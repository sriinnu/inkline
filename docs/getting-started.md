# Getting started with Inkline

Inkline turns a sentence like *"draw the architecture of our order service"* into a polished diagram: one
self-contained HTML file with inline SVG, in one house style, exportable to SVG or PNG.

This guide takes you from nothing to your first diagram in about five minutes.

1. [Before you start](#1-before-you-start)
2. [Install for your agent](#2-install-for-your-agent): one command, then the steps for each agent, for [any other agent](#any-other-agent) and for [one project only](#one-project-only)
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

**One command for every agent.** This finds the coding agents on your machine and installs Inkline into each one:

```bash
curl -fsSL https://raw.githubusercontent.com/sriinnu/inkline/main/scripts/install.py | python3 - install
```

On Windows PowerShell:

```powershell
irm https://raw.githubusercontent.com/sriinnu/inkline/main/scripts/install.py | python - install
```

Then start a new session in the agent and ask *"which skills do you have?"*. `inkline` should be in the answer.

| You want to | Change the end of the command to |
|---|---|
| See which agents you have, and where Inkline is | `status` |
| See the commands without running them | `install --dry-run` |
| Install into some agents only | `install claude agents` |
| Update everywhere | `update` |
| Remove it from everywhere, or from one agent | `uninstall`, or `uninstall codex` |

An agent that is only an editor extension, such as Cline, is not found automatically: name it, `install cline`.

From a clone, `python3 scripts/install.py` takes the same words. Without a clone, the script keeps its own in `~/.inkline/src`.
Without Python, `npx skills add sriinnu/inkline -g -s inkline` installs the skill folder, but import and export still need Python.

**Which name is my agent?**

| Agent | Name for `install.py` | See that it loaded |
|---|---|---|
| [Claude Code](#claude-code) | `claude` | `claude plugin list` |
| [Codex](#codex) | `codex` | `codex plugin list`, or `/skills` |
| [Pi](#pi) | `pi` | `pi list` |
| [OpenCode, OpenChamber](#openchamber--opencode) | `opencode` | ask in chat |
| [ribhu](#ribhu) | `ribhu` | `/skills` |
| [Kiro](#kiro-qwen-code-cline) | `kiro` | the Agent Steering & Skills panel |
| [Qwen Code](#kiro-qwen-code-cline) | `qwen` | `/skills` |
| [Cline](#kiro-qwen-code-cline) | `cline` | the Skills tab |
| [Cursor](#agents-that-share-one-folder) | `agents` | ask in chat |
| [GitHub Copilot](#agents-that-share-one-folder) | `agents` | ask in chat |
| [Gemini CLI](#agents-that-share-one-folder) | `agents` | `gemini skills list` |
| [Windsurf (now Devin Desktop)](#agents-that-share-one-folder) | `agents` | Customize page, Skills tab |
| [Roo Code](#agents-that-share-one-folder) | `agents` | ask in chat |
| [Kilo](#agents-that-share-one-folder) | `agents` | ask in chat |
| [Factory Droid](#agents-that-share-one-folder) | `agents` | `/skills` |
| [Goose](#agents-that-share-one-folder) | `agents` | `goose skills list` |
| [Zed](#agents-that-share-one-folder) | `agents` | Settings, AI, Skills |
| [Junie](#agents-that-share-one-folder) | `agents` | `/skills` |
| [Augment](#agents-that-share-one-folder) | `agents` | ask in chat |
| [Amp](#agents-that-share-one-folder) | `agents` | `amp skills list` |
| [claude.ai](#claudeai-chat-and-cowork) | none, upload a zip | the Skills page |
| [Anything else](#any-other-agent) | none, copy the folder | ask in chat |

The sections below are the same routes by hand. Every one installs the same skill folder, `skills/inkline/`.

### Claude Code

```bash
claude plugin marketplace add sriinnu/inkline
claude plugin install inkline@inkline
```

**Check:** `claude plugin list` shows `inkline@inkline ✔ enabled`. Start a **new session**, then run
`/inkline:doctor`.

**Commands:** `/inkline:export-diagram`, `/inkline:import-mermaid`, `/inkline:from-repo`, `/inkline:diff`, `/inkline:profile`, `/inkline:doctor`, and `/inkline:import-*` for the other formats in the [README](../README.md#use).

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

**Commands:** `/export-diagram`, `/import-mermaid`, `/from-repo`, `/diff`, `/profile`, `/doctor`, and `/import-*` for the other formats in the [README](../README.md#use).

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

**Commands:** `/inkline-export`, `/inkline-import-mermaid`, `/inkline-from-repo`, `/inkline-diff`, `/inkline-profile`, `/inkline-doctor`, and `/inkline-import-*` for the other formats in the [README](../README.md#use).

> ribhu ties an allow to the exact contents of `SKILL.md`. After every Inkline update, run
> `/skills allow inkline` again.

### Kiro, Qwen Code, Cline

Each reads its own folder (`~/.kiro/skills`, `~/.qwen/skills`, `~/.cline/skills`). Clone once, then run the installer:

```bash
git clone https://github.com/sriinnu/inkline.git ~/code/inkline
python ~/code/inkline/scripts/install-skill.py kiro     # or qwen, cline
```

**Check:** start a new session. Kiro lists skills in its Agent Steering & Skills panel, Qwen Code with `/skills`, and Cline in its Skills tab.

**Commands:** none. Ask in chat.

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

### Agents that share one folder

Cursor, GitHub Copilot, Gemini CLI, Windsurf, Roo Code, Kilo, Factory Droid, Goose, Zed, Junie, Augment and Amp all read
`~/.agents/skills`, so one copy covers them:

```bash
git clone https://github.com/sriinnu/inkline.git ~/code/inkline
python ~/code/inkline/scripts/install-skill.py agents
```

**Check:** start a new session and use the check for your agent in the table above.

**Commands:** none. Ask in chat.

Codex, OpenCode, Pi and Qwen Code read this folder too. `install.py` uses the shared copy for Codex, OpenCode and Qwen Code when you also have one
of the agents above. If Codex, OpenCode or Pi already has its own copy, `install.py` skips the shared folder and says so. To move
to one shared copy, run `uninstall` for that agent and then `install agents`. Pi loses its slash commands that way; to keep them, use
`install agents --force`, and Pi may then list the skill twice.

### Any other agent

Inkline is a plain folder with a `SKILL.md`, the open [Agent Skills](https://agentskills.io) format. Clone it first:

```bash
git clone https://github.com/sriinnu/inkline.git ~/code/inkline
```

- **The agent reads skills from its own folder:** copy `~/code/inkline/skills/inkline` into that folder, so that it holds `inkline/SKILL.md`.
- **The agent has no skills, only a rules file** such as `AGENTS.md`: add this line to the file, with the full path to your clone:

  ```text
  When I ask for a diagram, read /home/me/code/inkline/skills/inkline/SKILL.md and follow it.
  ```

The agent must be able to read files and write one. To export and import, it must also be able to run Python.

### One project only

To give Inkline to everybody who works on a repository, commit the skill folder to it:

```bash
mkdir -p .agents/skills
cp -r ~/code/inkline/skills/inkline .agents/skills/
```

Codex, Cursor, GitHub Copilot, Gemini CLI, Windsurf, Roo Code, Kilo, Factory Droid, Goose, Zed, Junie, Augment, Amp, OpenCode, Kiro and Qwen Code
read `.agents/skills` in a project. Claude Code and Cline read `.claude/skills` instead. The folder is about 7 MB. To update it, copy it again.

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
| Kiro, Qwen Code, Cline | `git pull` in the clone, then rerun `install-skill.py kiro` (or `qwen`, `cline`) | `python scripts/install-skill.py kiro --uninstall` |
| Agents that share `~/.agents/skills` | `git pull` in the clone, then rerun `install-skill.py agents` | `python scripts/install-skill.py agents --uninstall` |
| Any other agent, or one project | `git pull` in the clone, then copy the folder again | Delete the `inkline` folder you copied, or the line in the rules file |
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
| One agent has Inkline and another does not | Run `install.py` with no words after it to see where it is, then `install` with the name from the table in §2 |
| The skill appears twice | Two install routes for one host (see §1). Uninstall one |
| ribhu lists the skill as *held* | Run `/skills allow inkline` (needed again after every update) |
| PNG export says Playwright is missing | Install it (§1). SVG export works without it |
| Fonts look different offline | Diagrams load Fraunces and IBM Plex Sans from Google Fonts, and Paper Mono from jsDelivr. Ask for *"system fonts"* for offline output |
| Something else | Run the doctor command for your host (`/inkline:doctor`, `/doctor`, `/inkline-doctor`) and share its output |
