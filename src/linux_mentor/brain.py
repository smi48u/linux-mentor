"""Pliki projektu nauki w Brainie: strona projektu, stan nauki, ściągi, link w hubie."""
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Pattern

from . import plan
from .config import state_dir

PROJECT_NAME = "Nauka Linuksa"
PAGE_REL = Path("20 Projekty") / f"{PROJECT_NAME}.md"
PROGRESS_REL = Path("20 Projekty") / PROJECT_NAME / "Postępy.md"
KURSY_REL = Path("20 Projekty") / PROJECT_NAME / "Kursy"
CHEATS_REL = Path("10 Wiedza") / "Linux" / "Ściągi"
HUB_REL = Path("Huby") / "IT.md"
HUB_SECTION = "## 🐧 Linux"
HUB_LINK = f"- [[20 Projekty/{PROJECT_NAME}|🎓 {PROJECT_NAME} — korepetycje]]"
TABLE_HEADER = "| Moduł | Lekcja | Status | Data |"
NEXT_PREFIX = "Następna lekcja: "
STATUSES = ("do zrobienia", "w trakcie", "zrobione", "do powtórki")

ROW_RE: Pattern[str] = re.compile(
    r"^\| (\d+\. [^|]+?) \| (\d+\.\d+ [^|]+?) \| ([^|]+?) \| ([^|]*?) \|$"
)


class Progress(NamedTuple):
    ok: bool
    table: str
    next_lesson: Optional[str]


def progress_path(brain_root: Path) -> Path:
    return brain_root / PROGRESS_REL


def page_path(brain_root: Path) -> Path:
    return brain_root / PAGE_REL


def kursy_dir(brain_root: Path) -> Path:
    return brain_root / KURSY_REL


def statuses(progress: Progress) -> Dict[str, str]:
    """Mapuje id lekcji na status z czytelnej tabeli postępów."""
    if not progress.ok:
        return {}
    result: Dict[str, str] = {}
    for line in progress.table.split("\n"):
        match = ROW_RE.match(line.strip())
        if match:
            lesson_id = match.group(2).split()[0]
            result[lesson_id] = match.group(3).strip()
    return result


def _page_markdown(today: str) -> str:
    return f"""---
title: "{PROJECT_NAME}"
aliases: []
area: it
type: project
status: active
tags: [linux, nauka]
created: {today}
updated: {today}
source: linux-mentor
repo: https://github.com/smi48u/linux-mentor
---
# {PROJECT_NAME}

[[Start|🏠 Start]] · [[Huby/IT|💻 IT]] · [[20 Projekty/{PROJECT_NAME}/Postępy|Postępy]]

## Cel

Samodzielna praca w terminalu, sprawdzanie i naprawianie systemu oraz administracja serwerami, bez pomocy AI.

## Stan

Nauka prowadzona przez nauczyciela w terminalu (program `mentor`), korepetycje i doradca.

## Następne kroki

- Następna lekcja: patrz Następna lekcja w [[20 Projekty/{PROJECT_NAME}/Postępy|Postępy]].

## Notatki

- Ściągi z lekcji są w `10 Wiedza/Linux/Ściągi/`.

## Dziennik prac

## Powiązane

- [[Huby/IT]]
- [[10 Wiedza/Linux/Index]]
"""


def _row(lesson: plan.Lesson, status: str = "do zrobienia", date: str = "—") -> str:
    return f"| {lesson.module} | {lesson.id} {lesson.title} | {status} | {date} |"


def _progress_markdown(today: str) -> str:
    rows = "\n".join(_row(lesson) for lesson in plan.lessons())
    first = plan.lessons()[0]
    return f"""---
title: "{PROJECT_NAME} - Postępy"
aliases: []
area: it
type: reference
status: active
tags: [linux, nauka]
created: {today}
updated: {today}
project: {PROJECT_NAME}
source: linux-mentor
---
# Postępy — {PROJECT_NAME}

[[20 Projekty/{PROJECT_NAME}|Projekt]] · [[Huby/IT|Hub IT]]

## Stan

{NEXT_PREFIX}{first.id} {first.title}

{TABLE_HEADER}
|---|---|---|---|
{rows}
"""


def read_progress(brain_root: Path) -> Progress:
    path = progress_path(brain_root)
    try:
        lines = path.read_text(encoding="utf-8").split("\n")
    except OSError:
        return Progress(False, "", None)
    next_lesson = None
    rows: List[str] = []
    in_table = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith(NEXT_PREFIX):
            next_lesson = stripped[len(NEXT_PREFIX):].strip() or None
        if stripped == TABLE_HEADER:
            in_table = True
            rows.append(line)
        elif in_table and stripped.startswith("|"):
            if ROW_RE.match(stripped):
                rows.append(line)
        elif in_table and stripped:
            in_table = False
    ok = bool(rows) and next_lesson is not None and any(ROW_RE.match(r.strip()) for r in rows)
    return Progress(ok, "\n".join(rows), next_lesson)


