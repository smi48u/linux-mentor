"""Kolory ANSI w terminalu. Wyłączane przez NO_COLOR i poza terminalem."""
import os
import sys

RESET = "\033[0m"
STYLES = {
    "heading": "\033[1;35m", # nagłówki i opcje — pogrubiony magenta
    "bold": "\033[1m",       # pogrubienie inline — pogrubienie
    "italic": "\033[3m",     # kursywa i cytaty — kursywa
    "code": "\033[1;33m",    # kod inline i stringi — pogrubiony żółty
    "codeblock": "\033[32m", # bloki kodu bez języka — zielony
    "mentor": "\033[1;36m",  # etykieta nauczyciela — pogrubiony cyjan
    "shell": "\033[90m",     # wynik komendy ucznia — przygaszony szary
    "warning": "\033[1;31m", # ostrzeżenia — pogrubiony czerwony
    "info": "\033[1;36m",    # informacje i komendy — pogrubiony cyjan
    "prompt": "\033[1;32m",  # znak zachęty — pogrubiony zielony
    "dim": "\033[2m",        # separatory, podpisy i komentarze — przygaszony
}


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
