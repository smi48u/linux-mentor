"""Kolory ANSI w terminalu. Wyłączane przez NO_COLOR i poza terminalem."""
import os
import re
import sys
from typing import Optional, Tuple

RESET = "\033[0m"
STYLES = {
    "teacher": "\033[36m",   # odpowiedź nauczyciela — cyjan
    "heading": "\033[1;35m", # nagłówki w odpowiedzi — pogrubiony magenta
    "code": "\033[1;33m",    # komendy inline — pogrubiony żółty
    "codeblock": "\033[32m", # bloki kodu — zielony
    "shell": "\033[90m",     # wynik komendy ucznia — przygaszony szary
    "warning": "\033[1;31m", # ostrzeżenia — pogrubiony czerwony
    "info": "\033[1;36m",    # informacje — pogrubiony cyjan
    "prompt": "\033[1;32m",  # znak zachęty — pogrubiony zielony
    "dim": "\033[2m",        # separatory i podpisy — przygaszony
}

_HEADING_RE = re.compile(r"^ {0,3}#{1,6}(?:\s+.*)?$")
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_FENCE_RE = re.compile(r"^(`{3,}|~{3,})(.*)$")


def color_enabled(stream=None) -> bool:
    """Czy kolorować wyjście: tylko na terminalu; NO_COLOR wyłącza, MENTOR_COLOR wymusza."""
    choice = os.environ.get("MENTOR_COLOR", "").strip().lower()
    if choice in ("0", "false", "no", "never"):
        return False
    if choice in ("1", "true", "yes", "always"):
        return True
    if os.environ.get("NO_COLOR"):
        return False
    stream = stream or sys.stdout
    try:
        return bool(stream.isatty())
    except (AttributeError, ValueError):
        return False


def paint(text: str, style: str, stream=None, force=None) -> str:
    """Otacza tekst sekwencją koloru, gdy kolory są włączone."""
    if force is None:
        force = color_enabled(stream)
    if not force or style not in STYLES:
        return text
    return f"{STYLES[style]}{text}{RESET}"


def _format_line(content: str, in_code: str, force: bool) -> Tuple[str, Optional[str]]:
    """Formatuje jedną linię; zwraca (tekst, stan płotka bloku kodu)."""
    stripped = content.strip()
    fence = _FENCE_RE.match(stripped)
    if fence:
        marker, rest = fence.group(1), fence.group(2)
        char = marker[0]
        if in_code is None:
            return paint(content, "dim", force=force), char
        if char == in_code and rest == "" and set(marker) == {char}:
            return paint(content, "dim", force=force), None
    if in_code is not None:
        return (paint(content, "codeblock", force=force) if content else content), in_code
    if not stripped:
        return content, None
    if _HEADING_RE.match(content):
        return paint(content, "heading", force=force), None
    return _INLINE_CODE_RE.sub(lambda match: paint(match.group(0), "code", force=force),
                               content), None


def format_teacher(text: str, stream=None, force=None) -> str:
    """Koloruje odpowiedź nauczyciela: nagłówki, inline code i bloki kodu.

    Przy wyłączonych kolorach zwraca tekst bez zmian. Zachowuje końce linii.
    """
    if force is None:
        force = color_enabled(stream)
    if not force:
        return text
    in_code = None
    result = []
    for part in text.split("\n"):
        content = part[:-1] if part.endswith("\r") else part
        ending = "\r" if part.endswith("\r") else ""
        formatted, in_code = _format_line(content, in_code, True)
        result.append(formatted + ending)
    return "\n".join(result)
