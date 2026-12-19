"""Wejście programu `mentor`."""
import sys
from typing import List, Optional

from . import brain, courses, ui
from .config import Config, ConfigError, NotInstalledError, load
from .opencode_client import OpenCodeClient, OpenCodeError
from .runner import (MODE_TUTORING, UNREADABLE_NOTE, load_last_session, run_advisor,
                     run_tutoring)

USAGE = """mentor — korepetycje z Linuksa w terminalu

Użycie:
  mentor            zacznij nową lekcję
  mentor dalej      wróć do przerwanej rozmowy
  mentor stan       pokaż postępy i następną lekcję
  mentor kurs [nazwa|numer|zadne]
                    pokaż kursy, ustaw aktywny albo wyłącz
  mentor <pytanie>  zapytaj doradcę (odpowiedź i 1-2 ćwiczenia)

W trakcie lekcji:
  !<polecenie>      wykonaj polecenie w ~/linux-cwiczenia (np. !ls)
  koniec            zakończ lekcję i zapisz postępy w Brainie
"""


def _client(cfg: Config) -> OpenCodeClient:
    cfg.exercise_dir.mkdir(parents=True, exist_ok=True)
    return OpenCodeClient(workdir=cfg.exercise_dir, model=cfg.model, agent=cfg.agent)


def _print_warnings(warnings: List[str]) -> None:
    for warning in warnings:
        print(ui.paint(f"UWAGA: {warning}", "warning"))


def _stan(cfg: Config) -> int:
    path = brain.progress_path(cfg.brain_path)
    if not path.is_file():
        print(f"Nie ma jeszcze pliku postępów: {path}")
        print("Uruchom `mentor`, aby rozpocząć naukę.")
        return 0
    progress = brain.read_progress(cfg.brain_path)
    if not progress.ok:
        print(ui.paint(f"UWAGA: {UNREADABLE_NOTE}", "warning"))
        print(path)
        return 0
    print(progress.table)
    print(ui.paint(f"{brain.NEXT_PREFIX}{progress.next_lesson}", "info"))
    active, warnings = courses.active_course(cfg.brain_path)
    _print_warnings(warnings)
    if active is not None:
        lesson_id = courses.lesson_id_from_next(progress.next_lesson)
        lines = courses.stan_lines(active, lesson_id, progress)
        if lines:
            print(ui.paint(lines[0], "info"))
            for line in lines[1:]:
                print(line)
    return 0


def _kurs(cfg: Config, args: List[str]) -> int:
    _print_warnings(courses.ensure_courses(cfg.brain_path))
    available, find_warnings = courses.discover_courses(cfg.brain_path)
    _print_warnings(find_warnings)
    if args:
        query = " ".join(args).strip()
        if query.lower() in courses.OFF_VALUES:
            try:
                courses.set_active(cfg.brain_path, None)
            except OSError as exc:
                print(ui.paint(f"UWAGA: Nie udało się zapisać wyboru kursu: {exc}",
                               "warning"))
                return 1
            print("Wyłączono aktywny kurs.")
            return 0
        matched = courses.match_course(query, available)
        if matched.course is not None:
            try:
                courses.set_active(cfg.brain_path, matched.course)
            except OSError as exc:
                print(ui.paint(f"UWAGA: Nie udało się zapisać wyboru kursu: {exc}",
                               "warning"))
                return 1
            print(f"Ustawiono aktywny kurs: {matched.course.title}")
            return 0
        if matched.candidates:
            print(f'Nazwa "{query}" pasuje do kilku kursów:')
            for candidate in matched.candidates:
                number = available.index(candidate) + 1
                print(f"  {number}. {candidate.title} ({candidate.id})")
            print("Użyj numeru albo id.")
            return 1
        print(f"Nie znalazłem kursu: {query}")
        return 1

    active, active_warnings = courses.active_course(cfg.brain_path, available)
    progress = brain.read_progress(cfg.brain_path)
    _print_warnings(active_warnings)
    if not available:
        print("Brak dostępnych kursów.")
        print(f"Folder kursów: {brain.kursy_dir(cfg.brain_path)}")
        return 0
    print("Kursy:")
    for index, course in enumerate(available, 1):
        done, total = courses.course_progress(course, progress)
        marker = (" [aktywny]" if active is not None
                  and active.id.lower() == course.id.lower() else "")
        print(f"  {index}. {course.title} — lekcje: {done}/{total}{marker}")
    print("Ustaw: mentor kurs <nazwa|numer>")
    print("Wyłącz: mentor kurs zadne")
    return 0


def _interrupted() -> int:
    print()
    print(ui.paint("Przerwano.", "dim"))
    return 130


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] in ("-h", "--help"):
        print(USAGE)
        return 0
    if args and args[0].startswith("-"):
        print(USAGE, file=sys.stderr)
        return 2
    try:
        cfg = load()
    except (NotInstalledError, ConfigError) as exc:
        print(ui.paint(f"Błąd: {exc}", "warning", stream=sys.stderr), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return _interrupted()
    try:
        if args and args[0] == "kurs":
            return _kurs(cfg, args[1:])
        if not args:
            return run_tutoring(cfg, _client(cfg), session_id=None)
        if args == ["dalej"]:
            saved = load_last_session()
            session_id = saved["id"] if saved else None
            mode = saved.get("mode", MODE_TUTORING) if saved else MODE_TUTORING
            return run_tutoring(cfg, _client(cfg), session_id=session_id, mode=mode)
        if args == ["stan"]:
            return _stan(cfg)
        return run_advisor(cfg, _client(cfg), " ".join(args))
    except (OpenCodeError, OSError) as exc:
        print(ui.paint(f"Błąd: {exc}", "warning", stream=sys.stderr), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return _interrupted()


if __name__ == "__main__":
    sys.exit(main())
