import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from linux_mentor import brain, config, courses, runner


class FakeClient:
    """Zamiana klienta OpenCode: zwraca kolejne zaprogramowane odpowiedzi."""

    def __init__(self, replies, on_message=None):
        self.messages = []
        self.replies = list(replies)
        self.on_message = on_message

    def ask(self, message, session_id=None):
        self.messages.append((message, session_id))
        if self.on_message:
            self.on_message(message)
        return runner.Reply(*self.replies.pop(0))


def make_vault(root: Path) -> Path:
    vault = root / "Brain"
    (vault / "Huby").mkdir(parents=True)
    (vault / "Start.md").write_text("start", encoding="utf-8")
    (vault / "Huby" / "IT.md").write_text("# IT\n\n## 🐧 Linux\n\n- x\n", encoding="utf-8")
    return vault


class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.old_state = os.environ.get("XDG_STATE_HOME")
        os.environ["XDG_STATE_HOME"] = str(self.root / "stan")
        self.vault = make_vault(self.root)
        self.cfg = config.Config(brain_path=self.vault, exercise_dir=self.root / "cw",
                                 model="m", agent="a", machine="komputer")
        self.outputs = []

    def tearDown(self):
        if self.old_state is None:
            os.environ.pop("XDG_STATE_HOME", None)
        else:
            os.environ["XDG_STATE_HOME"] = self.old_state
        self.tmp.cleanup()

    def out(self, text):
        self.outputs.append(text)

    def printed(self):
        return "\n".join(self.outputs)

    # --- komendy ---
    def test_shell_step_runs_in_cwd_and_tracks_cd(self):
        (self.root / "pod").mkdir()
        result = runner.run_shell_step("cd pod", self.root, "/bin/sh")
        cwd = result.cwd
        self.assertEqual(cwd, self.root / "pod")
        text = runner.run_shell_step("pwd", cwd, "/bin/sh").text
        self.assertEqual(text.strip(), str(self.root / "pod"))

    def test_shell_step_truncates_to_last_200_lines(self):
        text = runner.run_shell_step("seq 1 250", self.root, "/bin/sh").text
        lines = text.split("\n")
        self.assertEqual(lines[0], runner.TRUNCATED_LINES)
        self.assertEqual(len(lines), 201)
        self.assertEqual(lines[1:], [str(n) for n in range(51, 251)])

    def test_shell_step_truncates_long_single_line(self):
        text = runner.run_shell_step("python3 -c \"print('a' * 30000)\"", self.root, "/bin/sh").text
        self.assertTrue(text.startswith(runner.TRUNCATED_CHARS))
        self.assertLessEqual(len(text), runner.MAX_CHARS + len(runner.TRUNCATED_CHARS) + 1)
        self.assertTrue(text.rstrip("\n").endswith("a"))

    def test_shell_step_timeout_is_reported(self):
        slow = self.root / "powolna"
        slow.write_text("#!/bin/sh\nsleep 5\n", encoding="utf-8")
        slow.chmod(slow.stat().st_mode | stat.S_IXUSR)
        text = runner.run_shell_step("cokolwiek", self.root, str(slow), timeout=1).text
        self.assertIn("przekroczono", text)

    # --- wiadomości ---
    def progress(self):
        brain.ensure_project(self.vault, "2026-12-19", backup_dir=self.root / "kopie")
        return brain.read_progress(self.vault)

    def test_opening_message_contains_mode_system_paths_and_state(self):
        message = runner.opening_message(
            "korepetycje", self.progress(),
            {"nazwa": "CachyOS", "dystrybucja": "cachyos", "rodzina": "arch", "powloka": "zsh"},
            "serwer", self.vault, exercise_dir=self.cfg.exercise_dir)
        self.assertIn("[TRYB: korepetycje]", message)
        self.assertIn(
            "[SYSTEM: CachyOS (dystrybucja cachyos, rodzina arch); powłoka: zsh; maszyna: serwer]",
            message)
        self.assertIn(str(brain.progress_path(self.vault)), message)
        self.assertIn(str(brain.page_path(self.vault)), message)
        self.assertIn(str(self.vault / brain.CHEATS_REL), message)
        self.assertIn(f"- Folder ćwiczeń: {self.cfg.exercise_dir}", message)
        self.assertIn("| 1. Pliki i terminal | 1.1 Poruszanie się | do zrobienia | — |", message)
        self.assertIn("Następna lekcja: 1.1 Poruszanie się", message)
        self.assertTrue(message.rstrip().endswith("Rozpocznij."))

    def test_opening_message_for_advisor_question(self):
        message = runner.opening_message(
            "doradca", self.progress(),
            {"nazwa": "D", "dystrybucja": "debian", "rodzina": "debian", "powloka": "bash"},
            "komputer", self.vault, question="jak sprawdzić id procesu")
        self.assertIn("[TRYB: doradca]", message)
        self.assertIn("[PYTANIE]\njak sprawdzić id procesu", message)

    def test_opening_message_for_unreadable_state(self):
        message = runner.opening_message(
            "korepetycje", brain.Progress(False, "", None),
            {"nazwa": "D", "dystrybucja": "debian", "rodzina": "debian", "powloka": "bash"},
            "komputer", self.vault)
        self.assertIn("Stan nauki jest nieczytelny", message)

    def test_opening_message_contains_course_context_before_question(self):
        progress = self.progress()
        self.assertEqual(courses.ensure_courses(self.vault), [])
        found, warnings = courses.discover_courses(self.vault)
        self.assertEqual(warnings, [])
        essentials = next(c for c in found if c.id == "lpi-linux-essentials")
        message = runner.opening_message(
            "korepetycje", progress,
            {"nazwa": "D", "dystrybucja": "debian", "rodzina": "debian", "powloka": "bash"},
            "komputer", self.vault, question="pytanie", course=essentials, lesson_id="1.1")
        self.assertIn("[KURS: LPI Linux Essentials (010-200)]", message)
        self.assertIn(f"Plik kursu: {essentials.path}", message)
        self.assertIn("- 012.3 Pliki, katalogi i ścieżki — lab: OverTheWire Bandit 0–1", message)
        self.assertLess(message.index("[KURS:"), message.index("[PYTANIE]"))

    def test_resume_message_includes_course_context(self):
        self.assertEqual(courses.ensure_courses(self.vault), [])
        found, _ = courses.discover_courses(self.vault)
        essentials = next(c for c in found if c.id == "lpi-linux-essentials")
        message = runner.resume_message("korepetycje", essentials, "1.2")
        self.assertIn("[TRYB: korepetycje]", message)
        self.assertIn("Wróciłem", message)
        self.assertIn("[KURS: LPI Linux Essentials (010-200)]", message)
        self.assertIn("Bieżąca lekcja 1.2:", message)
        self.assertNotIn("[KURS:", runner.resume_message())

    # --- sesje ---
    def replier(self, change_progress):
        def on_message(message):
            if message == runner.closing_message() and change_progress:
                path = brain.progress_path(self.vault)
                path.write_text(
                    path.read_text(encoding="utf-8").replace(
                        "Następna lekcja: 1.1 Poruszanie się",
                        "Następna lekcja: 1.2 Tworzenie, kopiowanie i przenoszenie"),
                    encoding="utf-8")
        return on_message

    def test_tutoring_end_checks_progress_file(self):
        lines = iter(["koniec"])
        client = FakeClient([("Cześć", "ses_1"), ("Zapisałem.", "ses_1")], self.replier(True))
        self.assertEqual(runner.run_tutoring(self.cfg, client, input_fn=lambda: next(lines),
                                             output_fn=self.out), 0)
        self.assertNotIn("UWAGA", self.printed())
        self.assertEqual(client.messages[1][1], "ses_1")

        lines = iter(["koniec"])
        client = FakeClient([("Cześć", "ses_2"), ("Gotowe.", "ses_2")], self.replier(False))
        self.assertEqual(runner.run_tutoring(self.cfg, client, input_fn=lambda: next(lines),
                                             output_fn=self.out), 0)
        self.assertIn("UWAGA: postępy nie zostały zapisane", self.printed())
        self.assertIn(str(brain.progress_path(self.vault)), self.printed())

    def test_tutoring_sends_shell_output_with_exit_code(self):
        lines = iter(["", "   ", "!", "! echo witaj", "koniec"])
        client = FakeClient([("Start", "ses_3"), ("Widzę witaj", "ses_3"), ("Koniec", "ses_3")])
        self.assertEqual(runner.run_tutoring(self.cfg, client, input_fn=lambda: next(lines),
                                             output_fn=self.out), 0)
        self.assertEqual(len(client.messages), 3)
        self.assertTrue(client.messages[1][0].startswith(
            "Wynik komendy (kod wyjścia 0):\n$ echo witaj\nwitaj"))
        self.assertIn("witaj", self.printed())
        self.assertEqual(runner.load_last_session(), {"id": "ses_3", "mode": "korepetycje"})

    def test_tutoring_resume_sends_resume_message(self):
        def eof():
            raise EOFError

        client = FakeClient([("Byliśmy przy", "ses_4"), ("Zapisałem", "ses_4")], self.replier(True))
        self.assertEqual(runner.run_tutoring(self.cfg, client, session_id="ses_4", input_fn=eof,
                                             output_fn=self.out), 0)
        self.assertEqual(client.messages[0], (runner.resume_message(), "ses_4"))

    def test_tutoring_reports_opencode_error(self):
        def fail(message, session_id=None):
            raise runner.OpenCodeError("OpenCode zwrócił błąd")

        client = type("Failing", (), {"ask": staticmethod(fail)})()
        self.assertEqual(runner.run_tutoring(self.cfg, client, input_fn=lambda: "koniec",
                                             output_fn=self.out), 1)
        self.assertIn("OpenCode zwrócił błąd", self.printed())

    def test_tutoring_creates_missing_maps_and_backs_them_up(self):
        lines = iter(["koniec"])
        client = FakeClient([("Cześć", "ses_map"), ("Zapisałem.", "ses_map")], self.replier(True))
        self.assertEqual(runner.run_tutoring(self.cfg, client, input_fn=lambda: next(lines),
                                             output_fn=self.out), 0)
        kursy = self.vault / brain.KURSY_REL
        for name in ("lpi-linux-essentials.md", "lpic-1.md", "laby-praktyczne.md"):
            self.assertTrue((kursy / name).is_file())
        backups = list((self.root / "stan" / "linux-mentor" / "backups").iterdir())
        self.assertTrue(any((folder / "Kursy" / "lpi-linux-essentials.md").is_file()
                            for folder in backups))

    def test_tutoring_without_active_course_sends_no_course_context(self):
        lines = iter(["koniec"])
        client = FakeClient([("Cześć", "ses_n"), ("Zapisałem.", "ses_n")], self.replier(True))
        self.assertEqual(runner.run_tutoring(self.cfg, client, input_fn=lambda: next(lines),
                                             output_fn=self.out), 0)
        self.assertNotIn("[KURS:", client.messages[0][0])

    def test_tutoring_with_active_course_sends_context_on_start_and_resume(self):
        self.assertEqual(courses.ensure_courses(self.vault), [])
        found, _ = courses.discover_courses(self.vault)
        courses.set_active(self.vault, courses.match_course("lpi", found).course)
        lines = iter(["koniec"])
        client = FakeClient([("Cześć", "ses_k"), ("Zapisałem.", "ses_k")], self.replier(False))
        self.assertEqual(runner.run_tutoring(self.cfg, client, input_fn=lambda: next(lines),
                                             output_fn=self.out), 0)
        start = client.messages[0][0]
        self.assertIn("[KURS: LPI Linux Essentials (010-200)]", start)
        self.assertIn("- 012.3 Pliki, katalogi i ścieżki — lab: OverTheWire Bandit 0–1", start)

        client2 = FakeClient([("Wracamy", "ses_k"), ("Zapisałem.", "ses_k")], self.replier(False))
        self.assertEqual(runner.run_tutoring(self.cfg, client2, session_id="ses_k",
                                             mode="korepetycje",
                                             input_fn=lambda: "koniec", output_fn=self.out), 0)
        resume = client2.messages[0][0]
        self.assertIn("[KURS: LPI Linux Essentials (010-200)]", resume)
        self.assertIn("Bieżąca lekcja 1.1:", resume)

    def test_tutoring_warns_about_unknown_active_course(self):
        self.assertEqual(courses.ensure_courses(self.vault), [])
        (brain.kursy_dir(self.vault) / courses.AKTYWNY_NAME).write_text(
            "---\ntype: reference\naktywny: nie-ma\n---\n", encoding="utf-8")
        lines = iter(["koniec"])
        client = FakeClient([("Cześć", "ses_u"), ("Zapisałem.", "ses_u")], self.replier(True))
        self.assertEqual(runner.run_tutoring(self.cfg, client, input_fn=lambda: next(lines),
                                             output_fn=self.out), 0)
        self.assertIn("UWAGA", self.printed())
        self.assertIn("nie istnieje", self.printed())
        self.assertNotIn("[KURS:", client.messages[0][0])

    def test_tutoring_reports_course_prepare_error_as_warning(self):
        lines = iter(["koniec"])
        client = FakeClient([("Cześć", "ses_e"), ("Zapisałem.", "ses_e")], self.replier(True))
        with mock.patch.object(runner.courses, "ensure_courses", side_effect=OSError("odmowa")):
            self.assertEqual(runner.run_tutoring(self.cfg, client,
                                                 input_fn=lambda: next(lines),
                                                 output_fn=self.out), 0)
        self.assertIn("UWAGA", self.printed())
        self.assertIn("map kursów", self.printed())

    def test_advisor_does_not_receive_course_context(self):
        self.assertEqual(courses.ensure_courses(self.vault), [])
        found, _ = courses.discover_courses(self.vault)
        courses.set_active(self.vault, courses.match_course("lpi", found).course)
        client = FakeClient([("Odpowiedź", "ses_dor")])
        self.assertEqual(runner.run_advisor(self.cfg, client, "pytanie", output_fn=self.out), 0)
        self.assertNotIn("[KURS:", client.messages[0][0])

    def test_advisor_single_call_and_save_check(self):
        client = FakeClient([("Odpowiedź", "ses_5")])
        self.assertEqual(runner.run_advisor(self.cfg, client, "jak sprawdzić id procesu",
                                            output_fn=self.out), 0)
        self.assertEqual(len(client.messages), 1)
        self.assertIn("[TRYB: doradca]", client.messages[0][0])
        self.assertIn("UWAGA", self.printed())
        self.assertEqual(runner.load_last_session(), {"id": "ses_5", "mode": "doradca"})

    def test_advisor_quick_mode_skips_save_check(self):
        client = FakeClient([("Odpowiedź", "ses_6")])
        self.assertEqual(runner.run_advisor(self.cfg, client, "Szybko: jak sprawdzić id procesu",
                                            output_fn=self.out), 0)
        self.assertIn("[TRYB: doradca-szybko]", client.messages[0][0])
        self.assertNotIn("UWAGA", self.printed())

    def test_shell_step_reports_missing_shell(self):
        result = runner.run_shell_step("echo x", self.root, str(self.root / "brak-powłoki"))
        self.assertIn("nie udało się uruchomić komendy", result.text)
        self.assertEqual(result.cwd, self.root)
        self.assertIsNone(result.exit_code)

    def test_shell_step_reports_missing_cwd(self):
        result = runner.run_shell_step("echo x", self.root / "nie-ma", "/bin/sh")
        self.assertIn("nie udało się uruchomić komendy", result.text)
        self.assertEqual(result.cwd, self.root / "nie-ma")

    def test_each_session_backs_up_project_files_outside_brain(self):
        for index in range(2):
            client = FakeClient([("Odpowiedź", f"ses_b{index}")])
            self.assertEqual(runner.run_advisor(self.cfg, client, "pytanie"), 0)
        backups = list((self.root / "stan" / "linux-mentor" / "backups").iterdir())
        self.assertGreaterEqual(len(backups), 2)
        for folder in backups:
            self.assertTrue((folder / "Postępy.md").is_file())
            self.assertTrue((folder / "Nauka Linuksa.md").is_file())
        self.assertEqual(list(self.vault.rglob("backups")), [])

    def test_advisor_question_with_szybkosc_is_not_quick(self):
        client = FakeClient([("Odpowiedź", "ses_7")])
        self.assertEqual(runner.run_advisor(self.cfg, client, "jaka jest szybkość kopiowania",
                                            output_fn=self.out), 0)
        self.assertTrue(client.messages[0][0].startswith("[TRYB: doradca]\n"))
        self.assertIn("UWAGA", self.printed())

    def test_colored_output_with_teacher_shell_and_prompt(self):
        with mock.patch.object(runner.ui, "color_enabled", return_value=True):
            lines = iter(["!echo hej", "koniec"])
            client = FakeClient([("Cześć", "ses_c1"), ("Widzę", "ses_c1"), ("Koniec", "ses_c1")],
                                self.replier(True))
            self.assertEqual(runner.run_tutoring(self.cfg, client,
                                                 input_fn=lambda: next(lines),
                                                 output_fn=self.out), 0)
        text = self.printed()
        self.assertRegex(text, r"\n\033\[2m─+\033\[0m\n"
                               r"\033\[1;36mMentor ›\033\[0m\nCześć")
        self.assertIn("\033[2m↳ wynik: echo hej\033[0m", text)
        self.assertIn("\033[90mhej", text)
        self.assertTrue(runner.ui.paint("Ty › ", "prompt", force=True).startswith("\033[1;32m"))

    def test_uncolored_reply_has_no_label_or_ansi(self):
        with mock.patch.object(runner.ui, "color_enabled", return_value=False):
            client = FakeClient([("## Pliki\nUżyj **`ls`**.", "ses_p"), ("Koniec", "ses_p")],
                                self.replier(True))
            self.assertEqual(runner.run_tutoring(self.cfg, client,
                                                 input_fn=lambda: "koniec",
                                                 output_fn=self.out), 0)
        text = self.printed()
        self.assertIn("## Pliki\nUżyj **`ls`**.", text)
        self.assertNotIn("Mentor ›", text)
        self.assertNotIn("─", text)
        self.assertNotIn("\033[", text)

    def test_no_color_env_mentor_color_zero_and_no_tty_are_plain(self):
        class Tty:
            def isatty(self):
                return True

        class NotTty:
            def isatty(self):
                return False

        cases = [
            ({"NO_COLOR": "1"}, Tty()),
            ({"MENTOR_COLOR": "0"}, Tty()),
            ({}, NotTty()),
        ]
        for env, stream in cases:
            self.outputs = []
            with mock.patch.dict(os.environ, env, clear=True), \
                    mock.patch.object(runner.ui.sys, "stdout", stream):
                client = FakeClient([("## Pliki\nUżyj **`ls`**.", "ses_q"),
                                     ("Koniec", "ses_q")], self.replier(False))
                self.assertEqual(runner.run_tutoring(self.cfg, client,
                                                     input_fn=lambda: "koniec",
                                                     output_fn=self.out), 0)
            text = self.printed()
            self.assertIn("## Pliki\nUżyj **`ls`**.", text)
            self.assertNotIn("Mentor ›", text)
            self.assertNotIn("─", text)
            self.assertNotIn("\033[", text)

    def test_colored_teacher_reply_formats_markdown(self):
        with mock.patch.object(runner.ui, "color_enabled", return_value=True):
            lines = iter(["koniec"])
            client = FakeClient([("## Pliki\nUżyj **`ls`**.", "ses_m"), ("Koniec", "ses_m")],
                                self.replier(True))
            self.assertEqual(runner.run_tutoring(self.cfg, client,
                                                 input_fn=lambda: next(lines),
                                                 output_fn=self.out), 0)
        text = self.printed()
        self.assertIn("\033[1;36mMentor ›\033[0m", text)
        self.assertIn("\033[1;35mPliki\033[0m", text)
        self.assertIn("\033[1;33mls\033[0m", text)
        self.assertNotIn("##", text)
        self.assertNotIn("**", text)
        self.assertNotIn("`", text)

    def test_resume_advisor_keeps_mode_and_skips_save_check(self):
        client = FakeClient([("Byliśmy przy zadaniach.", "ses_ad")])
        code = runner.run_tutoring(self.cfg, client, session_id="ses_ad", mode="doradca",
                                   input_fn=lambda: "koniec", output_fn=self.out)
        self.assertEqual(code, 0)
        self.assertEqual(len(client.messages), 1)
        self.assertTrue(client.messages[0][0].startswith("[TRYB: doradca]\n"))
        self.assertIn("Wróciłem", client.messages[0][0])
        self.assertNotIn("UWAGA", self.printed())
        self.assertIn("Byliśmy przy zadaniach.", self.printed())
        self.assertEqual(runner.load_last_session(), {"id": "ses_ad", "mode": "doradca"})

    def test_last_session_roundtrip(self):
        self.assertIsNone(runner.load_last_session())
        runner.save_last_session("ses_x", "doradca")
        self.assertEqual(runner.load_last_session(), {"id": "ses_x", "mode": "doradca"})
