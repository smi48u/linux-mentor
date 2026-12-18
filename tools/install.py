#!/usr/bin/env python3
"""Instalator programu mentor.

Użycie: ./install.sh [--brain <ścieżka>] [--machine komputer|serwer]
"""
import json
import os
import shutil
import stat
import sys
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from linux_mentor import agentdef, config, plan  # noqa: E402

MIN_PYTHON = (3, 9)
PYTHON_VERSION = sys.version_info[:2]

USAGE = """Instalator programu mentor

Użycie: ./install.sh [--brain <ścieżka>] [--machine komputer|serwer]

Opcje:
  --brain <ścieżka>          katalog Braina (zawiera Start.md); bez opcji instalator
                             sprawdza MENTOR_BRAIN i ~/Documents/Brain, potem pyta
  --machine komputer|serwer  typ maszyny (serwer dostaje tylko nieszkodliwe zadania);
                             bez opcji instalator pyta
  -h, --help                 ta pomoc
"""


class InstallError(Exception):
    """Błąd instalacji z komunikatem dla użytkownika."""


def _existing_string(data: Mapping, key: str) -> Optional[str]:
    value = data.get(key)
    return value if isinstance(value, str) and value else None


def install(repo_root: Path, brain_path: Path, machine: str, home: Path,
            config_home: Path) -> List[str]:
    """Instaluje program, launcher, agenta i konfigurację. Zwraca ostrzeżenia."""
    repo_root = Path(repo_root)
    brain_path = Path(brain_path).expanduser()
    home = Path(home)
    config_home = Path(config_home)
    if machine not in config.MACHINES:
        raise InstallError(
            f"Nieznany typ maszyny: {machine!r} (dozwolone: {', '.join(config.MACHINES)})")
    if not (brain_path / "Start.md").is_file():
        raise InstallError(
            f"Katalog Braina {brain_path} nie zawiera pliku Start.md. "
            "Podaj ścieżkę katalogu Braina (tego z plikiem Start.md).")

    warnings: List[str] = []

    # 1. Pakiet programu.
    lib_dir = home / ".local" / "lib" / "linux-mentor"
    package_target = lib_dir / "linux_mentor"
    if package_target.exists():
        shutil.rmtree(package_target)
    lib_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        repo_root / "src" / "linux_mentor", package_target,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

    # 2. Launcher mentor.
    bin_dir = home / ".local" / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    launcher = bin_dir / "mentor"
    shutil.copyfile(repo_root / "bin" / "mentor", launcher)
    launcher.chmod(launcher.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    # 3. Konfiguracja: zachowaj model, agenta i folder ćwiczeń ze starej konfiguracji.
    config_file = config_home / "linux-mentor" / "config.json"
    old: Dict = {}
    try:
        loaded = json.loads(config_file.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            old = loaded
    except (OSError, ValueError):
        old = {}
    model = _existing_string(old, "model") or config.DEFAULT_MODEL
    agent_name = _existing_string(old, "agent") or config.DEFAULT_AGENT
    exercise_dir = Path(_existing_string(old, "exercise_dir") or (home / "linux-cwiczenia"))
    cfg = config.Config(
        brain_path=brain_path,
        exercise_dir=exercise_dir,
        model=model,
        agent=agent_name,
        machine=machine,
    )
    config.save(cfg, config_file)
    try:
        config_file.chmod(0o600)
    except OSError:
        pass

    # 4. Definicja agenta OpenCode.
    template = (repo_root / "agent" / "linux-mentor.md").read_text(encoding="utf-8")
    instructions = (repo_root / "nauczyciel" / "nauczyciel.md").read_text(encoding="utf-8")
    rendered = agentdef.render_agent(
        template, instructions, plan.render_plan_markdown(),
        str(brain_path), str(exercise_dir), model)
    agent_file = config_home / "opencode" / "agents" / f"{agent_name}.md"
    agent_file.parent.mkdir(parents=True, exist_ok=True)
    agent_file.write_text(rendered, encoding="utf-8")

    return warnings


def _notify_opencode_missing() -> None:
    print(
        "Błąd: brakuje programu `opencode` w PATH. Zainstaluj OpenCode "
        "(https://opencode.ai), zaloguj się poleceniem `opencode auth login` "
        "i uruchom instalator ponownie.",
        file=sys.stderr)


def main(argv: Optional[Sequence[str]] = None,
         input_fn: Callable[[str], str] = input,
         env: Optional[Mapping[str, str]] = None,
         home: Optional[Path] = None,
         config_home: Optional[Path] = None,
         which: Optional[Callable[[str], Optional[str]]] = None,
         repo_root: Optional[Path] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    environment = os.environ if env is None else env
    home_dir = Path.home() if home is None else Path(home)
    if config_home is None:
        xdg = environment.get("XDG_CONFIG_HOME")
        config_dir = Path(xdg) if xdg else home_dir / ".config"
    else:
        config_dir = Path(config_home)
    find_program = shutil.which if which is None else which
    root = Path(repo_root) if repo_root is not None else REPO_ROOT

    brain_arg: Optional[str] = None
    machine: Optional[str] = None
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in ("-h", "--help"):
            print(USAGE)
            return 0
        if arg == "--brain":
            if index + 1 >= len(args):
                print("Błąd: --brain wymaga ścieżki katalogu Braina.", file=sys.stderr)
                return 2
            brain_arg = args[index + 1]
            index += 2
            continue
        if arg.startswith("--brain="):
            brain_arg = arg.split("=", 1)[1]
            index += 1
            continue
        if arg == "--machine":
            if index + 1 >= len(args):
                print("Błąd: --machine wymaga wartości komputer albo serwer.", file=sys.stderr)
                return 2
            machine = args[index + 1]
            index += 2
            continue
        if arg.startswith("--machine="):
            machine = arg.split("=", 1)[1]
            index += 1
            continue
        print(f"Błąd: nieznany argument {arg!r}.\n\n{USAGE}", file=sys.stderr)
        return 2

    if PYTHON_VERSION < MIN_PYTHON:
        print(
            f"Błąd: program mentor wymaga Pythona 3.9 lub nowszego "
            f"(masz {PYTHON_VERSION[0]}.{PYTHON_VERSION[1]}).",
            file=sys.stderr)
        return 1
    if find_program("opencode") is None:
        _notify_opencode_missing()
        return 1
    if machine is not None and machine not in config.MACHINES:
        print(
            f"Błąd: nieznany typ maszyny {machine!r} (dozwolone: {', '.join(config.MACHINES)}).",
            file=sys.stderr)
        return 2

    # Ustalenie ścieżki Braina.
    brain: Optional[Path] = None
    if brain_arg is not None:
        candidate = Path(brain_arg).expanduser()
        if not (candidate / "Start.md").is_file():
            print(
                f"Błąd: katalog {candidate} nie zawiera pliku Start.md. "
                "Podaj ścieżkę katalogu Braina (tego z plikiem Start.md).",
                file=sys.stderr)
            return 1
        brain = candidate
    else:
        candidates: List[Path] = []
        mentor_brain = environment.get("MENTOR_BRAIN")
        if mentor_brain:
            candidates.append(Path(mentor_brain).expanduser())
        candidates.append(home_dir / "Documents" / "Brain")
        for candidate in candidates:
            if (candidate / "Start.md").is_file():
                brain = candidate
                break
        while brain is None:
            try:
                answer = input_fn(
                    "Podaj ścieżkę do katalogu Braina (ma zawierać plik Start.md): ").strip()
            except EOFError:
                print("Błąd: nie podano katalogu Braina.", file=sys.stderr)
                return 1
            if not answer:
                print("Nie podano ścieżki. Podaj katalog Braina (z plikiem Start.md).")
                continue
            candidate = Path(answer).expanduser()
            if (candidate / "Start.md").is_file():
                brain = candidate
            else:
                print(f"Katalog {candidate} nie zawiera Start.md. Spróbuj ponownie.")

    # Ustalenie typu maszyny (człowiek decyduje; nie zgadujemy).
    while machine is None:
        try:
            answer = input_fn("Czy ta maszyna to komputer, czy serwer? [komputer/serwer]: ")
        except EOFError:
            print("Błąd: nie wybrano typu maszyny (komputer albo serwer).", file=sys.stderr)
            return 1
        answer = answer.strip().lower()
        if answer in config.MACHINES:
            machine = answer
        else:
            print("Wpisz komputer albo serwer.")

    try:
        warnings = install(root, brain, machine, home_dir, config_dir)
    except (InstallError, OSError, ValueError) as exc:
        print(f"Błąd instalacji: {exc}", file=sys.stderr)
        return 1
    for warning in warnings:
        print(f"UWAGA: {warning}")
    try:
        saved = json.loads(
            (config_dir / "linux-mentor" / "config.json").read_text(encoding="utf-8"))
        agent_name = saved.get("agent") if isinstance(saved, dict) else None
    except (OSError, ValueError):
        agent_name = None
    agent_file = (config_dir / "opencode" / "agents" /
                  f"{agent_name or config.DEFAULT_AGENT}.md")
    print(f"Zainstalowano mentor.\n"
          f"- program: {home_dir / '.local' / 'bin' / 'mentor'}\n"
          f"- agent: {agent_file}\n"
          f"- konfiguracja: {config_dir / 'linux-mentor' / 'config.json'}\n"
          f"- maszyna: {machine}, Brain: {brain}\n"
          f"Upewnij się, że {home_dir / '.local' / 'bin'} jest w PATH, i uruchom: mentor")
    return 0


if __name__ == "__main__":
    sys.exit(main())