def _backup(brain_root: Path, backup_dir: Path) -> Optional[Path]:
    sources = [path for path in (page_path(brain_root), progress_path(brain_root))
               if path.is_file()]
    course_dir = kursy_dir(brain_root)
    if not sources and not course_dir.is_dir():
        return None
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M%S-%f")
    target = backup_dir / stamp
    counter = 1
    while target.exists():
        counter += 1
        target = backup_dir / f"{stamp}-{counter}"
    target.mkdir(parents=True)
    for path in sources:
        shutil.copy2(path, target / path.name)
    if course_dir.is_dir():
        shutil.copytree(course_dir, target / "Kursy")
    return target


def backup_project(brain_root: Path, backup_dir: Optional[Path] = None) -> Optional[Path]:
    """Kopiuje stronę projektu, plik postępów i katalog Kursy do katalogu kopii (poza Brainem)."""
    backups = backup_dir if backup_dir is not None else state_dir() / "backups"
    return _backup(brain_root, backups)


def _add_hub_link(hub: Path) -> bool:
    """Wstawia link do projektu; zwraca True, gdy sekcja Linux istnieje."""
    text = hub.read_text(encoding="utf-8")
    if f"20 Projekty/{PROJECT_NAME}" in text:
        return True
    lines = text.split("\n")
    for index, line in enumerate(lines):
        if line.strip() == HUB_SECTION:
            insert = index + 1
            while insert < len(lines) and not lines[insert].strip():
                insert += 1
            lines.insert(insert, HUB_LINK)
            hub.write_text("\n".join(lines), encoding="utf-8")
            return True
    return False


def _append_missing(brain_root: Path, today: str, backup_dir: Path) -> bool:
    """Dopisuje lekcje z planu, których nie ma w tabeli; zwraca True, gdy coś dopisało."""
    path = progress_path(brain_root)
    text = path.read_text(encoding="utf-8")
    present = {ROW_RE.match(line.strip()).group(2).split()[0]
               for line in text.split("\n") if ROW_RE.match(line.strip())}
    missing = [lesson for lesson in plan.lessons() if lesson.id not in present]
    if not missing:
        return False
    _backup(brain_root, backup_dir)
    lines = text.split("\n")
    header = next(i for i, line in enumerate(lines) if line.strip() == TABLE_HEADER)
    last = header
    for index in range(header + 1, len(lines)):
        if lines[index].strip().startswith("|"):
            last = index
        else:
            break
    lines[last + 1:last + 1] = [_row(lesson) for lesson in missing]
    text = "\n".join(lines)
    text = re.sub(r"^updated: .*$", f"updated: {today}", text, count=1, flags=re.MULTILINE)
    path.write_text(text, encoding="utf-8")
    return True


def ensure_project(brain_root: Path, today: str, backup_dir: Optional[Path] = None) -> List[str]:
    """Tworzy pliki projektu, których nie ma, i dopisuje brakujące lekcje. Zwraca ostrzeżenia."""
    warnings: List[str] = []
    backups = backup_dir if backup_dir is not None else state_dir() / "backups"

    page = page_path(brain_root)
    if not page.is_file():
        try:
            page.parent.mkdir(parents=True, exist_ok=True)
            page.write_text(_page_markdown(today), encoding="utf-8")
        except OSError as exc:
            warnings.append(f"Nie mogę utworzyć strony projektu {page}: {exc}")

    progress = progress_path(brain_root)
    if not progress.is_file():
        try:
            progress.parent.mkdir(parents=True, exist_ok=True)
            progress.write_text(_progress_markdown(today), encoding="utf-8")
        except OSError as exc:
            warnings.append(f"Nie mogę utworzyć pliku postępów {progress}: {exc}")
    elif not read_progress(brain_root).ok:
        warnings.append(
            f"Nie mogę odczytać tabeli w {progress}. Nie zmieniam tego pliku; "
            "nauczyciel poprosi cię o ręczną poprawkę, jeśli zapis się nie powiedzie."
        )
    else:
        try:
            _append_missing(brain_root, today, backups)
        except OSError as exc:
            warnings.append(f"Nie mogę dopisać nowych lekcji do {progress}: {exc}")

    cheats = brain_root / CHEATS_REL
    if not cheats.is_dir():
        try:
            cheats.mkdir(parents=True, exist_ok=True)
            (cheats / ".gitkeep").write_text("", encoding="utf-8")
        except OSError as exc:
            warnings.append(f"Nie mogę utworzyć katalogu ściąg {cheats}: {exc}")

    hub = brain_root / HUB_REL
    if hub.is_file():
        try:
            added = _add_hub_link(hub)
        except OSError as exc:
            warnings.append(f"Nie mogę zmienić huba {hub}: {exc}")
            added = True
        if not added:
            warnings.append(
                f"Nie znalazłem sekcji Linux w {hub}. Dodaj ręcznie link: {HUB_LINK}"
            )
    return warnings
