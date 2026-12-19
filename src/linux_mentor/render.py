"""Renderowanie odpowiedzi nauczyciela: Markdown-lite i kolorowanie powłoki."""
import re
from typing import List, Optional, Sequence, Tuple

from . import ui

Token = Tuple[str, Tuple[str, ...]]
CodeState = Optional[Tuple[str, int, str]]

_HEADING_RE = re.compile(r"^ {0,3}#{1,6}(?:\s+(.*))?$")
_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_LIST_RE = re.compile(r"^(\s*)([-*+]|\d+[.)])(\s+)(.*)$")
_QUOTE_RE = re.compile(r"^ {0,3}>\s?(.*)$")
_HR_RE = re.compile(r"^ {0,3}([-*_])(?:\s*\1){2,}\s*$")
_SHELL_LANGS = {"sh", "bash", "shell", "zsh", "console", "shell-session", "bash-session"}


def _style_prefix(styles: Sequence[str]) -> str:
    params: List[str] = []
    for style in styles:
        value = ui.STYLES[style]
        for part in value[2:-1].split(";"):
            if part and part not in params:
                params.append(part)
    return "\033[" + ";".join(params) + "m"


def _render_tokens(tokens: Sequence[Token]) -> str:
    merged: List[Token] = []
    for text, styles in tokens:
        if not text:
            continue
        if merged and merged[-1][1] == styles:
            merged[-1] = (merged[-1][0] + text, styles)
        else:
            merged.append((text, styles))
    result: List[str] = []
    for text, styles in merged:
        if not styles:
            result.append(text)
        else:
            result.append(_style_prefix(styles) + text + ui.RESET)
    return "".join(result)


def _valid_open(text: str, index: int, delimiter: str) -> bool:
    before = text[index - 1] if index > 0 else ""
    after_index = index + len(delimiter)
    if after_index >= len(text):
        return False
    after = text[after_index]
    if before and (before in "\\*" or before.isalnum() or before in "_/"):
        return False
    if after.isspace() or after in "*./":
        return False
    return True


def _find_close(text: str, start: int, delimiter: str) -> Optional[int]:
    index = start
    length = len(text)
    width = len(delimiter)
    while index <= length - width:
        char = text[index]
        if char == "\\" and index + 1 < length:
            index += 2
            continue
        if char == "`":
            end = text.find("`", index + 1)
            if end > index + 1:
                index = end + 1
                continue
            index += 1
            continue
        if text.startswith(delimiter, index):
            before = text[index - 1] if index > 0 else ""
            after_index = index + width
            after = text[after_index] if after_index < length else ""
            if before and (before.isspace() or before in "/*\\"):
                index += 1
                continue
            if after == "*":
                index += 1
                continue
            if width == 1 and before == "*":
                index += 1
                continue
            return index
        index += 1
    return None


def _parse_inline(text: str, styles: Tuple[str, ...] = ()) -> List[Token]:
    tokens: List[Token] = []
    plain: List[str] = []
    length = len(text)

    def flush() -> None:
        if plain:
            tokens.append(("".join(plain), styles))
            plain.clear()

    index = 0
    while index < length:
        char = text[index]
        if char == "\\" and index + 1 < length:
            plain.append(text[index:index + 2])
            index += 2
            continue
        if char == "`":
            end = text.find("`", index + 1)
            if end > index + 1:
                flush()
                tokens.append((text[index + 1:end], styles + ("code",)))
                index = end + 1
                continue
            plain.append(char)
            index += 1
            continue
        if char == "*":
            matched = False
            for delimiter, extra in (("***", ("bold", "italic")),
                                     ("**", ("bold",)),
                                     ("*", ("italic",))):
                if not text.startswith(delimiter, index):
                    continue
                if not _valid_open(text, index, delimiter):
                    continue
                end = _find_close(text, index + len(delimiter), delimiter)
                if end is None:
                    continue
                flush()
                inner = text[index + len(delimiter):end]
                tokens.extend(_parse_inline(inner, styles + extra))
                index = end + len(delimiter)
                matched = True
                break
            if matched:
                continue
        plain.append(char)
        index += 1
    flush()
    return tokens


def _inline(text: str, styles: Tuple[str, ...] = ()) -> str:
    return _render_tokens(_parse_inline(text, styles))


