import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from linux_mentor import brain, cli, config, courses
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

    def test_keyboard_interrupt_in_tutoring_prints_clean_message(self):
        with mock.patch.object(cli, "run_tutoring", side_effect=KeyboardInterrupt):
            code, out, err = self.run_cli([])
        self.assertEqual(code, 130)
        self.assertIn("Przerwano.", out)
        self.assertNotIn("Traceback", out + err)

    def test_keyboard_interrupt_in_advisor_prints_clean_message(self):
        with mock.patch.object(cli, "run_advisor", side_effect=KeyboardInterrupt):
            code, out, err = self.run_cli(["pytanie"])
        self.assertEqual(code, 130)
        self.assertIn("Przerwano.", out)
        self.assertNotIn("Traceback", out + err)

    def test_keyboard_interrupt_in_dalej_kurs_and_stan_is_clean(self):
        cases = [
            (["dalej"], "run_tutoring"),
            (["kurs"], "_kurs"),
            (["stan"], "_stan"),
        ]
        for argv, target in cases:
            with mock.patch.object(cli, "load_last_session", return_value=None), \
                    mock.patch.object(cli, target, side_effect=KeyboardInterrupt):
                code, out, err = self.run_cli(argv)
            self.assertEqual(code, 130, argv)
            self.assertIn("Przerwano.", out, argv)
            self.assertNotIn("Traceback", out + err, argv)

    def test_keyboard_interrupt_during_load_prints_clean_message(self):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(cli, "load", side_effect=KeyboardInterrupt), \
                redirect_stdout(out), redirect_stderr(err):
            code = cli.main([])
        self.assertEqual(code, 130)
        self.assertIn("Przerwano.", out.getvalue())
        self.assertNotIn("Traceback", out.getvalue() + err.getvalue())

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
        self.assertIn("kurs", out)
        self.assertEqual(err, "")
        load.assert_not_called()

    def test_kurs_lists_bundled_courses_and_creates_missing_maps(self):
        code, out, err = self.run_cli(["kurs"])
        self.assertEqual(code, 0)
        self.assertIn("Kursy:", out)
        for title in ("LPI Linux Essentials (010-200)", "LPIC-1 (101-500 i 102-500)",
                      "Laby praktyczne"):
            self.assertIn(title, out)
        self.assertIn("mentor kurs", out)
        self.assertTrue((self.vault / brain.KURSY_REL / "lpi-linux-essentials.md").is_file())
        self.assertEqual(err, "")

    def test_kurs_sets_active_by_alias_and_disables(self):
        code, out, _ = self.run_cli(["kurs", "lpi"])
        self.assertEqual(code, 0)
        self.assertIn("Ustawiono aktywny kurs: LPI Linux Essentials (010-200)", out)
        code, out, _ = self.run_cli(["kurs"])
        self.assertIn("[aktywny]", next(line for line in out.splitlines()
                                        if "LPI Linux Essentials (010-200)" in line))
        code, out, _ = self.run_cli(["kurs", "zadne"])
        self.assertEqual(code, 0)
        self.assertIn("Wyłączono aktywny kurs", out)
        self.assertIsNone(courses.read_active_id(self.vault)[0])

    def test_kurs_ambiguous_query_lists_candidates_and_keeps_active(self):
        self.run_cli(["kurs", "lpi"])
        extra = brain.kursy_dir(self.vault) / "linux-dodatkowy.md"
        extra.write_text(
            "---\n"
            "id: linux-dodatkowy\n"
            'title: "Linux dodatkowy"\n'
            "aliases: [dodatkowy]\n"
            "type: course\n"
            "source: linux-mentor\n"
            "updated: 2026-12-19\n"
            "---\n"
            "# Linux dodatkowy\n\n"
            "## Mapowanie lekcji\n\n"
            "| Lekcja | Dział | Temat | Lab |\n"
            "|---|---|---|---|\n"
            "| 1.1 | 000.0 | Dodatkowy | — |\n",
            encoding="utf-8")
        code, out, _ = self.run_cli(["kurs", "linux"])
        self.assertEqual(code, 1)
        self.assertIn("pasuje do kilku kursów", out)
        self.assertIn("LPI Linux Essentials (010-200)", out)
        self.assertIn("Linux dodatkowy", out)
        self.assertEqual(courses.read_active_id(self.vault)[0], "lpi-linux-essentials")

    def test_kurs_unknown_name_returns_1(self):
        code, out, _ = self.run_cli(["kurs", "nie-ma"])
        self.assertEqual(code, 1)
        self.assertIn("Nie znalazłem kursu", out)

    def test_kurs_numeric_choice_takes_precedence_over_substring(self):
        code, out, _ = self.run_cli(["kurs", "1"])
        self.assertEqual(code, 0)
        self.assertIn("Ustawiono aktywny kurs: Laby praktyczne", out)
        self.assertEqual(courses.read_active_id(self.vault)[0], "laby-praktyczne")

    def test_kurs_save_error_returns_warning_and_1(self):
        with mock.patch.object(courses, "set_active", side_effect=OSError("odmowa")):
            code, out, _ = self.run_cli(["kurs", "lpi"])
        self.assertEqual(code, 1)
        self.assertIn("Nie udało się zapisać wyboru kursu", out)

    def test_kurs_prints_warning_about_bad_map(self):
        self.run_cli(["kurs"])
        bad = brain.kursy_dir(self.vault) / "zla.md"
        bad.write_text("---\ntype: course\nid: zla\n---\n", encoding="utf-8")
        code, out, _ = self.run_cli(["kurs"])
        self.assertEqual(code, 0)
        self.assertIn("UWAGA", out)
        self.assertIn("zla.md", out)

    def test_stan_shows_active_course_progress_and_mapping(self):
        self.make_progress()
        self.run_cli(["kurs", "lpi"])
        path = brain.progress_path(self.vault)
        text = path.read_text(encoding="utf-8")
        for lesson in ("1.1 Poruszanie się", "1.2 Tworzenie, kopiowanie i przenoszenie"):
            text = text.replace(f"| {lesson} | do zrobienia |", f"| {lesson} | zrobione |")
        text = text.replace("Następna lekcja: 1.1 Poruszanie się",
                            "Następna lekcja: 1.3 Czytanie plików")
        path.write_text(text, encoding="utf-8")
        code, out, err = self.run_cli(["stan"])
        self.assertEqual(code, 0)
        self.assertIn("Kurs: LPI Linux Essentials (010-200) — ukończone lekcje kursu: 2/32",
                      out)
        self.assertIn("Bieżąca lekcja 1.3:", out)
        self.assertIn("- 013.2 Redirekcje i przetwarzanie tekstu — lab: OverTheWire Bandit 8–10",
                      out)
        self.assertEqual(err, "")

    def test_stan_without_active_course_has_no_course_section(self):
        self.make_progress()
        code, out, _ = self.run_cli(["stan"])
        self.assertEqual(code, 0)
        self.assertNotIn("Kurs:", out)

    def test_stan_with_unmapped_lesson_prints_brak_mapowania(self):
        self.make_progress()
        self.run_cli(["kurs", "lpi"])
        path = brain.progress_path(self.vault)
        text = path.read_text(encoding="utf-8").replace(
            "Następna lekcja: 1.1 Poruszanie się",
            "Następna lekcja: 7.1 Pierwszy katalog i zapisy")
        path.write_text(text, encoding="utf-8")
        code, out, err = self.run_cli(["stan"])
        self.assertEqual(code, 0)
        self.assertIn("Bieżąca lekcja 7.1:", out)
        self.assertIn("brak mapowania w tym kursie", out)
        self.assertEqual(err, "")

    def test_stan_warns_about_unknown_active_course(self):
        self.make_progress()
        self.run_cli(["kurs", "lpi"])
        (brain.kursy_dir(self.vault) / courses.AKTYWNY_NAME).write_text(
            "---\ntype: reference\naktywny: nie-ma\n---\n", encoding="utf-8")
        code, out, err = self.run_cli(["stan"])
        self.assertEqual(code, 0)
        self.assertIn("UWAGA", out)
        self.assertIn("nie istnieje", out)
        self.assertNotIn("Kurs:", out)
        self.assertEqual(err, "")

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
