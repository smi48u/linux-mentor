"""Kolory ANSI w terminalu. Wyłączane przez NO_COLOR i poza terminalem."""
import os
import sys

RESET = "\033[0m"
STYLES = {
    "teacher": "\033[36m",   # odpowiedź nauczyciela — cyjan
    "shell": "\033[33m",     # wynik komendy ucznia — żółty
    "warning": "\033[31m",   # ostrzeżenia — czerwony
    "info": "\033[34m",      # informacje — niebieski
    "prompt": "\033[32m",    # znak zachęty — zielony
    "dim": "\033[2m",        # separatory i podpisy — przygaszony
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
