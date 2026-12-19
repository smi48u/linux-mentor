"""Wejście programu `mentor`."""
import sys
from typing import List, Optional

from . import brain, ui
from .config import Config, ConfigError, NotInstalledError, load
from .opencode_client import OpenCodeClient, OpenCodeError
from .runner import (MODE_TUTORING, UNREADABLE_NOTE, load_last_session, run_advisor,
                     run_tutoring)

USAGE = """mentor — korepetycje z Linuksa w terminalu

Użycie:
  mentor            zacznij nową lekcję
  mentor dalej      wróć do przerwanej rozmowy
  mentor stan       pokaż postępy i następną lekcję
  mentor <pytanie>  zapytaj doradcę (odpowiedź i 1-2 ćwiczenia)

W trakcie lekcji:
  !<polecenie>      wykonaj polecenie w ~/linux-cwiczenia (np. !ls)
  koniec            zakończ lekcję i zapisz postępy w Brainie
"""


def _client(cfg: Config) -> OpenCodeClient:
    cfg.exercise_dir.mkdir(parents=True, exist_ok=True)
    return OpenCodeClient(workdir=cfg.exercise_dir, model=cfg.model, agent=cfg.agent)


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
    return 0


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
    try:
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


if __name__ == "__main__":
    sys.exit(main())
