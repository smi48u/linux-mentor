"""Mapy kursów w Brainie: odczyt, odkrywanie i tworzenie z pakietu."""
import shutil
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Sequence, Tuple

from . import brain, plan

BUNDLED_DIR = Path(__file__).resolve().parent / "kursy"
AKTYWNY_NAME = "Aktywny.md"
MAPPING_SECTION = "## Mapowanie lekcji"
TABLE_HEADER = "| Lekcja | Dział | Temat | Lab |"
OFF_VALUES = ("zadne", "żadne", "brak", "off")


class MappingRow(NamedTuple):
    lesson_id: str
    section: str
    topic: str
    lab: str


class Course(NamedTuple):
    id: str
    title: str
    aliases: Tuple[str, ...]
    path: Path
    rows: Tuple[MappingRow, ...]


class Match(NamedTuple):
    course: Optional[Course]
    candidates: Tuple[Course, ...]


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def _split_frontmatter(text: str) -> Tuple[Dict[str, str], str]:
    text = text.lstrip("\ufeff")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    end = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            end = index
            break
    if end is None:
        return {}, text
    meta: Dict[str, str] = {}
    for line in lines[1:end]:
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        if key:
            meta[key] = _unquote(value)
    return meta, "\n".join(lines[end + 1:])


def _has_unterminated_frontmatter(text: str) -> bool:
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        return False
    return not any(line.strip() == "---" for line in lines[1:])


def _parse_aliases(raw: str) -> Tuple[str, ...]:
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        raw = raw[1:-1]
    result = []
    for part in raw.split(","):
        alias = _unquote(part)
        if alias:
            result.append(alias)
    return tuple(result)


def _parse_mapping_rows(body: str, path: Path, valid_ids: set) -> Tuple[List[MappingRow], List[str]]:
    lines = body.splitlines()
    section_index = None
    for index, line in enumerate(lines):
        if line.strip() == MAPPING_SECTION:
            section_index = index
            break
    if section_index is None:
        return [], [f"Mapa kursu {path} nie ma sekcji {MAPPING_SECTION} z tabelą "
                     f"{TABLE_HEADER}; kurs bez mapowań."]
    table_index = None
    for index in range(section_index + 1, len(lines)):
        stripped = lines[index].strip()
        if stripped.startswith("## "):
            break
        if stripped == TABLE_HEADER:
            table_index = index
            break
    if table_index is None:
        return [], [f"Mapa kursu {path} nie ma tabeli {TABLE_HEADER} w sekcji "
                     f"{MAPPING_SECTION}; kurs bez mapowań."]

    rows: List[MappingRow] = []
    warnings: List[str] = []
    for line in lines[table_index + 1:]:
        stripped = line.strip()
        if not stripped:
            if rows:
                break
            continue
        if not stripped.startswith("|"):
            break
        if set(stripped) <= set("|-: "):
            continue
        parts = [part.strip() for part in stripped.strip("|").split("|")]
        if len(parts) != 4 or not parts[1] or not parts[2]:
            warnings.append(f"Mapa kursu {path}: nieprawidłowy wiersz mapy, pomijam: {stripped}")
            continue
        lesson_id, section, topic, lab = parts
        if lesson_id not in valid_ids:
            warnings.append(f"Mapa kursu {path}: nieznana lekcja {lesson_id!r}, pomijam wiersz.")
            continue
        rows.append(MappingRow(lesson_id, section, topic, lab))
    return rows, warnings


