"""Pętla rozmowy z nauczycielem i uruchamianie komend ucznia."""
import json
import os
import signal
import subprocess
from datetime import date
from pathlib import Path
from typing import Callable, List, NamedTuple, Optional

from . import brain, system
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
    script = command + "\n" + "printf '\\n" + PWD_MARKER + "%s\\n' \"$PWD\"\n"
    new_cwd = cwd
    try:
        run = subprocess.run([shell, "-c", script], cwd=cwd, capture_output=True, text=True,
                             stdin=subprocess.DEVNULL, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return ShellResult(TIMEOUT_NOTE, cwd, None)
    output = run.stdout
    code = run.returncode
    if run.stderr:
        output += ("" if output.endswith("\n") or not output else "\n") + run.stderr
    kept: List[str] = []
    for line in output.splitlines():
        if line.startswith(PWD_MARKER):
            path = Path(line[len(PWD_MARKER):])
            if path.is_dir():
                new_cwd = path
        else:
            kept.append(line)
    text = _truncate("\n".join(kept))
    return ShellResult(text, new_cwd, code)


def opening_message(mode: str, progress: brain.Progress, sysinfo: dict, machine: str,
                    brain_root: Path, question: Optional[str] = None) -> str:
    lines = [
        f"[TRYB: {mode}]",
        f"[SYSTEM: {sysinfo['nazwa']} (dystrybucja {sysinfo['dystrybucja']}, "
        f"rodzina {sysinfo['rodzina']}); powłoka: {sysinfo['powloka']}; maszyna: {machine}]",
        "[PLIKI W BRAINIE]",
        f"- Stan nauki: {brain.progress_path(brain_root)}",
        f"- Strona projektu: {brain.page_path(brain_root)}",
        f"- Ściągi: {brain_root / brain.CHEATS_REL}/",
        "[STAN NAUKI]",
    ]
    if progress.ok:
        lines += [progress.table, f"{brain.NEXT_PREFIX}{progress.next_lesson}"]
    else:
        lines.append(UNREADABLE_NOTE)
    if question is not None:
        lines += ["[PYTANIE]", question]
    lines += ["", "Rozpocznij."]
    return "\n".join(lines)


def closing_message() -> str:
    return ("Koniec sesji. Zapisz teraz w Brainie: zaktualizuj tabelę i linię Następna lekcja "
            "w pliku stanu, dopisz wpis do dziennika prac na stronie projektu i zapisz ściągę "
            "z dzisiejszej lekcji. Potem napisz jednym zdaniem, co zapisałeś.")


def resume_message() -> str:
    return ("Wróciłem do przerwanej rozmowy. Przypomnij w jednym zdaniu, na czym stanęliśmy, "
            "i kontynuuj.")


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
    """Tworzy pliki projektu i folder ćwiczeń; zwraca treść pliku stanu przed sesją."""
    for warning in brain.ensure_project(cfg.brain_path, date.today().isoformat()):
        output_fn(f"UWAGA: {warning}")
    cfg.exercise_dir.mkdir(parents=True, exist_ok=True)
    try:
        return brain.progress_path(cfg.brain_path).read_text(encoding="utf-8")
    except OSError:
        return None


def _check_saved(cfg: Config, before: Optional[str], output_fn: Callable[[str], None]) -> None:
    try:
        after = brain.progress_path(cfg.brain_path).read_text(encoding="utf-8")
    except OSError:
        after = None
    if after == before:
        output_fn(SAVE_WARNING + str(brain.progress_path(cfg.brain_path)))


def _exchange(client, message: str, session_id: Optional[str], output_fn: Callable[[str], None],
              mode: str) -> str:
    reply = client.ask(message, session_id)
    output_fn(reply.text + "\n")
    session_id = session_id or reply.session_id or ""
    save_last_session(session_id, mode)
    return session_id


def run_tutoring(cfg: Config, client, session_id: Optional[str] = None,
                 input_fn: Callable[[], str] = input, output_fn: Callable[[str], None] = print) -> int:
    try:
        before = _prepare(cfg, output_fn)
        sysinfo = system.detect_system()
        shell = os.environ.get("SHELL") or "/bin/sh"
        cwd = cfg.exercise_dir
        if session_id:
            pending = resume_message()
        else:
            pending = opening_message(MODE_TUTORING, brain.read_progress(cfg.brain_path), sysinfo,
                                      cfg.machine, cfg.brain_path)
        while True:
            session_id = _exchange(client, pending, session_id, output_fn, MODE_TUTORING)
            closing = False
            while not closing:
                try:
                    line = input_fn()
                except EOFError:
                    line = "koniec"
                    output_fn("")
                line = line.strip()
                if not line:
                    continue
                if line == "koniec":
                    pending = closing_message()
                    closing = True
                elif line.startswith("!"):
                    command = line[1:].strip()
                    if not command:
                        continue
                    result = run_shell_step(command, cwd, shell)
                    cwd = result.cwd
                    output_fn(result.text if result.text.strip() else "(brak wyjścia)")
                    pending = (f"Wynik komendy (kod wyjścia {result.exit_code}):\n"
                               f"$ {command}\n{result.text}")
                    break
                else:
                    pending = line
                    break
            if closing:
                _exchange(client, pending, session_id, output_fn, MODE_TUTORING)
                _check_saved(cfg, before, output_fn)
                return 0
    except OpenCodeError as exc:
        output_fn(f"Błąd: {exc}")
        return 1


def run_advisor(cfg: Config, client, question: str,
                output_fn: Callable[[str], None] = print) -> int:
    quick = QUICK_WORD in question.lower()
    mode = MODE_QUICK if quick else MODE_ADVISOR
    try:
        before = _prepare(cfg, output_fn)
        message = opening_message(mode, brain.read_progress(cfg.brain_path), system.detect_system(),
                                  cfg.machine, cfg.brain_path, question=question)
        _exchange(client, message, None, output_fn, mode)
        if not quick:
            _check_saved(cfg, before, output_fn)
        return 0
    except OpenCodeError as exc:
        output_fn(f"Błąd: {exc}")
        return 1