def highlight_shell(line: str) -> str:
    """Koloruje pojedynczą linię polecenia powłoki; tekst pozostaje bez zmian."""
    tokens: List[Token] = []
    length = len(line)
    index = 0
    expect_command = True
    if line.startswith("$ "):
        tokens.append(("$ ", ("dim",)))
        index = 2
    while index < length:
        char = line[index]
        if char in " \t":
            end = index
            while end < length and line[end] in " \t":
                end += 1
            tokens.append((line[index:end], ()))
            index = end
        elif char == "#":
            tokens.append((line[index:], ("dim",)))
            break
        elif char in "'\"":
            quote = char
            end = index + 1
            while end < length:
                if quote == '"' and line[end] == "\\" and end + 1 < length:
                    end += 2
                    continue
                if line[end] == quote:
                    end += 1
                    break
                end += 1
            tokens.append((line[index:end], ("code",)))
            index = end
            expect_command = False
        elif char == "|" or char == ";" or (char == "&" and index + 1 < length
                                              and line[index + 1] == "&"):
            if length - index >= 2 and line[index:index + 2] in ("||", "&&"):
                operator = line[index:index + 2]
            else:
                operator = char
            tokens.append((operator, ()))
            index += len(operator)
            expect_command = True
        elif char in "()":
            tokens.append((char, ()))
            expect_command = char == "("
            index += 1
        else:
            end = index
            while end < length and line[end] not in " \t'\"|;&()":
                end += 1
            if end == index:
                tokens.append((char, ()))
                index += 1
                expect_command = False
                continue
            word = line[index:end]
            if expect_command:
                tokens.append((word, ("info",)))
                expect_command = False
            elif word.startswith("-") and len(word) > 1:
                tokens.append((word, ("heading",)))
            else:
                tokens.append((word, ()))
            index = end
    return _render_tokens(tokens)


def _is_list(content: str) -> bool:
    return _LIST_RE.match(content) is not None


def _neighbor_nonblank(lines: Sequence[Tuple[str, str]], index: int, step: int) -> Optional[str]:
    position = index + step
    while 0 <= position < len(lines):
        if lines[position][0].strip():
            return lines[position][0]
        position += step
    return None


def format_teacher(text: str, force: bool = False) -> str:
    """Renderuje odpowiedź nauczyciela; przy wyłączonych kolorach zwraca tekst bez zmian."""
    if not force:
        return text
    lines: List[Tuple[str, str]] = []
    for part in text.split("\n"):
        if part.endswith("\r"):
            lines.append((part[:-1], "\r"))
        else:
            lines.append((part, ""))
    output: List[str] = []
    code: CodeState = None
    gutter = ui.paint("│ ", "dim", force=True)
    bar = ui.paint("│", "dim", force=True)
    for index, (content, ending) in enumerate(lines):
        stripped = content.strip()
        if code is not None:
            char, opener_length, lang = code
            fence = _FENCE_RE.match(content)
            if fence:
                marker, rest = fence.group(1), fence.group(2).strip()
                if marker[0] == char and len(marker) >= opener_length and not rest:
                    code = None
                    continue
            if not stripped:
                output.append(bar + ending)
            elif lang in _SHELL_LANGS:
                output.append(gutter + highlight_shell(content) + ending)
            else:
                output.append(gutter + ui.paint(content, "codeblock", force=True) + ending)
            continue

        fence = _FENCE_RE.match(content)
        if fence:
            marker, info = fence.group(1), fence.group(2).strip()
            lang = info.split()[0].lower() if info else ""
            code = (marker[0], len(marker), lang)
            continue

        if not stripped:
            previous = _neighbor_nonblank(lines, index, -1)
            following = _neighbor_nonblank(lines, index, 1)
            if previous is not None and following is not None \
                    and _is_list(previous) and _is_list(following):
                continue
            output.append(ending)
            continue

        heading = _HEADING_RE.match(content)
        if heading:
            output.append(_inline(heading.group(1) or "", ("heading",)) + ending)
            continue
        if _HR_RE.match(content):
            output.append(ui.paint(content, "dim", force=True) + ending)
            continue
        quote = _QUOTE_RE.match(content)
        if quote:
            output.append(ui.paint("│ ", "dim", force=True)
                          + _inline(quote.group(1), ("italic",)) + ending)
            continue
        item = _LIST_RE.match(content)
        if item:
            indent, marker, _, rest = item.groups()
            shown = "•" if marker in "-*+" else marker
            output.append(indent + ui.paint(shown, "info", force=True) + " "
                          + _inline(rest) + ending)
            continue
        output.append(_inline(content) + ending)
    return "\n".join(output)