def parse_course(path: Path) -> Tuple[Optional[Course], List[str]]:
    """Czyta plik mapy kursu; zwraca kurs (albo None) i polskie ostrzeżenia."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return None, [f"Nie mogę odczytać pliku kursu {path}: {exc}"]
    if _has_unterminated_frontmatter(text):
        return None, [f"Plik kursu {path} ma niepełny frontmatter "
                      "(brak zamykającego ---); pomijam."]
    meta, body = _split_frontmatter(text)
    if meta.get("type", "").strip() != "course":
        return None, []
    course_id = meta.get("id", "").strip()
    title = meta.get("title", "").strip()
    if not course_id or not title:
        return None, [f"Plik kursu {path} nie ma wymaganych pól id i title w frontmatterze; pomijam."]
    valid_ids = {lesson.id for lesson in plan.lessons()}
    rows, warnings = _parse_mapping_rows(body, path, valid_ids)
    course = Course(course_id, title, _parse_aliases(meta.get("aliases", "")),
                    path, tuple(rows))
    return course, warnings


def discover_courses(brain_root: Path) -> Tuple[List[Course], List[str]]:
    """Odkrywa kursy w katalogu Kursy/ Brainu; zwraca kursy i ostrzeżenia."""
    directory = brain.kursy_dir(brain_root)
    try:
        files = sorted(path for path in directory.iterdir()
                       if path.is_file() and path.suffix == ".md" and path.name != AKTYWNY_NAME)
    except FileNotFoundError:
        return [], []
    except OSError as exc:
        return [], [f"Nie mogę odczytać katalogu kursów {directory}: {exc}"]
    result: List[Course] = []
    warnings: List[str] = []
    seen = set()
    for path in files:
        course, course_warnings = parse_course(path)
        warnings.extend(course_warnings)
        if course is None:
            continue
        key = course.id.lower()
        if key in seen:
            warnings.append(f"Mapa kursu {course.path} ma id {course.id!r}, które już istnieje "
                            "(pierwszy plik wygrywa); pomijam.")
            continue
        seen.add(key)
        result.append(course)
    return result, warnings


def ensure_courses(brain_root: Path) -> List[str]:
    """Kopiuje brakujące mapy z pakietu do Kursy/ w Brainie; nigdy nie nadpisuje."""
    target = brain.kursy_dir(brain_root)
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return [f"Nie mogę utworzyć katalogu kursów {target}: {exc}"]
    try:
        bundled = sorted(path for path in BUNDLED_DIR.iterdir()
                         if path.is_file() and path.suffix == ".md")
    except OSError as exc:
        return [f"Nie mogę odczytać wbudowanych map kursów {BUNDLED_DIR}: {exc}"]
    warnings: List[str] = []
    for source in bundled:
        destination = target / source.name
        if destination.exists() or destination.is_symlink():
            continue
        try:
            shutil.copyfile(source, destination)
        except OSError as exc:
            warnings.append(f"Nie mogę skopiować mapy kursu {source.name} do {destination}: {exc}")
    return warnings


def read_active_id(brain_root: Path) -> Tuple[Optional[str], List[str]]:
    """Czyta wybór kursu z Kursy/Aktywny.md; zwraca id albo None i ostrzeżenia."""
    path = brain.kursy_dir(brain_root) / AKTYWNY_NAME
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None, []
    except (OSError, UnicodeDecodeError) as exc:
        return None, [f"Nie mogę odczytać pliku {path}: {exc}"]
    meta, _ = _split_frontmatter(text)
    if not meta:
        return None, [f"Plik {path} nie ma poprawnego frontmattera z polem aktywny."]
    raw = meta.get("aktywny", "").strip()
    if not raw:
        return None, [f"Plik {path} nie ma pola aktywny; traktuję jak brak kursu."]
    if raw.lower() in OFF_VALUES:
        return None, []
    return raw, []


def active_course(brain_root: Path,
                  available: Optional[Sequence[Course]] = None
                  ) -> Tuple[Optional[Course], List[str]]:
    """Zwraca aktywny kurs i ostrzeżenia; nieznane id to ostrzeżenie, nie błąd."""
    if available is None:
        courses_list, warnings = discover_courses(brain_root)
    else:
        courses_list, warnings = list(available), []
    active_id, active_warnings = read_active_id(brain_root)
    warnings = list(warnings) + list(active_warnings)
    if active_id is None:
        return None, warnings
    for course in courses_list:
        if course.id.lower() == active_id.lower():
            return course, warnings
    warnings.append(
        f"Aktywny kurs {active_id!r} nie istnieje w katalogu "
        f"{brain.kursy_dir(brain_root)}; wybierz kurs komendą mentor kurs."
    )
    return None, warnings


def set_active(brain_root: Path, course: Optional[Course]) -> None:
    """Zapisuje wybór kursu w Kursy/Aktywny.md (błąd OSError leci do wołającego)."""
    path = brain.kursy_dir(brain_root) / AKTYWNY_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    active_value = course.id if course is not None else "brak"
    content = (
        "---\n"
        "type: reference\n"
        "source: linux-mentor\n"
        f"aktywny: {active_value}\n"
        "---\n"
        "# Aktywny kurs\n\n"
        "Wybór kursu zapisuje `mentor kurs`.\n"
    )
    path.write_text(content, encoding="utf-8")


def match_course(query: str, courses_list: Sequence[Course]) -> Match:
    """Dopasowuje nazwę kursu: id, alias, tytuł, numer listy, potem fragment."""
    normalized = query.strip().lower()
    if not normalized:
        return Match(None, ())
    for course in courses_list:
        if course.id.lower() == normalized:
            return Match(course, ())
    for course in courses_list:
        if any(alias.lower() == normalized for alias in course.aliases):
            return Match(course, ())
    for course in courses_list:
        if course.title.lower() == normalized:
            return Match(course, ())
    if normalized.isdigit():
        index = int(normalized)
        if 1 <= index <= len(courses_list):
            return Match(courses_list[index - 1], ())
        return Match(None, ())
    matches = [
        course for course in courses_list
        if normalized in course.id.lower()
        or normalized in course.title.lower()
        or any(normalized in alias.lower() for alias in course.aliases)
    ]
    if len(matches) == 1:
        return Match(matches[0], ())
    if len(matches) > 1:
        return Match(None, tuple(matches))
    return Match(None, ())


def _unique_lesson_ids(course: Course) -> List[str]:
    seen = set()
    lesson_ids = []
    for row in course.rows:
        if row.lesson_id not in seen:
            seen.add(row.lesson_id)
            lesson_ids.append(row.lesson_id)
    return lesson_ids


def course_progress(course: Course, progress: brain.Progress) -> Tuple[int, int]:
    """Liczy ukończone i wszystkie unikalne lekcje kursu na podstawie postępów."""
    lesson_ids = _unique_lesson_ids(course)
    statuses = brain.statuses(progress)
    done = sum(1 for lesson_id in lesson_ids
               if statuses.get(lesson_id) == "zrobione")
    return done, len(lesson_ids)


def mapping_lines(course: Course, lesson_id: Optional[str]) -> List[str]:
    """Renderuje wiersze mapowania kursu dla jednej lekcji."""
    if lesson_id is None:
        return []
    lines = []
    for row in course.rows:
        if row.lesson_id != lesson_id:
            continue
        lab = row.lab.strip()
        line = f"- {row.section} {row.topic}"
        if lab and lab not in ("—", "-"):
            line += f" — lab: {lab}"
        lines.append(line)
    return lines


def _lesson_context_lines(course: Course, lesson_id: Optional[str]) -> List[str]:
    if lesson_id is None:
        return ["Bieżąca lekcja: brak (nie znalazłem poprawnej linii Następna lekcja)."]
    lines = [f"Bieżąca lekcja {lesson_id}:"]
    mapped = mapping_lines(course, lesson_id)
    if mapped:
        lines.extend(mapped)
    else:
        lines.append("- brak mapowania w tym kursie.")
    return lines


def context_block(course: Course, lesson_id: Optional[str]) -> str:
    """Buduje sekcję [KURS: ...] dla nauczyciela."""
    lines = [f"[KURS: {course.title}]", f"Plik kursu: {course.path}"]
    lines.extend(_lesson_context_lines(course, lesson_id))
    return "\n".join(lines)


def stan_lines(course: Course, lesson_id: Optional[str],
               progress: brain.Progress) -> List[str]:
    """Buduje linie sekcji kursu dla `mentor stan`."""
    done, total = course_progress(course, progress)
    lines = [f"Kurs: {course.title} — ukończone lekcje kursu: {done}/{total}"]
    lines.extend(_lesson_context_lines(course, lesson_id))
    return lines


def lesson_id_from_next(next_lesson: Optional[str]) -> Optional[str]:
    """Wyciąga id lekcji z linii Następna lekcja, jeśli należy do planu."""
    if not next_lesson:
        return None
    parts = next_lesson.split()
    if not parts:
        return None
    lesson_id = parts[0]
    if lesson_id in {lesson.id for lesson in plan.lessons()}:
        return lesson_id
    return None
