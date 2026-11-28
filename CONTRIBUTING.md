# Contributing

`skills/legwork/SKILL.md` and `skills/legwork/scripts/legwork.py` are the source of truth.

## What to contribute

- A free model or provider that holds up as a worker, with what it handled and where it broke
- A hole in the jail: a file pattern the worker should never read, or a flag that loosens it
- A clearer rule for when Claude should delegate and when it should not
- A fix for a platform-specific failure (Windows, macOS, Linux)

## How

1. Fork the repo and create a branch
2. Keep `legwork.py` on the Python standard library
3. Run the tests: `python -m unittest discover -s tests`
4. Open a PR that says what it fixes and how you tested it

## Reporting issues

Use the [bug report template](.github/ISSUE_TEMPLATE/bug_report.md) and paste the output of `legwork.py doctor`.
