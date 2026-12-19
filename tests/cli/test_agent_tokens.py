import json
import tempfile
import unittest
from pathlib import Path

from typer.testing import CliRunner

from action_platform.cli.commands import agent_tokens
from action_platform.cli.setup import app


def line(**message) -> str:
    return json.dumps({"message": message}) + "\n"


class AgentTokensTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def transcript(self, *lines: str) -> Path:
        path = self.tmp / "t.jsonl"
        path.write_text("".join(lines), encoding="utf-8")

        return path

    def test_estimate_rounds_up_four_characters_to_a_token(self):
        self.assertEqual(agent_tokens.estimate(""), 0)
        self.assertEqual(agent_tokens.estimate("abcd"), 1)
        self.assertEqual(agent_tokens.estimate("abcde"), 2)

    def test_scan_counts_session_calls_and_their_answers_only(self):
        path = self.transcript(
            line(
                content=[
                    {
                        "type": "tool_use",
                        "id": "a",
                        "name": "mcp__x__agent_sessions_create",
                        "input": {"title": "t"},
                    },
                    {"type": "tool_use", "id": "b", "name": "Bash", "input": {}},
                ]
            ),
            line(
                content=[
                    {"type": "tool_result", "tool_use_id": "a", "content": "x" * 40},
                    {"type": "tool_result", "tool_use_id": "b", "content": "y" * 400},
                ]
            ),
        )

        found = agent_tokens.scan(path)

        self.assertEqual(found.calls, 1)
        self.assertEqual(found.result_tokens, 10)
        self.assertGreater(found.call_tokens, 0)

    def test_transcript_usage_sums_each_message_once(self):
        usage = {
            "input_tokens": 10,
            "output_tokens": 5,
            "cache_creation_input_tokens": 2,
            "cache_read_input_tokens": 100,
        }
        path = self.transcript(
            line(id="m1", usage=usage),
            line(id="m1", usage=usage),
            line(id="m2", usage=usage),
            "not json\n",
        )

        totals = agent_tokens.transcript_usage(path)

        self.assertEqual(totals["input_tokens"], 20)
        self.assertEqual(totals["output_tokens"], 10)
        self.assertEqual(totals["cache_read_input_tokens"], 200)

    def test_transcript_usage_of_a_missing_file_is_zero(self):
        totals = agent_tokens.transcript_usage(self.tmp / "none.jsonl")

        self.assertEqual(sum(totals.values()), 0)

    def test_command_prints_json(self):
        self.transcript(
            line(
                content=[
                    {
                        "type": "tool_use",
                        "id": "a",
                        "name": "agent_sessions_get",
                        "input": {},
                    }
                ]
            )
        )

        result = CliRunner().invoke(
            app, ["agent-sessions", "tokens", "--projects", str(self.tmp), "--json"]
        )

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(json.loads(result.output)["recent"]["calls"], 1)
