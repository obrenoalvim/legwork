#!/usr/bin/env python3
import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
JAIL_SETTINGS = SCRIPT_DIR / "jail-settings.json"
HOME_DIR = Path(os.environ.get("LEGWORK_HOME", Path.home() / ".claude" / "legwork"))
CONFIG_FILE = HOME_DIR / "config.json"
RUNS_FILE = HOME_DIR / "runs.jsonl"
LOGS_DIR = HOME_DIR / "logs"
DEFAULT_SERVER = "http://127.0.0.1:8082"
DEFAULT_PROFILE = "default"
SERVER_BOOT_SECONDS = 40
DEFAULT_TIMEOUT_SECONDS = 900
PING_TIMEOUT_SECONDS = 90
WORKER_TOOLS = "Read,Edit,Write,Glob,Grep"
VERDICTS = ("ok", "fixed", "redo")
SESSION_ENV = "CLAUDE_CODE_SESSION_ID"
PROJECTS_DIR = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude")) / "projects"
STDERR_NOISE = ("connectors are disabled", "unrecognized_model")


def load_config() -> dict:
    if not CONFIG_FILE.exists():
        return {"profiles": {}, "server": DEFAULT_SERVER}
    try:
        config = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        sys.exit(f"legwork: {CONFIG_FILE} is not valid JSON ({error}). Fix or delete it.")
    config.setdefault("profiles", {})
    config.setdefault("server", DEFAULT_SERVER)
    return config


def resolve_model(config: dict, profile: str) -> str | None:
    if profile == DEFAULT_PROFILE:
        return None
    if profile not in config["profiles"]:
        known = ", ".join([DEFAULT_PROFILE, *config["profiles"]])
        sys.exit(f"legwork: unknown profile '{profile}'. Available: {known}. Profiles live in {CONFIG_FILE}.")
    return config["profiles"][profile]


def require_binary(name: str) -> str:
    path = shutil.which(name)
    if not path:
        sys.exit(f"legwork: '{name}' not found on PATH. Install Free Claude Code first, then run: legwork.py doctor")
    return path


def server_is_up(server: str) -> bool:
    try:
        with urllib.request.urlopen(f"{server}/v1/models", timeout=3) as response:
            return response.status == 200
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return False


