import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "legwork" / "scripts"))

import legwork

RESULT = {
    "type": "result",
    "is_error": False,
    "num_turns": 3,
    "result": "Done.",
    "usage": {"input_tokens": 1000, "cache_read_input_tokens": 4000, "cache_creation_input_tokens": 0, "output_tokens": 250},
    "modelUsage": {"nvidia_nim/minimaxai/minimax-m3.1-flash": {}},
}


def make_run(run_id: str, error: bool = False, verdict: str | None = None) -> dict:
    return {"id": run_id, "tokens": 100, "seconds": 60, "error": error, "verdict": verdict}


class ParseResultTest(unittest.TestCase):
    def test_finds_result_after_noise(self):
        stdout = "warning line\n" + json.dumps(RESULT) + "\n"
        self.assertEqual(legwork.parse_result(stdout)["result"], "Done.")

    def test_rejects_output_without_result(self):
        with self.assertRaises(ValueError):
            legwork.parse_result("nothing useful here")

    def test_counts_every_token_the_worker_processed(self):
        self.assertEqual(legwork.worker_tokens(RESULT), 5250)

    def test_reports_the_model_that_answered(self):
        self.assertEqual(legwork.answering_model(RESULT, "x"), "nvidia_nim/minimaxai/minimax-m3.1-flash")
        self.assertEqual(legwork.answering_model({}, "fcc default"), "fcc default")

    def test_claude_alias_means_the_proxy_default(self):
        aliased = {"modelUsage": {"claude-opus-5-5": {}}}
        self.assertEqual(legwork.answering_model(aliased, "fcc default"), "fcc default")


class ProfileTest(unittest.TestCase):
    def test_default_profile_lets_the_proxy_choose(self):
        self.assertIsNone(legwork.resolve_model({"profiles": {}}, "default"))

    def test_named_profile_maps_to_model(self):
        config = {"profiles": {"fast": "groq/qwen/qwen3.8-27b"}}
        self.assertEqual(legwork.resolve_model(config, "fast"), "groq/qwen/qwen3.8-27b")

    def test_unknown_profile_stops(self):
        with self.assertRaises(SystemExit):
            legwork.resolve_model({"profiles": {}}, "nope")

    def test_command_keeps_the_jail_and_json_output(self):
        command = legwork.build_command("fcc-claude", None, "task")
        for flag in ("--restricted", "--strict-mcp-config", "--settings", "--output-format"):
            self.assertIn(flag, command)
        self.assertNotIn("--model", command)
        self.assertEqual(command[-2:], ["-p", "task"])


class ScoreboardTest(unittest.TestCase):
    def test_stats_split_reviewed_and_failed(self):
        runs = [make_run("a", verdict="ok"), make_run("b", verdict="redo"), make_run("c", error=True)]
        total = legwork.stats(runs)
        self.assertEqual(total["runs"], 3)
        self.assertEqual(total["failed"], 1)
        self.assertEqual(total["tokens"], 300)
        self.assertEqual(total["minutes"], 3.0)
        self.assertEqual(total["verdicts"], {"ok": 1, "fixed": 0, "redo": 1})
        self.assertEqual(total["unreviewed"], 1)

    def test_verdict_by_id_and_last(self):
        runs = [make_run("a"), make_run("b")]
        legwork.set_verdict(runs, "a", "fixed")
        legwork.set_verdict(runs, "last", "ok")
        self.assertEqual([run["verdict"] for run in runs], ["fixed", "ok"])

    def test_verdict_for_missing_run(self):
        with self.assertRaises(KeyError):
            legwork.set_verdict([make_run("a")], "zzz", "ok")


class LiveLogTest(unittest.TestCase):
    def test_turns_stream_events_into_log_lines(self):
        event = {"type": "assistant", "message": {"content": [
            {"type": "text", "text": "Reading the\nfile first."},
            {"type": "tool_use", "name": "Edit", "input": {"file_path": "src/app.py"}},
            {"type": "tool_result", "is_error": True, "content": "String not found"},
            {"type": "tool_result", "content": "fine"},
        ]}}
        self.assertEqual(legwork.describe_event(event), [
            "  Reading the file first.", "→ Edit src/app.py", "✗ String not found",
        ])
        self.assertEqual(legwork.describe_event({"type": "system"}), [])

    def test_command_streams_json(self):
        command = legwork.build_command("fcc-claude", None, "task")
        self.assertIn("stream-json", command)
        self.assertIn("--verbose", command)


class SessionReportTest(unittest.TestCase):
    def test_sums_each_prompt_and_counts_each_message_once(self):
        usage = {"input_tokens": 10, "cache_read_input_tokens": 100, "output_tokens": 5}
        entries = [
            {"type": "user", "timestamp": "2026-11-28T10:00:00Z", "message": {"content": "first"}},
            {"type": "assistant", "timestamp": "2026-11-28T10:00:20Z", "message": {"id": "m1", "usage": usage}},
            {"type": "assistant", "timestamp": "2026-11-28T10:00:30Z", "message": {"id": "m1", "usage": usage}},
            {"type": "user", "timestamp": "2026-11-28T10:00:40Z", "message": {"content": [{"type": "tool_result"}]}},
            {"type": "assistant", "timestamp": "2026-11-28T10:01:00Z", "message": {"id": "m2", "usage": usage}},
            {"type": "user", "timestamp": "2026-11-28T11:00:00Z", "message": {"content": [{"type": "text"}]}},
        ]
        now = legwork.parse_time("2026-11-28T11:00:30Z")
        self.assertEqual(legwork.session_usage(entries, now), {"tokens": 230, "prompts": 2, "seconds": 90})
        self.assertEqual(legwork.session_usage(entries, None)["seconds"], 60)

    def test_task_notification_splits_the_turn_but_is_not_a_prompt(self):
        entries = [
            {"type": "user", "timestamp": "2026-11-28T10:00:00Z", "message": {"content": "go"}},
            {"type": "assistant", "timestamp": "2026-11-28T10:00:10Z", "message": {}},
            {"type": "user", "timestamp": "2026-11-28T10:30:00Z", "origin": {"kind": "task-notification"}, "message": {"content": "done"}},
            {"type": "assistant", "timestamp": "2026-11-28T10:30:05Z", "message": {}},
        ]
        self.assertEqual(legwork.session_usage(entries, None), {"tokens": 0, "prompts": 1, "seconds": 15})


if __name__ == "__main__":
    unittest.main()
