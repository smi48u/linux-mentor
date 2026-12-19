"""Pętla rozmowy z nauczycielem i uruchamianie komend ucznia."""
import json
import os
import re
import secrets
import shutil
import subprocess
from datetime import date
from pathlib import Path
from typing import Callable, List, NamedTuple, Optional

from . import brain, courses, render, system, ui
from .config import Config, state_dir
from .opencode_client import OpenCodeClient, OpenCodeError, Reply

MAX_LINES = 200
MAX_CHARS = 20000
SHELL_TIMEOUT = 60
TRUNCATED_LINES = "(obcięto wcześniejsze wyjście)"
TRUNCATED_CHARS = "(obcięto wcześniejsze wyjście)\n"
TIMEOUT_NOTE = "(przekroczono limit czasu; komenda została przerwana)"
PWD_MARKER = "__MENTOR_PWD__="

MODE_TUTORING = "korepetycje"
MODE_ADVISOR = "doradca"
MODE_QUICK = "doradca-szybko"
QUICK_WORD = "szybko"
QUICK_RE = re.compile(r"(?<!\w)szybko(?!\w)", re.IGNORECASE)
UNREADABLE_NOTE = ("Stan nauki jest nieczytelny: zacznij od pierwszej lekcji planu "
                   "i nie zmieniaj pliku stanu.")
SAVE_WARNING = "UWAGA: postępy nie zostały zapisane. Sprawdź plik: "


class ShellResult(NamedTuple):
    text: str
    cwd: Path
    exit_code: Optional[int]


def _truncate(text: str) -> str:
    lines = text.split("\n")
    if text.endswith("\n"):
        lines = lines[:-1]
    if len(lines) > MAX_LINES:
        text = "\n".join([TRUNCATED_LINES] + lines[-MAX_LINES:])
    else:
        text = "\n".join(lines)
    if len(text) > MAX_CHARS:
        text = TRUNCATED_CHARS.rstrip("\n") + "\n" + text[-MAX_CHARS:]
    return text


