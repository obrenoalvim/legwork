<div align="center">

<img src=".github/logo.svg" alt="legwork logo" width="120" height="120">

# legwork

**Claude keeps the thinking. A free model does the typing.**<br>
A Claude Code skill that hands mechanical coding tasks to a free model in a jailed worker, so the token-heavy part stays off your Claude usage limit.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Tests](https://github.com/obrenoalvim/legwork/actions/workflows/test.yml/badge.svg)](https://github.com/obrenoalvim/legwork/actions/workflows/test.yml)
[![GitHub stars](https://img.shields.io/github/stars/obrenoalvim/legwork?style=flat&logo=github&color=FB7A5C)](https://github.com/obrenoalvim/legwork/stargazers)
[![Claude Code plugin](https://img.shields.io/badge/Claude_Code-plugin-5B5BD6)](#quick-start)

**English** · [Português](README.pt.md) · [Español](README.es.md)

[What it does](#what-it-does) · [Almost nothing to set up](#almost-nothing-to-set-up) · [Quick start](#quick-start) · [How it works](#how-it-works) · [The jail](#the-jail) · [Profiles](#profiles) · [FAQ](#faq)

<img src=".github/social-preview.png" alt="legwork: Claude keeps the thinking. A free model types." width="860">

</div>

---

You hit the Claude Code limit halfway through the day, and half of what burned it was typing: boilerplate, renames across 20 files, tests from a spec you already wrote. legwork lets Claude send that kind of task to a free model and spend its own tokens on the parts that need judgment.

## What it does

Claude spots a sub-task that is mechanical and fully specified. It writes a self-contained request, and legwork runs it through [Free Claude Code](https://github.com/Alishahryar1/free-claude-code), a local proxy that puts a free provider (NVIDIA NIM, Groq and others) behind the Claude Code CLI. The worker edits the files inside a jail. Claude reads the diff, runs the tests, fixes what needs fixing and records a verdict.

```
Created greet.py with a greet(name) function that returns 'Hello, <name>!'.

legwork: run c3268ef1 done · groq/qwen/qwen3.8-27b · 2 turns · 7s · 7,843 tokens kept off your Claude limit
```

The scoreboard adds it all up:

```
runs: 42 (3 failed)
tokens kept off your Claude limit: 1,284,310
worker time: 96.5 min
review: 29 ok, 8 fixed, 2 redo, 0 unreviewed
accepted as is: 74% of reviewed runs
```

## Almost nothing to set up

You set up two things, once: Free Claude Code with one free provider key, and the plugin. legwork handles the rest:

- **Config.** Optional. You only create `~/.claude/legwork/config.json` to add model profiles.
- **Dependencies.** The script runs on the Python standard library, so you skip `pip install`.
- **The proxy.** legwork starts Free Claude Code when it finds it stopped.
- **When to delegate.** Claude picks the task, runs the worker, reviews the diff and records the verdict. You keep talking to Claude like before.
- **Tracking.** Each run streams its log into your Claude Code session and saves a copy to disk. Every reply that used legwork ends with the time spent and the tokens Claude and the free model each used.

## Quick start

**1. Install Free Claude Code** (it brings uv and Python with it).

Windows, in PowerShell:
```powershell
& ([scriptblock]::Create((irm "https://raw.githubusercontent.com/Alishahryar1/free-claude-code/main/scripts/install.ps1")))
```

macOS or Linux:
```sh
curl -fsSL "https://raw.githubusercontent.com/Alishahryar1/free-claude-code/main/scripts/install.sh" | sh
```

Pick Claude Code when the installer asks which agents to set up.

**2. Add a free key.** Start Free Claude Code (Start menu or tray on Windows, menu bar on macOS, `fcc-server` on Linux) and open the Admin UI link it prints. Under Providers, paste a key: NVIDIA NIM is a good default, free at [build.nvidia.com/settings/api-keys](https://build.nvidia.com/settings/api-keys). Under Model Config, pick a MODEL and add a Fallback Models list.

**3. Install the plugin** inside Claude Code:
```
/plugin marketplace add obrenoalvim/legwork
/plugin install legwork@legwork
```

**4. Check the setup.** Ask Claude: *"run the legwork doctor"*.

```
ok   fcc-claude: C:\Users\you\.local\bin\fcc-claude.EXE
ok   fcc-server: C:\Users\you\.local\bin\fcc-server.EXE
ok   proxy answering at http://127.0.0.1:8082
ok   profile default (fcc default model): 17.0s
ok   profile fast (groq/qwen/qwen3.8-27b): 0.3s
```

From then on Claude delegates on its own when a task fits. You can also ask: *"legwork: add docstrings to every function in src/utils"*.

---

## How it works

1. **Claude decides.** It delegates only when the task fits in one paragraph, a mistake is cheap to catch, and no secrets are involved. Design, hard bugs and security code stay with Claude.
2. **The worker runs headless.** `legwork.py run` starts the proxy if it is down, then runs `fcc-claude -p` in the narrowest folder that covers the task.
3. **Claude reviews.** It reads `git diff`, runs the tests and treats the worker's output as data. Code that reaches the network, reads environment variables or wanders outside the request gets caught here.
4. **The scoreboard learns.** Each run logs model, time, turns and worker tokens to `~/.claude/legwork/runs.jsonl`. After review Claude marks it `ok`, `fixed` or `redo`.

## The jail

The worker is untrusted, so legwork boxes it in:

| Lock | What it blocks |
|---|---|
| `--tools Read,Edit,Write,Glob,Grep` | shell commands, web access, subagents |
| `--restricted` | anything outside the run folder; your user settings |
| `--strict-mcp-config` | every MCP server you have installed |
| `--disable-slash-commands` | skills and slash commands |
| [`jail-settings.json`](skills/legwork/scripts/jail-settings.json) | `.env*`, keys, certificates, `.git`, `.claude`, `.npmrc`, `.pypirc`, `.netrc`, files named like token, secret or credential, local databases |

The jail limits what the worker can touch. It does not stop the code you send from leaving your machine: the request and the files the worker reads go to the provider you configured.

## Profiles

Without `--profile`, the proxy uses the MODEL and fallbacks from its Admin UI. Add named profiles in `~/.claude/legwork/config.json`:

```json
{ "profiles": { "fast": "groq/qwen/qwen3.8-27b" } }
```

Each agent step resends 15k to 30k tokens, so tokens per minute and requests per day decide which model works. A fast profile handles one or two files; the default handles multi-file work. [`reference/providers.md`](skills/legwork/reference/providers.md) explains how to pick, and `doctor` tells you what answers today.

## Commands

Claude runs these for you. They live in `skills/legwork/scripts/legwork.py` and need only the Python standard library (3.10+).

| Command | What it does |
|---|---|
| `run [--profile P] [--dir D] [--timeout S] "<task>"` | runs one task in the jail and prints the result plus a one-line summary |
| `doctor` | checks the install, starts the proxy, pings the default model and every profile |
| `stats` | the scoreboard |
| `verdict <id\|last> ok\|fixed\|redo` | records how a run held up in review |
| `report [--session ID]` | time and tokens of the current Claude Code session: total time over every prompt, Claude tokens, free model tokens. Claude prints it at the end of every reply that used legwork |

---

## FAQ

**Is this Claude for free?**
No. The worker is a different model wearing the Claude Code CLI. Claude stays in charge and reviews what the worker wrote.

**Why not route the whole session with claude-code-router?**
A router swaps the model for the whole session, and you choose when. legwork keeps Claude as the one who plans and reviews, and sends out only the tasks that a weaker model can handle.

**Where does my code go?**
To the provider behind the proxy. Free tiers may keep what you send, so skip client code under NDA and anything with personal data.

**Does it work on Windows, macOS and Linux?**
Yes. The script is plain Python and Free Claude Code ships installers for all three.

**What if the free model fails?**
Claude does the task itself and tells you in one line. Run the doctor to see which model stopped answering.

## Requirements

- Claude Code
- [Free Claude Code](https://github.com/Alishahryar1/free-claude-code) (AGPL-3.0, installed separately) with at least one provider key
- Python 3.10+

## More Claude Code skills by the same author

- [**zero-drift**](https://github.com/obrenoalvim/zero-drift): keeps long sessions grounded with named replies and a living `TASK.md`.
- [**unblock**](https://github.com/obrenoalvim/unblock): a 13-tool free fallback chain for web research that gets past blocks.
- [**keep-improving**](https://github.com/obrenoalvim/keep-improving): an autonomous improvement loop with a ten-role review panel.
- [**findable**](https://github.com/obrenoalvim/findable): SEO and GEO research that applies the safe fixes.

## Contributing

Found a free model that holds up as a worker, or a hole in the jail? Open an issue or a PR. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [changelog](CHANGELOG.md).

## License

[MIT](LICENSE)

---

<div align="center">

If legwork saved you a few hours of limit, a ⭐ helps other people find it.

<sub>**Topics:** claude-code · claude-skill · claude-code-plugin · usage-limits · free-llm · llm-routing · ai-agents · free-claude-code · developer-tools</sub>

</div>
