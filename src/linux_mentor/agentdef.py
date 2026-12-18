"""Renderowanie definicji agenta OpenCode z wzoru i instrukcji nauczyciela."""
import re
from typing import Optional

PLACEHOLDER_RE = re.compile(r"\{\{[^{}]+\}\}")


def render_agent(template: str, instructions: str, plan_markdown: str,
                 brain_path: str, exercise_dir: str, model: str) -> str:
    """Podstawia instrukcje, plan lekcji, ścieżki i model w szablon agenta."""
    values = {
        "NAUCZYCIEL": instructions.strip(),
        "PLAN": plan_markdown.strip(),
        "BRAIN": brain_path,
        "CWICZENIA": exercise_dir,
        "MODEL": model,
    }
    text = template
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    leftover = PLACEHOLDER_RE.findall(text)
    if leftover:
        raise ValueError(f"Nieznane miejsca w szablonie agenta: {', '.join(sorted(set(leftover)))}")
    return text
