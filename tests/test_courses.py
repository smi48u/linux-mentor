import tempfile
import unittest
from pathlib import Path
from typing import Optional
from unittest import mock

from linux_mentor import courses, plan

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


if __name__ == "__main__":
    unittest.main()
