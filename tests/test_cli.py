import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from linux_mentor import brain, cli, config
from linux_mentor.opencode_client import OpenCodeClient, OpenCodeError


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.vault = self.root / "Brain"
        self.vault.mkdir()
        self.cfg = config.Config(brain_path=self.vault, exercise_dir=self.root / "cw",
                                 model="opencode-go/deepseek-v4.1-flash", agent="linux-mentor",
                                 machine="komputer")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(cli, "load", return_value=self.cfg), \
                redirect_stdout(out), redirect_stderr(err):
            code = cli.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_no_args_starts_tutoring(self):
        with mock.patch.object(cli, "run_tutoring", return_value=0) as run:
            code, _, _ = self.run_cli([])
        self.assertEqual(code, 0)
        cfg, client = run.call_args.args
        self.assertIs(cfg, self.cfg)
        self.assertIsInstance(client, OpenCodeClient)
        self.assertEqual(client.model, self.cfg.model)
        self.assertEqual(client.agent, self.cfg.agent)
        self.assertIsNone(run.call_args.kwargs["session_id"])

    def test_dalej_uses_saved_session(self):
        saved = {"id": "ses_9", "mode": "korepetycje"}
        with mock.patch.object(cli, "load_last_session", return_value=saved), \
                mock.patch.object(cli, "run_tutoring", return_value=0) as run:
            code, _, _ = self.run_cli(["dalej"])
        self.assertEqual(code, 0)
        self.assertEqual(run.call_args.kwargs["session_id"], "ses_9")

    def test_dalej_passes_saved_advisor_mode(self):
        saved = {"id": "ses_9", "mode": "doradca"}
        with mock.patch.object(cli, "load_last_session", return_value=saved), \
                mock.patch.object(cli, "run_tutoring", return_value=0) as run:
            code, _, _ = self.run_cli(["dalej"])
        self.assertEqual(code, 0)
        self.assertEqual(run.call_args.kwargs, {"session_id": "ses_9", "mode": "doradca"})

    def test_dalej_without_saved_session_starts_fresh(self):
        with mock.patch.object(cli, "load_last_session", return_value=None), \
                mock.patch.object(cli, "run_tutoring", return_value=0) as run:
            code, _, _ = self.run_cli(["dalej"])
        self.assertEqual(code, 0)
        self.assertIsNone(run.call_args.kwargs["session_id"])

    def make_progress(self):
        (self.vault / "Huby").mkdir(parents=True, exist_ok=True)
        (self.vault / "Huby" / "IT.md").write_text("# IT\n\n## 🐧 Linux\n\n", encoding="utf-8")
        brain.ensure_project(self.vault, "2026-12-19", backup_dir=self.root / "kopie")

    def test_stan_prints_table_and_next_lesson(self):
        self.make_progress()
        code, out, err = self.run_cli(["stan"])
        self.assertEqual(code, 0)
        self.assertIn("| 1. Pliki i terminal | 1.1 Poruszanie się | do zrobienia | — |", out)
        self.assertIn("Następna lekcja: 1.1 Poruszanie się", out)
        self.assertEqual(err, "")

    def test_stan_warns_when_state_unreadable(self):
        path = brain.progress_path(self.vault)
        path.parent.mkdir(parents=True)
        path.write_text("pomieszana treść\n", encoding="utf-8")
        code, out, err = self.run_cli(["stan"])
        self.assertEqual(code, 0)
        self.assertIn("nieczytelny", out)
        self.assertIn(str(path), out)

    def test_stan_when_progress_missing_says_to_start_mentor(self):
        code, out, err = self.run_cli(["stan"])
        self.assertEqual(code, 0)
        self.assertIn("Nie ma jeszcze pliku postępów", out)
        self.assertIn("mentor", out)
        self.assertNotIn("nieczytelny", out)

    def test_unknown_option_returns_2(self):
        with mock.patch.object(cli, "load") as load:
            code, out, err = self.run_cli(["--nieznana"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("mentor", err)
        load.assert_not_called()

    def test_help_prints_usage_and_returns_0(self):
        with mock.patch.object(cli, "load") as load:
            code, out, err = self.run_cli(["-h"])
        self.assertEqual(code, 0)
        self.assertIn("mentor", out)
        self.assertIn("dalej", out)
        self.assertIn("stan", out)
        self.assertEqual(err, "")
        load.assert_not_called()

    def test_question_starts_advisor_with_joined_text(self):
        with mock.patch.object(cli, "run_advisor", return_value=0) as advisor:
            code, _, _ = self.run_cli(["jak", "sprawdzić", "id", "procesu"])
        self.assertEqual(code, 0)
        cfg, client, question = advisor.call_args.args
        self.assertIs(cfg, self.cfg)
        self.assertIsInstance(client, OpenCodeClient)
        self.assertEqual(question, "jak sprawdzić id procesu")

    def test_not_installed_returns_1_with_polish_message(self):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(cli, "load", side_effect=config.NotInstalledError(
                "Program mentor nie jest zainstalowany.")), \
                redirect_stdout(out), redirect_stderr(err):
            code = cli.main([])
        self.assertEqual(code, 1)
        self.assertIn("Błąd", err.getvalue())
        self.assertIn("zainstalowany", err.getvalue())

    def test_config_error_returns_1(self):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(cli, "load", side_effect=config.ConfigError("zła konfiguracja")), \
                redirect_stdout(out), redirect_stderr(err):
            code = cli.main([])
        self.assertEqual(code, 1)
        self.assertIn("zła konfiguracja", err.getvalue())

    def test_opencode_error_from_runner_returns_1(self):
        with mock.patch.object(cli, "run_tutoring", side_effect=OpenCodeError("brak sieci")):
            code, out, err = self.run_cli([])
        self.assertEqual(code, 1)
        self.assertIn("brak sieci", err)

    def test_runner_exit_code_is_returned(self):
        with mock.patch.object(cli, "run_advisor", return_value=1):
            code, _, _ = self.run_cli(["pytanie"])
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
