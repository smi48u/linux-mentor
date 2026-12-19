import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from linux_mentor import config
from tools import install

REPO = Path(__file__).resolve().parent.parent


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.home = self.root / "home"
        self.home.mkdir()
        self.config_home = self.root / "config"
        self.brain = self.root / "Brain"
        self.brain.mkdir()
        (self.brain / "Start.md").write_text("# Start\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def config_file(self):
        return self.config_home / "linux-mentor" / "config.json"

    def read_config(self):
        return json.loads(self.config_file().read_text(encoding="utf-8"))

    def run_main(self, argv, inputs=(), env=None, which=lambda name: "/usr/bin/opencode"):
        prompts = []

        def input_fn(prompt=""):
            prompts.append(prompt)
            if not inputs:
                raise AssertionError(f"nieoczekiwane pytanie: {prompt}")
            batch = inputs.pop(0)
            if isinstance(batch, list):
                return batch.pop(0)
            return batch

        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = install.main(list(argv), input_fn=input_fn, env=env or {},
                                home=self.home, config_home=self.config_home, which=which)
        return code, out.getvalue(), err.getvalue(), prompts

    # --- install() ---
    def test_install_creates_files_and_config(self):
        warnings = install.install(REPO, self.brain, "komputer", self.home, self.config_home)
        self.assertEqual(warnings, [])
        pkg = self.home / ".local" / "lib" / "linux-mentor" / "linux_mentor"
        self.assertTrue((pkg / "cli.py").is_file())
        for name in ("lpi-linux-essentials.md", "lpic-1.md", "laby-praktyczne.md"):
            self.assertTrue((pkg / "kursy" / name).is_file())
        self.assertFalse(list(pkg.rglob("__pycache__")))
        launcher = self.home / ".local" / "bin" / "mentor"
        self.assertTrue(launcher.is_file())
        self.assertTrue(launcher.stat().st_mode & 0o111)
        data = self.read_config()
        self.assertEqual(data["brain_path"], str(self.brain))
        self.assertEqual(data["machine"], "komputer")
        self.assertEqual(data["model"], config.DEFAULT_MODEL)
        self.assertEqual(data["agent"], config.DEFAULT_AGENT)
        self.assertEqual(data["exercise_dir"], str(self.home / "linux-cwiczenia"))
        agent_file = self.config_home / "opencode" / "agents" / "linux-mentor.md"
        text = agent_file.read_text(encoding="utf-8")
        self.assertIn(str(self.brain), text)
        self.assertIn(str(self.home / "linux-cwiczenia"), text)
        self.assertIn("## Plan lekcji", text)
        self.assertNotIn("{{", text)

    def test_reinstall_keeps_model_agent_and_exercise_dir(self):
        self.config_file().parent.mkdir(parents=True)
        self.config_file().write_text(json.dumps({
            "brain_path": "/stary/Brain", "exercise_dir": "/x/cwiczenia",
            "model": "moj/model", "agent": "moj-agent", "machine": "komputer",
        }), encoding="utf-8")
        install.install(REPO, self.brain, "serwer", self.home, self.config_home)
        data = self.read_config()
        self.assertEqual(data["model"], "moj/model")
        self.assertEqual(data["agent"], "moj-agent")
        self.assertEqual(data["exercise_dir"], "/x/cwiczenia")
        self.assertEqual(data["machine"], "serwer")
        self.assertEqual(data["brain_path"], str(self.brain))
        agent_file = self.config_home / "opencode" / "agents" / "moj-agent.md"
        self.assertTrue(agent_file.is_file())
        self.assertIn("model: moj/model", agent_file.read_text(encoding="utf-8"))

    def test_install_rejects_brain_without_start_md(self):
        empty = self.root / "Pusty"
        empty.mkdir()
        with self.assertRaises(install.InstallError) as ctx:
            install.install(REPO, empty, "komputer", self.home, self.config_home)
        self.assertIn("Start.md", str(ctx.exception))
        self.assertFalse(self.config_file().exists())
        self.assertFalse((self.home / ".local" / "bin" / "mentor").exists())

    def test_install_rejects_unknown_machine(self):
        with self.assertRaises(install.InstallError):
            install.install(REPO, self.brain, "laptop", self.home, self.config_home)

    # --- main() ---
    def test_main_installs_with_flags(self):
        code, out, err, prompts = self.run_main(
            ["--brain", str(self.brain), "--machine", "serwer"])
        self.assertEqual(code, 0)
        self.assertEqual(prompts, [])
        self.assertIn("Zainstalowano", out)
        self.assertEqual(self.read_config()["machine"], "serwer")
        self.assertEqual(self.read_config()["brain_path"], str(self.brain))

    def test_main_asks_for_brain_and_machine_when_not_found(self):
        code, out, err, prompts = self.run_main(
            [], inputs=[str(self.brain), "serwer"])
        self.assertEqual(code, 0)
        self.assertEqual(len(prompts), 2)
        self.assertIn("Brain", prompts[0])
        self.assertIn("serwer", prompts[1])
        data = self.read_config()
        self.assertEqual(data["brain_path"], str(self.brain))
        self.assertEqual(data["machine"], "serwer")

    def test_main_empty_brain_answer_reprompts(self):
        code, out, err, prompts = self.run_main(
            ["--machine", "komputer"], inputs=["", str(self.brain)])
        self.assertEqual(code, 0)
        self.assertEqual(len(prompts), 2)
        self.assertEqual(self.read_config()["brain_path"], str(self.brain))

    def test_main_uses_mentor_brain_env(self):
        code, out, err, prompts = self.run_main(
            ["--machine", "komputer"], env={"MENTOR_BRAIN": str(self.brain)})
        self.assertEqual(code, 0)
        self.assertEqual(prompts, [])
        self.assertEqual(self.read_config()["brain_path"], str(self.brain))

    def test_main_flag_brain_without_start_md_fails_without_asking(self):
        empty = self.root / "Pusty"
        empty.mkdir()
        code, out, err, prompts = self.run_main(
            ["--brain", str(empty), "--machine", "komputer"])
        self.assertEqual(code, 1)
        self.assertEqual(prompts, [])
        self.assertIn("Start.md", err)
        self.assertFalse(self.config_file().exists())

    def test_main_bad_machine_input_reprompts(self):
        code, out, err, prompts = self.run_main(
            ["--brain", str(self.brain)], inputs=[["laptop"], ["Serwer"]])
        self.assertEqual(code, 0)
        self.assertEqual(len(prompts), 2)
        self.assertEqual(self.read_config()["machine"], "serwer")

    def test_main_missing_opencode_fails(self):
        code, out, err, prompts = self.run_main(
            ["--brain", str(self.brain), "--machine", "komputer"], which=lambda name: None)
        self.assertEqual(code, 1)
        self.assertIn("opencode", err)
        self.assertEqual(prompts, [])
        self.assertFalse(self.config_file().exists())

    def test_main_old_python_fails(self):
        with mock.patch.object(install, "PYTHON_VERSION", (3, 8)):
            code, out, err, prompts = self.run_main(
                ["--brain", str(self.brain), "--machine", "komputer"])
        self.assertEqual(code, 1)
        self.assertIn("3.9", err)
        self.assertFalse(self.config_file().exists())

    def test_main_unknown_option_returns_2(self):
        code, out, err, prompts = self.run_main(["--cos"])
        self.assertEqual(code, 2)
        self.assertIn("--cos", err)

    def test_main_help_returns_0(self):
        code, out, err, prompts = self.run_main(["--help"])
        self.assertEqual(code, 0)
        self.assertIn("--brain", out)
        self.assertIn("--machine", out)

    def test_install_sh_calls_tools_install_py(self):
        text = (REPO / "install.sh").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("#!/usr/bin/env bash"))
        self.assertIn('tools/install.py', text)
        self.assertIn('"$@"', text)

    def test_install_sh_reports_missing_python3(self):
        result = subprocess.run(["/bin/bash", str(REPO / "install.sh")],
                                env={"PATH": "/nonexistent"}, capture_output=True, text=True,
                                timeout=30)
        self.assertEqual(result.returncode, 1)
        self.assertIn("python3", result.stderr)


if __name__ == "__main__":
    unittest.main()
