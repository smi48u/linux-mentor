import tempfile
import unittest
from pathlib import Path
from typing import Optional
from unittest import mock

from linux_mentor import brain, courses, plan

TABLE_HEADER = "| Lekcja | Dział | Temat | Lab |\n|---|---|---|---|\n"


def make_course(path: Path, cid: Optional[str] = "test",
                title: Optional[str] = "Kurs testowy",
                aliases: str = "[t, testowy]", kind: str = "course",
                body: Optional[str] = None) -> Path:
    lines = ["---"]
    if cid is not None:
        lines.append(f"id: {cid}")
    if title is not None:
        lines.append(f'title: "{title}"')
    lines.append(f"aliases: {aliases}")
    lines.append(f"type: {kind}")
    lines.append("---")
    if body is None:
        body = "## Mapowanie lekcji\n\n" + TABLE_HEADER + "| 1.1 | 012.3 | Pliki | Lab |\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n" + body, encoding="utf-8")
    return path


class CoursesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.vault = self.root / "Brain"
        self.kursy = self.vault / "20 Projekty" / "Nauka Linuksa" / "Kursy"

    def tearDown(self):
        self.tmp.cleanup()

    def test_parse_course_reads_frontmatter_rows_and_multiple_rows_per_lesson(self):
        body = ("# Test\n\n| Inna | Tabela |\n|---|---|\n| 1.1 | Nieczytaj |\n\n"
                "## Mapowanie lekcji\n\n" + TABLE_HEADER +
                "| 1.1 | 012.3 | Pliki | Bandit 0-1 |\n"
                "| 1.1 | 012.4 | Katalogi | — |\n")
        path = make_course(self.kursy / "test.md", body=body)
        course, warnings = courses.parse_course(path)
        self.assertEqual(warnings, [])
        self.assertEqual(course.id, "test")
        self.assertEqual(course.title, "Kurs testowy")
        self.assertEqual(course.aliases, ("t", "testowy"))
        self.assertEqual(course.path, path)
        self.assertEqual(len(course.rows), 2)
        self.assertEqual(course.rows[0], courses.MappingRow("1.1", "012.3", "Pliki", "Bandit 0-1"))
        self.assertEqual(course.rows[1], courses.MappingRow("1.1", "012.4", "Katalogi", "—"))

    def test_parse_course_preserves_empty_and_dash_lab(self):
        body = ("## Mapowanie lekcji\n\n" + TABLE_HEADER +
                "| 1.1 | 012.3 | Pliki | |\n"
                "| 1.2 | 012.4 | Katalogi | — |\n")
        path = make_course(self.kursy / "test.md", body=body)
        course, warnings = courses.parse_course(path)
        self.assertEqual(warnings, [])
        self.assertEqual([row.lab for row in course.rows], ["", "—"])

    def test_parse_course_warns_about_unknown_lesson_and_bad_row(self):
        body = ("## Mapowanie lekcji\n\n" + TABLE_HEADER +
                "| 99.9 | 000.0 | Nieznana | — |\n"
                "| 1.2 | 103.1 | Tylko trzy |\n"
                "| 1.2 | 103.1 | Poprawny | Lab |\n")
        path = make_course(self.kursy / "test.md", body=body)
        course, warnings = courses.parse_course(path)
        self.assertEqual(len(warnings), 2)
        self.assertTrue(any("nieznana lekcja" in warning for warning in warnings))
        self.assertTrue(any("nieprawidłowy wiersz" in warning for warning in warnings))
        self.assertEqual(course.rows,
                         (courses.MappingRow("1.2", "103.1", "Poprawny", "Lab"),))

    def test_parse_course_ignores_non_course_and_rejects_missing_id_or_title(self):
        note = make_course(self.kursy / "note.md", kind="note")
        self.assertEqual(courses.parse_course(note), (None, []))

        no_title = make_course(self.kursy / "no-title.md", title=None)
        course, warnings = courses.parse_course(no_title)
        self.assertIsNone(course)
        self.assertEqual(len(warnings), 1)
        self.assertIn("title", warnings[0])

        unreadable = make_course(self.kursy / "unreadable.md")
        with mock.patch.object(Path, "read_text", side_effect=PermissionError("odmowa")):
            course, warnings = courses.parse_course(unreadable)
        self.assertIsNone(course)
        self.assertEqual(len(warnings), 1)
        self.assertIn("Nie mogę odczytać", warnings[0])

    def test_parse_course_warns_on_non_utf8_file(self):
        self.kursy.mkdir(parents=True)
        path = self.kursy / "zepsuta.md"
        path.write_bytes(b"\xff\xfe\x00")
        course, warnings = courses.parse_course(path)
        self.assertIsNone(course)
        self.assertEqual(len(warnings), 1)
        self.assertIn("Nie mogę odczytać", warnings[0])

    def test_parse_course_warns_about_unterminated_frontmatter(self):
        self.kursy.mkdir(parents=True)
        path = self.kursy / "urwany.md"
        path.write_text("---\ntype: course\nid: test\ntitle: Test\n", encoding="utf-8")
        course, warnings = courses.parse_course(path)
        self.assertIsNone(course)
        self.assertEqual(len(warnings), 1)
        self.assertIn("frontmatter", warnings[0])

    def test_parse_course_missing_mapping_table_returns_course_with_warning(self):
        path = make_course(self.kursy / "test.md", body="# Kurs\n\nBez mapy.\n")
        course, warnings = courses.parse_course(path)
        self.assertIsNotNone(course)
        self.assertEqual(course.rows, ())
        self.assertEqual(len(warnings), 1)
        self.assertIn("Mapowanie lekcji", warnings[0])
        self.assertIn(str(path), warnings[0])

    def test_discover_skips_active_file_and_duplicate_id_with_warning(self):
        a = make_course(self.kursy / "a.md", cid="k1", title="A")
        b = make_course(self.kursy / "b.md", cid="k1", title="B")
        (self.kursy / "Aktywny.md").write_text("aktywny: k1\n", encoding="utf-8")
        make_course(self.kursy / "notatka.md", kind="note")
        found, warnings = courses.discover_courses(self.vault)
        self.assertEqual([course.path for course in found], [a])
        self.assertNotIn(b, [course.path for course in found])
        self.assertEqual(len(warnings), 1)
        self.assertIn("k1", warnings[0])
        self.assertIn("b.md", warnings[0])

    def test_discover_missing_directory_returns_empty(self):
        self.assertEqual(courses.discover_courses(self.vault), ([], []))

    def test_ensure_copies_missing_bundled_maps_and_never_overwrites(self):
        bundled = self.root / "bundled"
        bundled.mkdir()
        (bundled / "a.md").write_text("z pakietu A", encoding="utf-8")
        (bundled / "b.md").write_text("z pakietu B", encoding="utf-8")
        self.kursy.mkdir(parents=True)
        (self.kursy / "a.md").write_text("moja wersja", encoding="utf-8")
        with mock.patch.object(courses, "BUNDLED_DIR", bundled):
            self.assertEqual(courses.ensure_courses(self.vault), [])
            self.assertEqual((self.kursy / "a.md").read_text(encoding="utf-8"),
                             "moja wersja")
            self.assertEqual((self.kursy / "b.md").read_text(encoding="utf-8"),
                             "z pakietu B")
            self.assertEqual(courses.ensure_courses(self.vault), [])
        self.assertEqual((self.kursy / "a.md").read_text(encoding="utf-8"), "moja wersja")

    def test_ensure_does_not_write_through_dangling_symlink(self):
        bundled = self.root / "bundled"
        bundled.mkdir()
        (bundled / "a.md").write_text("A", encoding="utf-8")
        self.kursy.mkdir(parents=True)
        outside = self.root / "poza.md"
        destination = self.kursy / "a.md"
        destination.symlink_to(outside)
        with mock.patch.object(courses, "BUNDLED_DIR", bundled):
            self.assertEqual(courses.ensure_courses(self.vault), [])
        self.assertFalse(outside.exists())
        self.assertTrue(destination.is_symlink())

    def test_ensure_reports_io_errors_as_polish_warnings(self):
        bundled = self.root / "bundled"
        bundled.mkdir()
        (bundled / "a.md").write_text("A", encoding="utf-8")
        with mock.patch.object(courses, "BUNDLED_DIR", bundled), \
                mock.patch.object(courses.shutil, "copyfile",
                                  side_effect=PermissionError("odmowa")):
            warnings = courses.ensure_courses(self.vault)
        self.assertEqual(len(warnings), 1)
        self.assertIn("Nie mogę", warnings[0])

    def test_bundled_courses_exist_have_expected_ids_and_valid_lesson_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp)
            self.assertEqual(courses.ensure_courses(vault), [])
            found, warnings = courses.discover_courses(vault)
            self.assertEqual(warnings, [])
            self.assertEqual({c.id: c.title for c in found}, {
                "lpi-linux-essentials": "LPI Linux Essentials (010-200)",
                "lpic-1": "LPIC-1 (101-500 i 102-500)",
                "laby-praktyczne": "Laby praktyczne",
            })
            valid = {l.id for l in plan.lessons()}
            for course in found:
                self.assertTrue(course.rows)
                self.assertTrue(all(row.lesson_id in valid for row in course.rows))
            essentials = next(c for c in found if c.id == "lpi-linux-essentials")
            lpic = next(c for c in found if c.id == "lpic-1")
            labs = next(c for c in found if c.id == "laby-praktyczne")
            self.assertEqual(len({r.lesson_id for r in essentials.rows}), 32)
            self.assertEqual(len({r.lesson_id for r in lpic.rows}), 34)
            self.assertTrue(any("103.1" in r.section for r in lpic.rows))
            self.assertTrue(any("OverTheWire" in r.lab for r in labs.rows))

    def test_ensure_reports_directory_creation_error(self):
        bundled = self.root / "bundled"
        bundled.mkdir()
        (bundled / "a.md").write_text("A", encoding="utf-8")
        with mock.patch.object(courses, "BUNDLED_DIR", bundled), \
                mock.patch.object(Path, "mkdir", side_effect=PermissionError("brak")):
            warnings = courses.ensure_courses(self.vault)
        self.assertEqual(len(warnings), 1)
        self.assertIn("Nie mogę", warnings[0])

    def test_set_active_and_read_roundtrip_and_off(self):
        self.assertEqual(courses.ensure_courses(self.vault), [])
        self.assertEqual(courses.active_course(self.vault), (None, []))
        available, warnings = courses.discover_courses(self.vault)
        self.assertEqual(warnings, [])
        course = courses.match_course("lpi", available).course
        self.assertIsNotNone(course)
        courses.set_active(self.vault, course)
        self.assertEqual(courses.read_active_id(self.vault),
                         ("lpi-linux-essentials", []))
        active, warnings = courses.active_course(self.vault)
        self.assertEqual(warnings, [])
        self.assertEqual(active.title, "LPI Linux Essentials (010-200)")
        courses.set_active(self.vault, None)
        self.assertEqual(courses.read_active_id(self.vault), (None, []))
        self.assertEqual(courses.active_course(self.vault), (None, []))

    def test_active_unknown_id_or_unreadable_file_warns(self):
        self.assertEqual(courses.ensure_courses(self.vault), [])
        available, _ = courses.discover_courses(self.vault)
        (self.kursy / "Aktywny.md").write_text(
            "---\naktywny: nie-ma\n---\n", encoding="utf-8")
        active, warnings = courses.active_course(self.vault)
        self.assertIsNone(active)
        self.assertEqual(len(warnings), 1)
        self.assertIn("nie istnieje", warnings[0])

        with mock.patch.object(Path, "read_text", side_effect=PermissionError("odmowa")):
            active, warnings = courses.active_course(self.vault, available)
        self.assertIsNone(active)
        self.assertEqual(len(warnings), 1)
        self.assertIn("Nie mogę odczytać", warnings[0])

    def test_non_utf8_active_file_warns_without_traceback(self):
        self.kursy.mkdir(parents=True)
        (self.kursy / courses.AKTYWNY_NAME).write_bytes(b"\xff\xfe")
        active_id, warnings = courses.read_active_id(self.vault)
        self.assertIsNone(active_id)
        self.assertEqual(len(warnings), 1)
        self.assertIn("Nie mogę odczytać", warnings[0])
        active, warnings = courses.active_course(self.vault)
        self.assertIsNone(active)
        self.assertTrue(any("Nie mogę odczytać" in warning for warning in warnings))

    def test_read_active_id_warns_on_missing_frontmatter_or_field(self):
        self.kursy.mkdir(parents=True, exist_ok=True)
        active_file = self.kursy / "Aktywny.md"
        active_file.write_text("bez frontmattera\n", encoding="utf-8")
        active_id, warnings = courses.read_active_id(self.vault)
        self.assertIsNone(active_id)
        self.assertEqual(len(warnings), 1)
        active_file.write_text("---\ntype: reference\n---\n", encoding="utf-8")
        active_id, warnings = courses.read_active_id(self.vault)
        self.assertIsNone(active_id)
        self.assertEqual(len(warnings), 1)
        self.assertIn("aktywny", warnings[0])
        active_file.write_text("---\naktywny: brak\n---\n", encoding="utf-8")
        self.assertEqual(courses.read_active_id(self.vault), (None, []))

    def test_match_prefers_exact_alias_number_then_unique_fragment(self):
        self.assertEqual(courses.ensure_courses(self.vault), [])
        found, warnings = courses.discover_courses(self.vault)
        self.assertEqual(warnings, [])
        self.assertEqual(courses.match_course("lpi", found).course.id,
                         "lpi-linux-essentials")
        self.assertEqual(courses.match_course("lpic1", found).course.id, "lpic-1")
        self.assertEqual(courses.match_course("LPI-LINUX-ESSENTIALS", found).course.id,
                         "lpi-linux-essentials")
        self.assertEqual(courses.match_course("1", found).course.id, found[0].id)
        self.assertEqual(courses.match_course("LPIC-1 (101-500 i 102-500)", found).course.id,
                         "lpic-1")
        self.assertEqual(courses.match_course("linux essentials", found).course.id,
                         "lpi-linux-essentials")
        self.assertEqual(courses.match_course("nie-ma", found),
                         courses.Match(None, ()))

        a = courses.Course("a", "Linux A", (), Path("a.md"), ())
        b = courses.Course("b", "Linux B", (), Path("b.md"), ())
        result = courses.match_course("linux", [b, a])
        self.assertIsNone(result.course)
        self.assertEqual(result.candidates, (b, a))

    def test_course_progress_counts_unique_done_lessons(self):
        body = ("## Mapowanie lekcji\n\n" + TABLE_HEADER +
                "| 1.1 | 012.3 | Pliki | Lab |\n"
                "| 1.1 | 012.4 | Katalogi | — |\n"
                "| 1.2 | 012.5 | Inne | — |\n")
        path = make_course(self.kursy / "test.md", body=body)
        course, warnings = courses.parse_course(path)
        self.assertEqual(warnings, [])
        table = ("| Moduł | Lekcja | Status | Data |\n"
                 "|---|---|---|---|\n"
                 "| 1. Podstawy | 1.1 Pliki | zrobione | 2026-12-19 |\n"
                 "| 1. Podstawy | 1.2 Katalogi | w trakcie |  |\n")
        progress = brain.Progress(True, table, "1.2 Katalogi")
        self.assertEqual(courses.course_progress(course, progress), (1, 2))
        self.assertEqual(courses.course_progress(
            course, brain.Progress(False, "", None)), (0, 2))

    def test_context_block_lists_all_rows_and_missing_mapping(self):
        body = ("## Mapowanie lekcji\n\n" + TABLE_HEADER +
                "| 1.1 | 012.3 | Pliki | Bandit 0-1 |\n"
                "| 1.1 | 012.4 | Katalogi | — |\n")
        path = make_course(self.kursy / "test.md", title="Kurs testowy", body=body)
        course, warnings = courses.parse_course(path)
        self.assertEqual(warnings, [])
        block = courses.context_block(course, "1.1")
        lines = block.splitlines()
        self.assertEqual(lines[0], "[KURS: Kurs testowy]")
        self.assertEqual(lines[1], f"Plik kursu: {path}")
        self.assertIn("Bieżąca lekcja 1.1:", lines)
        self.assertIn("- 012.3 Pliki — lab: Bandit 0-1", lines)
        self.assertIn("- 012.4 Katalogi", lines)
        self.assertNotIn("- 012.4 Katalogi — lab: —", lines)
        self.assertIn("brak mapowania w tym kursie",
                      courses.context_block(course, "9.9"))
        self.assertIn("Bieżąca lekcja: brak",
                      courses.context_block(course, None))

    def test_stan_lines_show_done_and_current_mapping(self):
        body = ("## Mapowanie lekcji\n\n" + TABLE_HEADER +
                "| 1.1 | 012.3 | Pliki | Lab 1 |\n"
                "| 1.2 | 012.4 | Katalogi | Lab 2 |\n")
        path = make_course(self.kursy / "test.md", title="Kurs testowy", body=body)
        course, warnings = courses.parse_course(path)
        self.assertEqual(warnings, [])
        table = ("| Moduł | Lekcja | Status | Data |\n"
                 "|---|---|---|---|\n"
                 "| 1. Podstawy | 1.1 Pliki | zrobione | 2026-12-19 |\n"
                 "| 1. Podstawy | 1.2 Katalogi | do zrobienia |  |\n")
        progress = brain.Progress(True, table, "1.2 Katalogi")
        self.assertEqual(courses.stan_lines(course, "1.2", progress), [
            "Kurs: Kurs testowy — ukończone lekcje kursu: 1/2",
            "Bieżąca lekcja 1.2:",
            "- 012.4 Katalogi — lab: Lab 2",
        ])

    def test_lesson_id_from_next_accepts_known_id_only(self):
        self.assertEqual(courses.lesson_id_from_next("1.1 Poruszanie się"), "1.1")
        self.assertIsNone(courses.lesson_id_from_next(
            "brak — wszystkie lekcje zrobione"))
        self.assertIsNone(courses.lesson_id_from_next(None))
        self.assertIsNone(courses.lesson_id_from_next("99.9 X"))


if __name__ == "__main__":
    unittest.main()
