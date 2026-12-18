"""Połączenie z modelem przez `opencode run`."""
import json
import subprocess
from pathlib import Path
from typing import List, NamedTuple, Optional

TITLE = "linux-mentor"


class OpenCodeError(Exception):
    """Wywołanie OpenCode nie powiodło się albo nie dało odpowiedzi tekstowej."""


class Reply(NamedTuple):
    text: str
    session_id: Optional[str]


class OpenCodeClient:
    def __init__(self, binary: str = "opencode", workdir: Path = Path("."), model: str = "",
                 agent: str = "", timeout: int = 300) -> None:
        self.binary = binary
        self.workdir = workdir
        self.model = model
        self.agent = agent
        self.timeout = timeout

    def ask(self, message: str, session_id: Optional[str] = None) -> Reply:
        command = [self.binary, "run", "--agent", self.agent, "--model", self.model,
                   "--format", "json", "--archived", "--title", TITLE]
        if session_id:
            command += ["--session", session_id]
        command.append(message)
        try:
            run = subprocess.run(command, cwd=self.workdir, capture_output=True, text=True,
                                 stdin=subprocess.DEVNULL, timeout=self.timeout, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise OpenCodeError(f"Nie udało się uruchomić OpenCode: {exc}. {self._hint()}") from exc
        texts: List[str] = []
        session: Optional[str] = None
        for line in run.stdout.splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                data = json.loads(line)
            except ValueError:
                continue
            session = session or data.get("sessionID") or None
            part = data.get("part") or {}
            if data.get("type") == "text" and isinstance(part.get("text"), str):
                texts.append(part["text"])
        if run.returncode != 0:
            detail = (run.stderr or run.stdout).strip()[-500:]
            raise OpenCodeError(
                f"OpenCode zwrócił błąd (kod {run.returncode}). {self._hint()} Szczegóły: {detail}")
        if not texts:
            detail = (run.stderr or run.stdout).strip()[-500:]
            raise OpenCodeError(f"OpenCode nie zwrócił odpowiedzi. {self._hint()} Szczegóły: {detail}")
        return Reply("".join(texts).strip(), session)

    @staticmethod
    def _hint() -> str:
        return ("Sprawdź, czy OpenCode jest zainstalowany i zalogowany na OpenCode Go "
                "(polecenie `opencode auth login`).")
