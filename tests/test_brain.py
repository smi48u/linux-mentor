import tempfile
import unittest
from pathlib import Path
from unittest import mock

from linux_mentor import brain

HUB = "---\ntitle: IT\n---\n# IT\n\n## 🐧 Linux\n\n- [[tmux]]\n\n## X\n"


def make_brain(root: Path) -> Path:
    vault = root / "Brain"
    (vault / "Huby").mkdir(parents=True)
    (vault / "Start.md").write_text("start", encoding="utf-8")
    (vault / "Huby" / "IT.md").write_text(HUB, encoding="utf-8")
    return vault


class BrainTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.backups = self.root / "kopie"
        self.vault = make_brain(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def run_ensure(self):
        return brain.ensure_project(self.vault, "2026-12-19", backup_dir=self.backups)

    def progress_text(self):
        return brain.progress_path(self.vault).read_text(encoding="utf-8")

    def test_first_run_creates_page_progress_and_hub_link(self):
        self.assertEqual(self.run_ensure(), [])
        page = self.vault / brain.PAGE_REL
        self.assertIn("type: project", page.read_text(encoding="utf-8"))
        self.assertIn("## Dziennik prac", page.read_text(encoding="utf-8"))
        text = self.progress_text()
        self.assertEqual(text.count("| do zrobienia |"), 39)
        self.assertIn("Następna lekcja: 1.1 Poruszanie się", text)
        self.assertIn("updated: 2026-12-19", text)
        self.assertTrue((self.vault / brain.CHEATS_REL).is_dir())
        hub = (self.vault / brain.HUB_REL).read_text(encoding="utf-8")
        self.assertEqual(hub.count(brain.HUB_LINK), 1)
        self.assertLess(hub.index(brain.HUB_LINK), hub.index("- [[tmux]]"))

    def test_second_run_changes_nothing(self):
        self.run_ensure()
        before = sorted((p, p.read_text(encoding="utf-8")) for p in self.vault.rglob("*.md"))
        self.assertEqual(self.run_ensure(), [])
        after = sorted((p, p.read_text(encoding="utf-8")) for p in self.vault.rglob("*.md"))
        self.assertEqual(before, after)

    def test_hub_link_added_once_and_skipped_without_section(self):
        self.run_ensure()
        self.run_ensure()
        self.assertEqual((self.vault / brain.HUB_REL).read_text(encoding="utf-8").count(brain.HUB_LINK), 1)
        (self.vault / brain.HUB_REL).write_text("# IT\n", encoding="utf-8")
        warnings = self.run_ensure()
        self.assertEqual(len(warnings), 1)
        self.assertIn("Huby/IT.md", warnings[0])
        self.assertEqual((self.vault / brain.HUB_REL).read_text(encoding="utf-8"), "# IT\n")

    def test_new_lessons_appended_existing_rows_kept(self):
        self.run_ensure()
        path = brain.progress_path(self.vault)
        lines = path.read_text(encoding="utf-8").split("\n")
        lines = [ln for ln in lines if not ln.startswith("| 7. Git i GitHub | 7.5 ")]
        lines += ["| uwaga | coś | — | — |", "<!-- uwaga -->"]
        path.write_text("\n".join(lines), encoding="utf-8")
        self.assertEqual(self.run_ensure(), [])
        text = self.progress_text()
        self.assertIn("| 7. Git i GitHub | 7.5 Współpraca i porządek w repozytorium | do zrobienia | — |", text)
        self.assertIn("| uwaga | coś | — | — |", text)
        self.assertIn("<!-- uwaga -->", text)
        self.assertEqual(text.count("| do zrobienia |"), 39)

    def test_unreadable_table_returns_warning_and_keeps_file(self):
        self.run_ensure()
        path = brain.progress_path(self.vault)
        path.write_text("pomieszana treść\n", encoding="utf-8")
        warnings = self.run_ensure()
        self.assertEqual(len(warnings), 1)
        self.assertIn("Postępy.md", warnings[0])
        self.assertEqual(path.read_text(encoding="utf-8"), "pomieszana treść\n")

    def test_read_progress_parses_next_lesson_and_ignores_foreign_rows(self):
        self.run_ensure()
        path = brain.progress_path(self.vault)
        path.write_text(self.progress_text() + "| uwaga | coś | — | — |\n", encoding="utf-8")
        progress = brain.read_progress(self.vault)
        self.assertTrue(progress.ok)
        self.assertEqual(progress.next_lesson, "1.1 Poruszanie się")
        self.assertIn("| 1. Pliki i terminal | 1.1 Poruszanie się | do zrobienia | — |", progress.table)
        self.assertNotIn("uwaga", progress.table)
        self.assertFalse(brain.read_progress(self.root / "brak").ok)

    def test_backup_copy_written_outside_brain(self):
        self.run_ensure()
        path = brain.progress_path(self.vault)
        lines = [ln for ln in path.read_text(encoding="utf-8").split("\n") if not ln.startswith("| 7. ")]
        path.write_text("\n".join(lines), encoding="utf-8")
        self.run_ensure()
        copies = list(self.backups.rglob("Postępy.md"))
        self.assertEqual(len(copies), 1)
        self.assertNotIn("| 7. ", copies[0].read_text(encoding="utf-8"))
        self.assertEqual(list(self.vault.rglob("Postępy*.md")), [path])

    def test_hub_permission_error_becomes_warning(self):
        with mock.patch.object(brain, "_add_hub_link", side_effect=PermissionError("odmowa")):
            warnings = self.run_ensure()
        self.assertTrue(any("Nie mogę zmienić huba" in w for w in warnings))
        self.assertTrue(brain.progress_path(self.vault).is_file())
        self.assertTrue((self.vault / brain.PAGE_REL).is_file())

    def test_backup_project_copies_outside_brain(self):
        self.assertIsNone(brain.backup_project(self.vault, backup_dir=self.backups))
        self.run_ensure()
        target = brain.backup_project(self.vault, backup_dir=self.backups)
        self.assertIsNotNone(target)
        self.assertTrue((target / "Nauka Linuksa.md").is_file())
        self.assertTrue((target / "Postępy.md").is_file())
        self.assertNotIn(self.vault, target.parents)

    def test_lesson_statuses_map_ids_from_readable_table(self):
        self.run_ensure()
        path = brain.progress_path(self.vault)
        text = path.read_text(encoding="utf-8").replace(
            "| 1.1 Poruszanie się | do zrobienia |",
            "| 1.1 Poruszanie się | zrobione |")
        path.write_text(text, encoding="utf-8")
        statuses = brain.statuses(brain.read_progress(self.vault))
        self.assertEqual(statuses["1.1"], "zrobione")
        self.assertEqual(statuses["1.2"], "do zrobienia")
        self.assertEqual(brain.statuses(brain.Progress(False, "", None)), {})

    def test_backup_project_copies_course_files_as_subdirectory(self):
        self.run_ensure()
        kursy = brain.kursy_dir(self.vault)
        kursy.mkdir(parents=True, exist_ok=True)
        (kursy / "moj-kurs.md").write_text("moja mapa", encoding="utf-8")
        target = brain.backup_project(self.vault, backup_dir=self.backups)
        self.assertEqual((target / "Kursy" / "moj-kurs.md").read_text(encoding="utf-8"),
                         "moja mapa")