def run_shell_step(command: str, cwd: Path, shell: str,
                   timeout: int = SHELL_TIMEOUT) -> ShellResult:
    """Uruchamia komendę ucznia i zwraca jej wyjście oraz nowy katalog roboczy."""
    marker = PWD_MARKER + secrets.token_hex(8) + "="
    script = command + "\n" + "printf '\\n" + marker + "%s\\n' \"$PWD\"\n"
    new_cwd = cwd
    try:
        run = subprocess.run([shell, "-c", script], cwd=cwd, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True,
                             stdin=subprocess.DEVNULL, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return ShellResult(TIMEOUT_NOTE, cwd, None)
    except OSError as exc:
        return ShellResult(f"(nie udało się uruchomić komendy: {exc})", cwd, None)
    output = run.stdout
    code = run.returncode
    kept: List[str] = []
    for line in output.splitlines():
        if line.startswith(marker):
            path = Path(line[len(marker):])
            if path.is_dir():
                new_cwd = path
        else:
            kept.append(line)
    text = _truncate("\n".join(kept))
    return ShellResult(text, new_cwd, code)


def opening_message(mode: str, progress: brain.Progress, sysinfo: dict, machine: str,
                    brain_root: Path, question: Optional[str] = None,
                    exercise_dir: Optional[Path] = None,
                    course: Optional[courses.Course] = None,
                    lesson_id: Optional[str] = None) -> str:
    lines = [
        f"[TRYB: {mode}]",
        f"[SYSTEM: {sysinfo['nazwa']} (dystrybucja {sysinfo['dystrybucja']}, "
        f"rodzina {sysinfo['rodzina']}); powłoka: {sysinfo['powloka']}; maszyna: {machine}]",
        "[PLIKI W BRAINIE]",
        f"- Stan nauki: {brain.progress_path(brain_root)}",
        f"- Strona projektu: {brain.page_path(brain_root)}",
        f"- Ściągi: {brain_root / brain.CHEATS_REL}/",
    ]
    if exercise_dir is not None:
        lines.append(f"- Folder ćwiczeń: {exercise_dir}")
    lines += [
        "[STAN NAUKI]",
    ]
    if progress.ok:
        lines += [progress.table, f"{brain.NEXT_PREFIX}{progress.next_lesson}"]
    else:
        lines.append(UNREADABLE_NOTE)
    if course is not None:
        lines.append(courses.context_block(course, lesson_id))
    if question is not None:
        lines += ["[PYTANIE]", question]
    lines += ["", "Rozpocznij."]
    return "\n".join(lines)


def closing_message() -> str:
    return ("Koniec sesji. Zapisz teraz w Brainie: zaktualizuj tabelę i linię Następna lekcja "
            "w pliku stanu, dopisz wpis do dziennika prac na stronie projektu i zapisz ściągę "
            "z dzisiejszej lekcji. Potem napisz jednym zdaniem, co zapisałeś.")


def resume_message(mode: str = MODE_TUTORING,
                   course: Optional[courses.Course] = None,
                   lesson_id: Optional[str] = None) -> str:
    message = (f"[TRYB: {mode}]\n"
               "Wróciłem do przerwanej rozmowy. Przypomnij w jednym zdaniu, na czym stanęliśmy, "
               "i kontynuuj.")
    if course is not None:
        message += "\n" + courses.context_block(course, lesson_id)
    return message


def save_last_session(session_id: str, mode: str) -> None:
    if not session_id:
        return
    path = state_dir() / "last_session.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"id": session_id, "mode": mode}), encoding="utf-8")


def load_last_session() -> Optional[dict]:
    path = state_dir() / "last_session.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("id") else None


def _prepare(cfg: Config, output_fn: Callable[[str], None]) -> Optional[str]:
    """Tworzy pliki projektu i folder ćwiczeń, robi kopię; zwraca stan przed sesją."""
    try:
        warnings = brain.ensure_project(cfg.brain_path, date.today().isoformat())
    except OSError as exc:
        warnings = [f"Nie mogę przygotować plików projektu w {cfg.brain_path}: {exc}"]
    for warning in warnings:
        output_fn(ui.paint(f"UWAGA: {warning}", "warning"))
    try:
        course_warnings = courses.ensure_courses(cfg.brain_path)
    except OSError as exc:
        course_warnings = [f"Nie mogę przygotować map kursów w {cfg.brain_path}: {exc}"]
    for warning in course_warnings:
        output_fn(ui.paint(f"UWAGA: {warning}", "warning"))
    try:
        brain.backup_project(cfg.brain_path)
    except OSError as exc:
        output_fn(ui.paint(f"UWAGA: nie udało się zrobić kopii plików projektu: {exc}",
                           "warning"))
    try:
        cfg.exercise_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        output_fn(ui.paint(f"UWAGA: nie mogę utworzyć folderu ćwiczeń {cfg.exercise_dir}: {exc}",
                           "warning"))
    try:
        return brain.progress_path(cfg.brain_path).read_text(encoding="utf-8")
    except OSError:
        return None


def _active_course(cfg: Config,
                   output_fn: Callable[[str], None]) -> Optional[courses.Course]:
    try:
        course, warnings = courses.active_course(cfg.brain_path)
    except OSError as exc:
        output_fn(ui.paint(f"UWAGA: nie mogę odczytać aktywnego kursu: {exc}", "warning"))
        return None
    for warning in warnings:
        output_fn(ui.paint(f"UWAGA: {warning}", "warning"))
    return course


def _check_saved(cfg: Config, before: Optional[str], output_fn: Callable[[str], None]) -> None:
    try:
        after = brain.progress_path(cfg.brain_path).read_text(encoding="utf-8")
    except OSError:
        after = None
    if after == before:
        output_fn(ui.paint(SAVE_WARNING + str(brain.progress_path(cfg.brain_path)), "warning"))


def _rule_width() -> int:
    return max(20, min(shutil.get_terminal_size((80, 24)).columns, 80))


def _exchange(client, message: str, session_id: Optional[str], output_fn: Callable[[str], None],
              mode: str) -> str:
    reply = client.ask(message, session_id)
    colored = ui.color_enabled()
    if colored:
        output_fn("")
        output_fn(ui.paint("─" * _rule_width(), "dim"))
        output_fn(ui.paint("Mentor ›", "mentor"))
    output_fn(render.format_teacher(reply.text, force=colored) + "\n")
    session_id = session_id or reply.session_id or ""
    save_last_session(session_id, mode)
    return session_id


def _read_line(input_fn: Callable[[], str]) -> str:
    """Czyta linię od ucznia; na terminalu pokazuje kolorowy znak zachęty."""
    if input_fn is input and ui.color_enabled():
        return input(ui.paint("Ty › ", "prompt"))
    return input_fn()


def run_tutoring(cfg: Config, client, session_id: Optional[str] = None,
                 mode: str = MODE_TUTORING,
                 input_fn: Callable[[], str] = input, output_fn: Callable[[str], None] = print) -> int:
    try:
        before = _prepare(cfg, output_fn)
        course = _active_course(cfg, output_fn)
        sysinfo = system.detect_system()
        shell = os.environ.get("SHELL") or "/bin/sh"
        cwd = cfg.exercise_dir
        progress = brain.read_progress(cfg.brain_path)
        lesson_id = (courses.lesson_id_from_next(progress.next_lesson)
                     if progress.ok else None)
        if session_id:
            pending = resume_message(mode, course, lesson_id)
        else:
            mode = MODE_TUTORING
            pending = opening_message(MODE_TUTORING, progress, sysinfo,
                                      cfg.machine, cfg.brain_path,
                                      exercise_dir=cfg.exercise_dir,
                                      course=course, lesson_id=lesson_id)
        while True:
            session_id = _exchange(client, pending, session_id, output_fn, mode)
            closing = False
            while not closing:
                try:
                    line = _read_line(input_fn)
                except EOFError:
                    line = "koniec"
                    output_fn("")
                line = line.strip()
                if not line:
                    continue
                if line == "koniec":
                    pending = closing_message() if mode == MODE_TUTORING else ""
                    closing = True
                elif line.startswith("!"):
                    command = line[1:].strip()
                    if not command:
                        continue
                    result = run_shell_step(command, cwd, shell)
                    cwd = result.cwd
                    if ui.color_enabled():
                        output_fn(ui.paint(f"↳ wynik: {command}", "dim"))
                    output_fn(ui.paint(result.text if result.text.strip() else "(brak wyjścia)",
                                       "shell"))
                    status = (f"kod wyjścia {result.exit_code}" if result.exit_code is not None
                              else "komenda przerwana")
                    pending = f"Wynik komendy ({status}):\n$ {command}\n{result.text}"
                    break
                else:
                    pending = line
                    break
            if closing:
                if mode == MODE_TUTORING:
                    _exchange(client, pending, session_id, output_fn, MODE_TUTORING)
                    _check_saved(cfg, before, output_fn)
                return 0
    except OpenCodeError as exc:
        output_fn(ui.paint(f"Błąd: {exc}", "warning"))
        return 1


def run_advisor(cfg: Config, client, question: str,
                output_fn: Callable[[str], None] = print) -> int:
    quick = QUICK_RE.search(question) is not None
    mode = MODE_QUICK if quick else MODE_ADVISOR
    try:
        before = _prepare(cfg, output_fn)
        message = opening_message(mode, brain.read_progress(cfg.brain_path), system.detect_system(),
                                  cfg.machine, cfg.brain_path, question=question,
                                  exercise_dir=cfg.exercise_dir)
        _exchange(client, message, None, output_fn, mode)
        if not quick:
            _check_saved(cfg, before, output_fn)
        return 0
    except OpenCodeError as exc:
        output_fn(ui.paint(f"Błąd: {exc}", "warning"))
        return 1
