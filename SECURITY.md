# Security policy

## Supported versions

Only the latest release gets security fixes. Older versions are not patched.

| Version | Supported |
|---|---|
| Latest release and `main` | Yes |
| Older | No |

## Reporting a vulnerability

Do not open a public issue for a security problem.

Report it privately through GitHub's [private vulnerability reporting](https://github.com/sriinnu/inkline/security/advisories/new) (the **Security** tab, then **Report a vulnerability**). Only the maintainer sees the report. Include:

- What the problem is and which file or command it affects
- Steps to reproduce, or a small input file that triggers it
- The impact you expect

You can expect an acknowledgement within a few days. Fixes land on `main` first, then in a new release. Credit goes to the reporter unless they ask otherwise.

## Scope

In scope: the scripts in `skills/inkline/scripts/` and `scripts/`, the installer, the plugin manifests, and the commands and prompts.

Out of scope: the diagrams you create with Inkline, and third-party hosts and agents that run the skill.
