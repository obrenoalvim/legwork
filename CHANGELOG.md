# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.1.0] - 2026-11-28

### Added
- `legwork.py report`: total time of the current Claude Code session (every prompt summed), tokens Claude used and tokens the free models used. The skill ends every reply that used legwork with it.
- Runs now record the Claude Code session id.
- Live log: `run` streams each tool call, file touched and worker message as it happens, and keeps it in `~/.claude/legwork/logs/<run-id>.log`. The skill starts runs with the Monitor tool so the log shows up inside the Claude Code session.

## [1.0.0] - 2026-11-28

### Added
- `legwork` skill: Claude decides when a task is mechanical enough to hand to a free model, writes a self-contained request and reviews the diff.
- `legwork.py run`: runs the task through Free Claude Code in a jail (Read, Edit, Write, Glob, Grep only, locked to the run folder, no MCP, no slash commands, secrets denied).
- `legwork.py doctor`: checks the install, starts the proxy and pings the default model and every profile.
- `legwork.py stats` and `verdict`: a scoreboard of runs, worker tokens kept off the Claude limit, and how reviews went.
- Named model profiles in `~/.claude/legwork/config.json`.
