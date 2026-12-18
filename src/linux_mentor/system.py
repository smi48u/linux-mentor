"""Rozpoznanie systemu, na którym działa program."""
import os
from pathlib import Path
from typing import Dict, Optional

OS_RELEASE = Path("/etc/os-release")


def _parse(text: str) -> Dict[str, str]:
    values: Dict[str, str] = {}
    for line in text.splitlines():
        if "=" not in line or line.startswith("#"):
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"')
    return values


def detect_system(os_release: Optional[str] = None, shell: Optional[str] = None) -> Dict[str, str]:
    if os_release is None:
        try:
            os_release = OS_RELEASE.read_text(encoding="utf-8")
        except OSError:
            os_release = ""
    data = _parse(os_release)
    ident = data.get("ID", "")
    like = data.get("ID_LIKE", "").split()
    if "arch" in ident or "arch" in like:
        family = "arch"
    elif ident == "ubuntu":
        family = "ubuntu"
    elif ident == "debian" or "debian" in like:
        family = "debian"
    else:
        family = "inna"
    shell_path = shell if shell is not None else os.environ.get("SHELL", "")
    shell_name = os.path.basename(shell_path) if shell_path else "sh"
    return {
        "dystrybucja": ident or "nieznana",
        "rodzina": family,
        "nazwa": data.get("PRETTY_NAME", ident or "nieznany system"),
        "powloka": shell_name,
    }
