"""Mapy kursów w Brainie: odczyt, odkrywanie i tworzenie z pakietu."""
import shutil
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple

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
    except OSError as exc:
        return None, [f"Nie mogę odczytać pliku kursu {path}: {exc}"]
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
        if destination.exists():
            continue
        try:
            shutil.copyfile(source, destination)
        except OSError as exc:
            warnings.append(f"Nie mogę skopiować mapy kursu {source.name} do {destination}: {exc}")
    return warnings