def ensure_server(server: str) -> None:
    if server_is_up(server):
        return
    binary = require_binary("fcc-server")
    HOME_DIR.mkdir(parents=True, exist_ok=True)
    log = open(HOME_DIR / "fcc-server.log", "ab")
    options = {"stdout": log, "stderr": log, "stdin": subprocess.DEVNULL}
    if os.name == "nt":
        options["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW
    else:
        options["start_new_session"] = True
    subprocess.Popen([binary], **options)
    deadline = time.monotonic() + SERVER_BOOT_SECONDS
    while not server_is_up(server):
        if time.monotonic() > deadline:
            sys.exit(f"legwork: fcc-server did not answer at {server} within {SERVER_BOOT_SECONDS}s. Log: {HOME_DIR / 'fcc-server.log'}")
        time.sleep(1)


def build_command(binary: str, model: str | None, task: str) -> list[str]:
    command = [
        binary, "--restricted", "--strict-mcp-config", "--disable-slash-commands",
        "--tools", WORKER_TOOLS, "--permission-mode", "acceptEdits",
        "--settings", str(JAIL_SETTINGS), "--output-format", "stream-json", "--verbose",
    ]
    if model:
        command += ["--model", model]
    return command + ["-p", task]


def parse_result(stdout: str) -> dict:
    for line in reversed(stdout.strip().splitlines()):
        line = line.strip()
        if line.startswith("{") and '"type":"result"' in line.replace(" ", ""):
            return json.loads(line)
    raise ValueError("worker returned no JSON result")


def shorten(text: str, limit: int = 160) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def relative(target: str, root: Path | None) -> str:
    if root is None:
        return target
    try:
        return str(Path(target).resolve().relative_to(root))
    except (ValueError, OSError):
        return target


def describe_event(event: dict, root: Path | None = None) -> list[str]:
    content = (event.get("message") or {}).get("content")
    if not isinstance(content, list):
        return []
    lines = []
    for block in content:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "text" and block.get("text", "").strip():
            lines.append(f"  {shorten(block['text'])}")
        elif block.get("type") == "tool_use":
            tool_input = block.get("input") or {}
            target = next((tool_input[key] for key in ("file_path", "pattern", "path") if tool_input.get(key)), "")
            lines.append(f"→ {block.get('name')} {shorten(relative(target, root), 120)}".rstrip())
        elif block.get("type") == "tool_result" and block.get("is_error"):
            lines.append(f"✗ {shorten(block.get('content'))}")
    return lines


def stream_worker(command: list[str], workdir: Path, log, timeout: int) -> tuple[str, str, int]:
    started = time.monotonic()
    stderr_file = log.name + ".stderr"
    with open(stderr_file, "w+", encoding="utf-8", errors="replace") as stderr:
        process = subprocess.Popen(
            command, cwd=workdir, stdout=subprocess.PIPE, stderr=stderr, stdin=subprocess.DEVNULL,
            text=True, encoding="utf-8", errors="replace",
        )
        killer = threading.Timer(timeout, process.kill)
        killer.start()
        stdout = []
        for raw in process.stdout:
            stdout.append(raw)
            try:
                event = json.loads(raw)
            except json.JSONDecodeError:
                continue
            elapsed = duration(time.monotonic() - started)
            for line in describe_event(event, workdir):
                text = f"[{elapsed}] {line}"
                print(text, flush=True)
                log.write(text + "\n")
                log.flush()
        process.wait()
        timed_out = not killer.is_alive()
        killer.cancel()
        stderr.seek(0)
        errors = stderr.read()
    Path(stderr_file).unlink(missing_ok=True)
    if timed_out:
        raise subprocess.TimeoutExpired(command, timeout)
    return "".join(stdout), errors, process.returncode


def worker_tokens(result: dict) -> int:
    return usage_tokens(result.get("usage") or {})


def usage_tokens(usage: dict) -> int:
    return sum(usage.get(key) or 0 for key in (
        "input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens",
    ))


def answering_model(result: dict, fallback: str) -> str:
    models = [name for name in (result.get("modelUsage") or {}) if not name.startswith("claude-")]
    return ", ".join(models) if models else fallback


def summarize(run: dict) -> str:
    status = "failed" if run["error"] else "done"
    return (
        f"legwork: run {run['id']} {status} · {run['model']} · {run['turns']} turns · "
        f"{run['seconds']}s · {run['tokens']:,} tokens kept off your Claude limit"
    )


def read_runs() -> list[dict]:
    if not RUNS_FILE.exists():
        return []
    runs = []
    for line in RUNS_FILE.read_text(encoding="utf-8").splitlines():
        if line.strip():
            runs.append(json.loads(line))
    return runs


def write_runs(runs: list[dict]) -> None:
    HOME_DIR.mkdir(parents=True, exist_ok=True)
    temp = RUNS_FILE.with_suffix(".tmp")
    temp.write_text("".join(json.dumps(run, ensure_ascii=False) + "\n" for run in runs), encoding="utf-8")
    temp.replace(RUNS_FILE)


def append_run(run: dict) -> None:
    HOME_DIR.mkdir(parents=True, exist_ok=True)
    with RUNS_FILE.open("a", encoding="utf-8") as file:
        file.write(json.dumps(run, ensure_ascii=False) + "\n")


def command_run(args: argparse.Namespace) -> int:
    config = load_config()
    model = resolve_model(config, args.profile)
    binary = require_binary("fcc-claude")
    workdir = Path(args.dir).resolve()
    if not workdir.is_dir():
        sys.exit(f"legwork: --dir {workdir} is not a folder.")
    task = " ".join(args.task).strip()
    if not task:
        sys.exit("legwork: empty task. Pass the full, self-contained request as the last argument.")
    ensure_server(config["server"])
    run_id = uuid.uuid4().hex[:8]
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_path = LOGS_DIR / f"{run_id}.log"
    print(f"legwork: run {run_id} started · log: {log_path}", flush=True)
    started = time.monotonic()
    with log_path.open("w", encoding="utf-8") as log:
        log.write(f"legwork {run_id} · {workdir} · {model or 'fcc default'}\ntask: {task}\n\n")
        log.flush()
        try:
            stdout, errors, code = stream_worker(build_command(binary, model, task), workdir, log, args.timeout)
        except subprocess.TimeoutExpired:
            log.write("timed out\n")
            sys.exit(f"legwork: worker passed the {args.timeout}s timeout and was stopped. Check the folder for partial edits.")
        seconds = round(time.monotonic() - started)
        try:
            result = parse_result(stdout)
        except (ValueError, json.JSONDecodeError):
            log.write("failed with no result\n")
            noise_free = [line for line in errors.splitlines() if not any(n in line for n in STDERR_NOISE)]
            print("\n".join(noise_free[-20:]) or stdout[-2000:], file=sys.stderr)
            sys.exit(f"legwork: worker exited with code {code} and no result. Run: legwork.py doctor")
        run = make_run_record(run_id, args.profile, result, model, workdir, seconds)
        log.write(f"\n{result.get('result', '').strip()}\n\n{summarize(run)}\n")
    append_run(run)
    print()
    print(result.get("result", "").strip())
    print()
    print(summarize(run))
    return 1 if run["error"] else 0


def make_run_record(run_id: str, profile: str, result: dict, model: str | None, workdir: Path, seconds: int) -> dict:
    return {
        "id": run_id,
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "profile": profile,
        "model": answering_model(result, model or "fcc default"),
        "dir": workdir.name,
        "seconds": seconds,
        "turns": result.get("num_turns", 0),
        "tokens": worker_tokens(result),
        "error": bool(result.get("is_error")),
        "verdict": None,
        "session": os.environ.get(SESSION_ENV),
    }


def ping(server: str, model: str) -> tuple[bool, str]:
    body = json.dumps({"model": model, "max_tokens": 8, "messages": [{"role": "user", "content": "Reply with OK"}]})
    request = urllib.request.Request(
        f"{server}/v1/messages", data=body.encode(), method="POST",
        headers={"content-type": "application/json", "anthropic-version": "2023-06-01", "x-api-key": "legwork"},
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=PING_TIMEOUT_SECONDS) as response:
            json.loads(response.read())
        return True, f"{time.monotonic() - started:.1f}s"
    except urllib.error.HTTPError as error:
        detail = error.read().decode(errors="replace")[:160].replace("\n", " ")
        return False, f"HTTP {error.code} {detail}"
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        return False, str(error)


def command_doctor(args: argparse.Namespace) -> int:
    config = load_config()
    healthy = True
    for name in ("fcc-claude", "fcc-server"):
        found = shutil.which(name)
        print(f"{'ok  ' if found else 'FAIL'} {name}: {found or 'not on PATH (install Free Claude Code)'}")
        healthy = healthy and bool(found)
    if not healthy:
        return 1
    ensure_server(config["server"])
    print(f"ok   proxy answering at {config['server']}")
    targets = {DEFAULT_PROFILE: "claude-sonnet-5-5", **config["profiles"]}
    for profile, model in targets.items():
        alive, detail = ping(config["server"], model)
        label = "fcc default model" if profile == DEFAULT_PROFILE else model
        print(f"{'ok  ' if alive else 'FAIL'} profile {profile} ({label}): {detail}")
        if profile == DEFAULT_PROFILE:
            healthy = healthy and alive
    if not healthy:
        print("\nThe default model failed. Open the Free Claude Code Admin UI, check the provider key and pick another MODEL.")
    return 0 if healthy else 1


def stats(runs: list[dict]) -> dict:
    reviewed = [run for run in runs if run.get("verdict")]
    return {
        "runs": len(runs),
        "failed": sum(1 for run in runs if run["error"]),
        "tokens": sum(run["tokens"] for run in runs),
        "minutes": round(sum(run["seconds"] for run in runs) / 60, 1),
        "verdicts": {verdict: sum(1 for run in reviewed if run["verdict"] == verdict) for verdict in VERDICTS},
        "unreviewed": len(runs) - len(reviewed),
    }


def command_stats(args: argparse.Namespace) -> int:
    runs = read_runs()
    if not runs:
        print("legwork: no runs yet.")
        return 0
    total = stats(runs)
    verdicts = total["verdicts"]
    reviewed = sum(verdicts.values())
    accepted = round(100 * verdicts["ok"] / reviewed) if reviewed else 0
    print(f"runs: {total['runs']} ({total['failed']} failed)")
    print(f"tokens kept off your Claude limit: {total['tokens']:,}")
    print(f"worker time: {total['minutes']} min")
    print(f"review: {verdicts['ok']} ok, {verdicts['fixed']} fixed, {verdicts['redo']} redo, {total['unreviewed']} unreviewed")
    print(f"accepted as is: {accepted}% of reviewed runs")
    return 0


def set_verdict(runs: list[dict], run_id: str, verdict: str) -> dict:
    target = runs[-1] if run_id == "last" else next((run for run in runs if run["id"] == run_id), None)
    if target is None:
        raise KeyError(run_id)
    target["verdict"] = verdict
    return target


def command_verdict(args: argparse.Namespace) -> int:
    runs = read_runs()
    if not runs:
        sys.exit("legwork: no runs to review.")
    try:
        run = set_verdict(runs, args.id, args.verdict)
    except KeyError:
        sys.exit(f"legwork: no run with id '{args.id}'. Use an id printed after a run, or 'last'.")
    write_runs(runs)
    print(f"legwork: run {run['id']} marked {args.verdict}")
    return 0


def parse_time(stamp: str) -> datetime:
    return datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def is_prompt(entry: dict) -> bool:
    if entry.get("type") != "user" or entry.get("isMeta") or entry.get("isSidechain"):
        return False
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        return True
    return isinstance(content, list) and not any(
        isinstance(block, dict) and block.get("type") == "tool_result" for block in content
    )


def is_human(entry: dict) -> bool:
    return (entry.get("origin") or {}).get("kind", "human") == "human"


def session_usage(entries: list[dict], now: datetime | None) -> dict:
    seen, tokens, prompts, seconds = set(), 0, 0, 0.0
    turn_start = last_stamp = None
    for entry in entries:
        message = entry.get("message") or {}
        if entry.get("type") == "assistant" and message.get("usage"):
            key = message.get("id") or entry.get("uuid")
            if key not in seen:
                seen.add(key)
                tokens += usage_tokens(message["usage"])
        if entry.get("type") not in ("user", "assistant") or not entry.get("timestamp"):
            continue
        stamp = parse_time(entry["timestamp"])
        if is_prompt(entry):
            if turn_start:
                seconds += (last_stamp - turn_start).total_seconds()
            turn_start, prompts = stamp, prompts + is_human(entry)
        last_stamp = stamp
    if turn_start:
        seconds += (max(now or last_stamp, last_stamp) - turn_start).total_seconds()
    return {"tokens": tokens, "prompts": prompts, "seconds": round(seconds)}


def find_transcript(session: str) -> Path | None:
    return next(PROJECTS_DIR.glob(f"*/{session}.jsonl"), None)


def read_transcript(path: Path) -> list[dict]:
    entries = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return entries


def duration(seconds: float) -> str:
    minutes, rest = divmod(round(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes:02d}m {rest:02d}s" if hours else f"{minutes}m {rest:02d}s"


def command_report(args: argparse.Namespace) -> int:
    session = args.session or os.environ.get(SESSION_ENV)
    if not session:
        sys.exit("legwork: no session id. Run it from inside Claude Code or pass --session <id>.")
    runs = [run for run in read_runs() if run.get("session") == session]
    free_tokens = sum(run["tokens"] for run in runs)
    free_seconds = sum(run["seconds"] for run in runs)
    transcript = find_transcript(session)
    live = session == os.environ.get(SESSION_ENV)
    now = datetime.now(timezone.utc) if live else None
    claude = session_usage(read_transcript(transcript), now) if transcript else None
    if claude:
        print(f"total time: {duration(claude['seconds'])} over {claude['prompts']} prompts (free worker: {duration(free_seconds)})")
        print(f"Claude tokens: {claude['tokens']:,}")
    else:
        print(f"total time: transcript for session {session} not found under {PROJECTS_DIR} (free worker: {duration(free_seconds)})")
    print(f"free model tokens: {free_tokens:,} in {len(runs)} runs")
    return 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="legwork.py", description="Hand mechanical coding tasks to a free model behind Free Claude Code.")
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", help="run one task in the jailed worker")
    run.add_argument("--profile", default=DEFAULT_PROFILE)
    run.add_argument("--dir", default=".")
    run.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SECONDS)
    run.add_argument("task", nargs="+")
    run.set_defaults(handler=command_run)

    commands.add_parser("doctor", help="check the install and which models answer").set_defaults(handler=command_doctor)
    commands.add_parser("stats", help="show the scoreboard").set_defaults(handler=command_stats)

    report = commands.add_parser("report", help="time and tokens of this Claude Code session, Claude vs free model")
    report.add_argument("--session")
    report.set_defaults(handler=command_report)

    verdict = commands.add_parser("verdict", help="record how a run held up in review")
    verdict.add_argument("id")
    verdict.add_argument("verdict", choices=VERDICTS)
    verdict.set_defaults(handler=command_verdict)

    args = parser.parse_args()
    return args.handler(args)


if __name__ == "__main__":
    sys.exit(main())
