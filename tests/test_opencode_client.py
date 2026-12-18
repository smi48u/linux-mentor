import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from linux_mentor import opencode_client

STUB = """#!/bin/sh
printf '%s\\n' "$@" > "$STUB_ARGS"
cat "$STUB_OUT"
exit "${STUB_CODE:-0}"
"""


def event(kind, **part):
    return json.dumps({"type": kind, "sessionID": "ses_abc", "part": part})


class OpenCodeClientTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.binary = self.root / "opencode"
        self.binary.write_text(STUB, encoding="utf-8")
        self.binary.chmod(self.binary.stat().st_mode | stat.S_IXUSR)
        self.args = self.root / "args"
        self.out = self.root / "out"
        self.out.write_text("\n".join([
            event("step_start", type="step-start"),
            event("text", type="text", text="Dzień dobry."),
            event("text", type="text", text=" Zaczynamy."),
            event("step_finish", type="step-finish"),
        ]) + "\n", encoding="utf-8")
        os.environ["STUB_ARGS"] = str(self.args)
        os.environ["STUB_OUT"] = str(self.out)
        os.environ.pop("STUB_CODE", None)
        self.client = opencode_client.OpenCodeClient(
            binary=str(self.binary), workdir=self.root, model="opencode-go/deepseek-v4.1-flash",
            agent="linux-mentor")

    def tearDown(self):
        self.tmp.cleanup()

    def test_ask_returns_text_and_session_id(self):
        reply = self.client.ask("Cześć")
        self.assertEqual(reply.text, "Dzień dobry. Zaczynamy.")
        self.assertEqual(reply.session_id, "ses_abc")

    def test_ask_passes_session_and_agent_and_model(self):
        self.client.ask("Pytanie z polskimi znakami: żółć", session_id="ses_abc")
        words = self.args.read_text(encoding="utf-8").split("\n")[:-1]
        self.assertEqual(words, ["run", "--agent", "linux-mentor", "--model",
                                 "opencode-go/deepseek-v4.1-flash", "--format", "json",
                                 "--archived", "--title", "linux-mentor", "--session", "ses_abc",
                                 "Pytanie z polskimi znakami: żółć"])

    def test_failure_exit_gives_polish_error(self):
        os.environ["STUB_CODE"] = "1"
        with self.assertRaises(opencode_client.OpenCodeError) as ctx:
            self.client.ask("Cześć")
        self.assertIn("OpenCode", str(ctx.exception))
        self.assertIn("zalogowany", str(ctx.exception))

    def test_no_text_in_output_gives_error(self):
        self.out.write_text(event("step_start", type="step-start") + "\n", encoding="utf-8")
        with self.assertRaises(opencode_client.OpenCodeError):
            self.client.ask("Cześć")

    def test_missing_binary_gives_error(self):
        client = opencode_client.OpenCodeClient(
            binary=str(self.root / "brak"), workdir=self.root, model="m", agent="a")
        with self.assertRaises(opencode_client.OpenCodeError):
            client.ask("Cześć")

    def test_stdin_is_closed_for_opencode_process(self):
        completed = subprocess.CompletedProcess(
            args=[], returncode=0,
            stdout=event("text", type="text", text="OK") + "\n", stderr="")
        with mock.patch.object(opencode_client.subprocess, "run", return_value=completed) as run:
            self.client.ask("Cześć")
        self.assertIs(run.call_args.kwargs["stdin"], subprocess.DEVNULL)
