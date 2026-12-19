import re
import unittest

from linux_mentor import render

ANSI_RE = re.compile(r"\x1b\[([0-9;]*)m")
GUTTER = "\x1b[2m│ \x1b[0m"
BAR = "\x1b[2m│\x1b[0m"
INFO = "\x1b[1;36m"
HEADING = "\x1b[1;35m"
CODE = "\x1b[1;33m"
GREEN = "\x1b[32m"
DIM = "\x1b[2m"
RESET = "\x1b[0m"


def strip_ansi(text):
    return ANSI_RE.sub("", text)


def assert_no_open_style(test, line):
    open_style = False
    for match in ANSI_RE.finditer(line):
        open_style = match.group(1) != "0"
    test.assertFalse(open_style, f"otwarty styl ANSI na końcu linii: {line!r}")


class RenderTest(unittest.TestCase):
    def test_plain_text_and_empty_reply_are_unchanged(self):
        self.assertEqual(render.format_teacher("", force=True), "")
        self.assertEqual(render.format_teacher("Zwykły tekst.\n", force=True),
                         "Zwykły tekst.\n")

    def test_without_color_returns_exact_input(self):
        text = "## Tytuł\nUżyj **`ls`** i *uwagi*.\n```sh\nls\n```\n"
        self.assertEqual(render.format_teacher(text, force=False), text)

    def test_heading_bold_inline_code_and_italic_are_rendered(self):
        out = render.format_teacher("## Tytuł\nUżyj **ważne** i **`ls`** oraz *uwagi*.\n",
                                    force=True)
        self.assertIn(HEADING + "Tytuł" + RESET, out)
        self.assertIn("\x1b[1mważne" + RESET, out)
        self.assertIn("\x1b[1;33mls" + RESET, out)
        self.assertIn("\x1b[3muwagi" + RESET, out)
        self.assertNotIn("##", out)
        self.assertNotIn("**", out)
        self.assertNotIn("`", out)

    def test_multiple_inline_spans_and_bold_containing_code(self):
        out = render.format_teacher("Użyj `ls`, `pwd` i **`cd` teraz**.", force=True)
        self.assertIn(CODE + "ls" + RESET, out)
        self.assertIn(CODE + "pwd" + RESET, out)
        self.assertIn(CODE + "cd" + RESET, out)
        self.assertIn("\x1b[1m teraz" + RESET, out)
        self.assertEqual(strip_ansi(out), "Użyj ls, pwd i cd teraz.")

    def test_heading_strips_markers_and_keeps_inline_code_color(self):
        out = render.format_teacher("# Użyj `ls`", force=True)
        self.assertEqual(strip_ansi(out), "Użyj ls")
        self.assertIn(HEADING + "Użyj " + RESET, out)
        self.assertIn("\x1b[1;35;33mls" + RESET, out)

    def test_unmatched_markers_stay_plain_text(self):
        for text in ("**niedomknięte", "`niedomknięty", "*niedomknięta"):
            self.assertEqual(render.format_teacher(text, force=True), text)

    def test_asterisks_in_prose_globs_multiplication_and_escapes_stay_literal(self):
        samples = [
            "2 * 3 * 4",
            "pliki *.conf i *.txt",
            "**/*.txt i **/*.md",
            r"\*literal\*",
        ]
        for text in samples:
            self.assertEqual(render.format_teacher(text, force=True), text)

    def test_triple_asterisks_render_bold_italic_without_markers(self):
        out = render.format_teacher("***ważne***", force=True)
        self.assertEqual(strip_ansi(out), "ważne")
        self.assertNotIn("*", out)
        self.assertIn("\x1b[1;3mważne" + RESET, out)

    def test_crlf_and_missing_final_newline_are_preserved(self):
        self.assertEqual(render.format_teacher("proza\r\n`x`", force=True),
                         "proza\r\n" + CODE + "x" + RESET)
        out = render.format_teacher("a\r\n\r\n- x\r\n\r\n- y\r\n", force=True)
        self.assertNotIn("\n", out.replace("\r\n", ""))
        self.assertIn("a\r\n", out)

    def test_bullet_and_numbered_lists_render_markers_and_collapse_blank_lines(self):
        out = render.format_teacher("Wstęp.\n\n- **jeden**\n\n- `dwa`\n\nPo liście.\n",
                                    force=True)
        lines = out.split("\n")
        self.assertEqual(lines[0], "Wstęp.")
        self.assertEqual(lines[1], "")
        self.assertEqual(lines[2], INFO + "•" + RESET + " \x1b[1mjeden" + RESET)
        self.assertEqual(lines[3], INFO + "•" + RESET + " " + CODE + "dwa" + RESET)
        self.assertEqual(lines[4], "")
        self.assertEqual(lines[5], "Po liście.")

        numbered = render.format_teacher("1. a\n\n2) b", force=True)
        self.assertEqual(numbered.split("\n"), [
            INFO + "1." + RESET + " a",
            INFO + "2)" + RESET + " b",
        ])

    def test_blockquote_and_horizontal_rule(self):
        self.assertEqual(render.format_teacher("> zdanie", force=True),
                         DIM + "│ " + RESET + "\x1b[3mzdanie" + RESET)
        self.assertEqual(render.format_teacher("---", force=True),
                         DIM + "---" + RESET)

    def test_code_block_hides_fences_and_adds_gutter(self):
        out = render.format_teacher("Przed.\n```\nls\n\nls -la\n```\nPo.", force=True)
        self.assertEqual(out.split("\n"), [
            "Przed.",
            GUTTER + GREEN + "ls" + RESET,
            BAR,
            GUTTER + GREEN + "ls -la" + RESET,
            "Po.",
        ])

    def test_shell_code_block_highlights_commands_options_strings_and_comments(self):
        out = render.format_teacher(
            "```bash\necho \"hej\" | grep -i h # komentarz\n```", force=True)
        expected = (GUTTER + INFO + "echo" + RESET + " " + CODE + "\"hej\"" + RESET
                    + " | " + INFO + "grep" + RESET + " " + HEADING + "-i" + RESET
                    + " h " + DIM + "# komentarz" + RESET)
        self.assertEqual(out.split("\n"), [expected])

    def test_highlight_shell_keeps_text_and_colors_tokens(self):
        line = "mkdir -p 'a b' # komentarz"
        out = render.highlight_shell(line)
        self.assertEqual(strip_ansi(out), line)
        self.assertIn(INFO + "mkdir" + RESET, out)
        self.assertIn(HEADING + "-p" + RESET, out)
        self.assertIn(CODE + "'a b'" + RESET, out)
        self.assertIn(DIM + "# komentarz" + RESET, out)

        piped = render.highlight_shell("echo \"hej\" | grep h")
        self.assertIn(INFO + "echo" + RESET, piped)
        self.assertIn(INFO + "grep" + RESET, piped)
        prompt = render.highlight_shell("$ ls -la")
        self.assertEqual(strip_ansi(prompt), "$ ls -la")
        self.assertIn(DIM + "$ " + RESET, prompt)
        self.assertIn(INFO + "ls" + RESET, prompt)
        self.assertIn(HEADING + "-la" + RESET, prompt)

    def test_fence_variants_lengths_indent_and_unclosed_block(self):
        tilde = render.format_teacher("~~~\nls\n~~~", force=True)
        self.assertEqual(tilde, GUTTER + GREEN + "ls" + RESET)

        longer = render.format_teacher("````\nls\n```\nls\n````", force=True)
        self.assertEqual(strip_ansi(longer).split("\n"),
                         ["│ ls", "│ ```", "│ ls"])

        indented = render.format_teacher("    ```\nls", force=True)
        self.assertEqual(strip_ansi(indented), "    ```\nls")

        unclosed = render.format_teacher("```\nls\nPo", force=True)
        self.assertEqual(strip_ansi(unclosed).split("\n"), ["│ ls", "│ Po"])

    def test_no_ansi_style_leaks_across_lines(self):
        samples = [
            "**niedomknięte\nzwykłe",
            "`niedomknięty\nzwykłe",
            "```\nls\nzwykłe",
            "**`x`** i *y*\n- lista\n> cytat",
        ]
        for text in samples:
            out = render.format_teacher(text, force=True)
            for line in out.split("\n"):
                assert_no_open_style(self, line)


if __name__ == "__main__":
    unittest.main()
