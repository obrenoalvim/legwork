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


if __name__ == "__main__":
    unittest.main()
