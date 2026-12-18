"""Konfiguracja programu i katalogi stanu lokalnego."""
import json
import os
from pathlib import Path
from typing import Any, Dict, NamedTuple, Optional

DEFAULT_MODEL = "opencode-go/deepseek-v4.1-flash"
DEFAULT_AGENT = "linux-mentor"
MACHINES = ("komputer", "serwer")


class NotInstalledError(Exception):
    """Program nie został zainstalowany (brak pliku konfiguracji)."""


class ConfigError(Exception):
    """Plik konfiguracji istnieje, ale ma błędną zawartość."""


class Config(NamedTuple):
    brain_path: Path
    exercise_dir: Path
    model: str
    agent: str
    machine: str


def _xdg(name: str, fallback: str) -> Path:
    value = os.environ.get(name)
    return Path(value) if value else Path.home() / fallback


def config_path() -> Path:
    return _xdg("XDG_CONFIG_HOME", ".config") / "linux-mentor" / "config.json"


def state_dir() -> Path:
    return _xdg("XDG_STATE_HOME", ".local/state") / "linux-mentor"


def default_config(brain_path: Path, machine: str) -> Config:
    if machine not in MACHINES:
        raise ConfigError(f"Nieznany typ maszyny: {machine!r} (dozwolone: {', '.join(MACHINES)})")
    return Config(
        brain_path=brain_path,
        exercise_dir=Path.home() / "linux-cwiczenia",
        model=DEFAULT_MODEL,
        agent=DEFAULT_AGENT,
        machine=machine,
    )


def save(cfg: Config, path: Optional[Path] = None) -> None:
    path = path or config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data: Dict[str, Any] = {
        "brain_path": str(cfg.brain_path),
        "exercise_dir": str(cfg.exercise_dir),
        "model": cfg.model,
        "agent": cfg.agent,
        "machine": cfg.machine,
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load() -> Config:
    path = config_path()
    if not path.is_file():
        raise NotInstalledError(
            "Program mentor nie jest zainstalowany. Uruchom install.sh z katalogu linux-mentor."
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ConfigError(f"Nie można odczytać konfiguracji {path}: {exc}") from exc
    try:
        cfg = Config(
            brain_path=Path(data["brain_path"]),
            exercise_dir=Path(data["exercise_dir"]),
            model=data["model"],
            agent=data["agent"],
            machine=data["machine"],
        )
    except (KeyError, TypeError) as exc:
        raise ConfigError(f"Konfiguracja {path} jest niepełna: brak pola {exc}") from exc
    if cfg.machine not in MACHINES:
        raise ConfigError(
            f"Pole machine w {path} ma wartość {cfg.machine!r}; dozwolone: {', '.join(MACHINES)}"
        )
    if not cfg.brain_path.is_dir():
        raise ConfigError(f"Katalog Braina nie istnieje: {cfg.brain_path} (pole brain_path w {path})")
    return cfg
